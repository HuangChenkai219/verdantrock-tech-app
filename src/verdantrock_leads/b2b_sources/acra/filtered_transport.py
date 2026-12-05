"""Task 5.2.4 bounded official Filtered Download transport, with no retry fallback.

The caller must reserve every HTTP attempt in a durable authorization ledger.
Returned URLs and raw bodies never enter logs. A pinned file can be captured
before interpretation by the authorized caller's retention callback.
"""
from __future__ import annotations

import csv
import io
import json
import re
import time
from datetime import datetime, timezone
from urllib.parse import urlsplit

import requests

from ...worker.acra_retry import RETRYABLE_HTTP_STATUSES, parse_retry_after
from .adapter import ACRAAdapter, ACRAError, rights_for, parse_metadata
from .config import ACRAConfig
from .errors import diagnose_body, MAX_ERROR_BYTES, safe_diagnostics
from .network_errors import classify_network_error
from .filtered_download import CANDIDATE_COLUMNS, DATASET_ID
from .models import DatasetSchema
from .transport import read_error_body

MAX_BYTES = 2 * 1024 * 1024
MAX_ROWS = 20
API_BASE = f'https://api-open.data.gov.sg/v1/public/api/datasets/{DATASET_ID}'


class FilteredDownloadError(ValueError):
    """Fixed safe codes and revalidated diagnostics; no untrusted exception text."""

    def __init__(self, code: str, diagnostic: dict | None = None):
        super().__init__(code)
        self.code = code
        self._diagnostic = diagnostic

    @property
    def diagnostic(self) -> dict | None:
        return safe_diagnostics(self._diagnostic) if self._diagnostic is not None else None


class FileReceiveError(FilteredDownloadError):
    def __init__(self, code: str, byte_count: int):
        super().__init__(code)
        self.byte_count = byte_count


def receive_file_chunks(raw, *, maximum_bytes, declared_bytes, deadline):
    """Read a capped body and confirm its length before reporting completion."""
    size = 0
    while True:
        if time.monotonic() >= deadline:
            raise FileReceiveError('time_limit', size)
        chunk = raw.read(min(65_536, maximum_bytes - size + 1))
        size += len(chunk)
        if time.monotonic() >= deadline:
            raise FileReceiveError('time_limit', size)
        if size > maximum_bytes:
            raise FileReceiveError('file_size_limit', size)
        if declared_bytes is not None and size > declared_bytes:
            raise FileReceiveError('invalid_content_length', size)
        if not chunk:
            break
        yield chunk
    if declared_bytes is not None and size != declared_bytes:
        raise FileReceiveError('invalid_content_length', size)


def download_body(*,side: str='primary',code: str='23951',columns=None,live_company_only=False,
                  fixture_collection=False) -> dict:
    """Nine Column legend names, exact SSIC and corporate entity conditions."""
    columns=columns or CANDIDATE_COLUMNS
    if live_company_only and not fixture_collection:
        if side!='primary' or code!='23951' or columns!=CANDIDATE_COLUMNS:
            raise FilteredDownloadError('request_scope')
        # The saved schema uses sorted JSON object keys. Use the reviewed wire order.
        columns=CANDIDATE_COLUMNS
    return _download_body(side,code,columns,live_company_only)


def _download_body(side,code,columns,live_company_only):
    if side not in {'primary','secondary'} or not re.fullmatch(r'\d{5}',code) or set(columns)!=set(CANDIDATE_COLUMNS):
        raise FilteredDownloadError('request_scope')
    filters = [
        {'columnName': columns[side+'_ssic_code'], 'type': 'EQ', 'value': code},
        {'columnName': columns['entity_type'], 'type': 'EQ', 'value': 'Local Company'},
    ]
    if live_company_only:
        filters.append({'columnName': columns['registration_status'], 'type': 'EQ', 'value': 'Live Company'})
    return {'columnNames': list(columns.values()), 'filters': filters}


def collection_download_body(selection) -> dict:
    """Build only the reviewed collection adapter's exact, nine-field request."""
    return _download_body(selection.side,selection.code,CANDIDATE_COLUMNS,True)


def audit_metadata(payload: dict) -> tuple[DatasetSchema, dict]:
    """Keep identifiers separate; only allowlisted technical metadata is returned."""
    try:
        schema = parse_metadata(payload, DATASET_ID)
        mappings = payload['data']['columnMetadata']['metaMapping']
        evidence = {}
        for field, column_id in schema.columns.items():
            mapping = mappings.get(column_id, {})
            name = mapping.get('name')
            expected = CANDIDATE_COLUMNS[field]
            value_type = mapping.get('dataType')
            safe_type = value_type if type(value_type) is int and 0 <= value_type <= 100 else None
            evidence[field] = dict(metadata_id=column_id, page_column_name=expected,
                meta_mapping_name=expected if name == expected else None,
                meta_mapping_name_matches_page=name == expected, data_type_code=safe_type)
            if name is not None and name != expected:
                raise FilteredDownloadError('metadata_column_name_conflict')
        if len(evidence) != 9:
            raise FilteredDownloadError('metadata_projection_incomplete')
        return schema, evidence
    except (KeyError, TypeError, AttributeError, ACRAError):
        raise FilteredDownloadError('metadata_schema') from None


def validate_download_url(url: str) -> str:
    """Accept only a URL issued by the official poll and an approved file origin.

    Cloud storage must be delegated by the authenticated official poll, rather
    than assuming a particular bucket name. No key/header is forwarded to it.
    """
    try:
        parsed = urlsplit(url)
        host = parsed.hostname or ''
        allowed = host == 'data.gov.sg' or host.endswith('.data.gov.sg')
        allowed |= bool(re.fullmatch(r'[a-z0-9][a-z0-9.-]{1,100}\.s3[.-][a-z0-9-]{3,30}\.amazonaws\.com', host))
        allowed |= (bool(re.fullmatch(r's3[.-][a-z0-9-]{3,30}\.amazonaws\.com', host))
                    and len([part for part in parsed.path.split('/') if part]) >= 2)
        allowed |= bool(re.fullmatch(r'[a-z0-9][a-z0-9.-]{1,100}\.s3\.amazonaws\.com', host))
        allowed |= bool(re.fullmatch(r'[a-z0-9]{8,40}\.cloudfront\.net', host))
        if (parsed.scheme != 'https' or not allowed or parsed.username or parsed.password
                or parsed.port not in {None, 443} or parsed.fragment
                or not parsed.path or any(ord(c) < 33 for c in url)):
            raise ValueError
    except (ValueError, TypeError, AttributeError):
        raise FilteredDownloadError('download_origin') from None
    return url


def _strict_json(content: bytes, *, parse_float=None) -> dict:
    def unique(pairs):
        value = {}
        for key, item in pairs:
            if key in value:
                raise ValueError
            value[key] = item
        return value
    def reject(_):
        raise ValueError
    try:
        payload = json.loads(content.decode('utf-8'), object_pairs_hook=unique, parse_constant=reject,
                             parse_float=parse_float)
        if not isinstance(payload, dict):
            raise ValueError
        return payload
    except (ValueError, UnicodeError, RecursionError):
        raise FilteredDownloadError('response_format') from None


def parse_projected_csv(content: bytes, config: ACRAConfig, *, observed_at: datetime,
                        source_release_at: datetime | None = None, synthetic: bool = False,
                        dataset_id: str=DATASET_ID,side: str='primary',code: str='23951',
                        columns=None,max_records: int=MAX_ROWS,live_company_only=False) -> tuple[list, dict]:
    """Verify only the first twenty projected corporate rows; keep unknown facts.

    A valid sample proves that its rows satisfy both conditions; it cannot prove
    the service's universal AND semantics or completeness for the whole shard.
    """
    columns=columns or CANDIDATE_COLUMNS
    download_body(side=side,code=code,columns=columns,live_company_only=live_company_only)
    if live_company_only and (dataset_id!=DATASET_ID or max_records>20):
        raise FilteredDownloadError('dataset_scope')
    if dataset_id not in {d.dataset_id for d in config.datasets} or not 1<=max_records<=5000:
        raise FilteredDownloadError('dataset_scope')
    if len(content) > MAX_BYTES:
        raise FilteredDownloadError('byte_limit')
    if observed_at.tzinfo is None:
        raise FilteredDownloadError('timestamp_required')
    try:
        text = content.decode('utf-8-sig', 'strict')
        reader = csv.reader(io.StringIO(text, newline=''), strict=True)
        header = next(reader)
        if len(header) != 9 or set(header) != set(columns.values()):
            raise FilteredDownloadError('unsafe_projection')
        rows = []
        truncated = False
        for cells in reader:
            if len(rows) == max_records:
                if live_company_only:raise FilteredDownloadError('row_limit')
                truncated = True
                break
            if len(cells) != 9 or any(len(c) > 65536 for c in cells):
                raise FilteredDownloadError('malformed_csv')
            raw = dict(zip(header, cells))
            # Check identity kind before any corporate DTO or persistent content.
            if raw[columns['entity_type']] != 'Local Company':
                raise FilteredDownloadError('entity_filter_unverified')
            if raw[columns[side+'_ssic_code']] != code:
                raise FilteredDownloadError('filter_unverified')
            if live_company_only and raw[columns['registration_status']]!='Live Company':
                raise FilteredDownloadError('status_filter_unverified')
            rows.append(raw)
    except StopIteration:
        raise FilteredDownloadError('missing_header') from None
    except UnicodeError:
        raise FilteredDownloadError('invalid_utf8') from None
    except csv.Error:
        raise FilteredDownloadError('malformed_csv') from None
    schema = DatasetSchema(dataset_id=dataset_id, name=next(d.shard for d in config.datasets if d.dataset_id==dataset_id),
                           release_at=source_release_at, columns=columns)
    payload = {'success': True, 'result': {'resource_id': dataset_id,
        'fields': [{'id': name} for name in header], 'records': rows,
        'limit': max_records, 'total': len(rows)}}
    try:
        records, stats = ACRAAdapter(config, synthetic=synthetic).parse_page(
            payload, schema, side=side, code=code, limit=max_records,
            offset=0, observed_at=observed_at)
    except ACRAError as error:
        raise FilteredDownloadError(error.code) from None
    rights_for(config, dataset_id)  # Retain the original reviewed grant and provenance.
    stats.update(sample_rows=len(rows), sample_truncated=truncated, header=header,
                 sample_both_filters_validated=True, whole_shard_coverage=False,
                 server_total=None, next_offset=None, has_more=None)
    return records, stats


class FilteredDownloadClient:
    """GET JSON body follows the official OpenAPI; bounded ledger and no redirects."""

    def __init__(self, *, reserve, finish, session=None, sleeper=time.sleep,
                 min_interval: float = 12.1,dataset_id: str=DATASET_ID,
                 side: str='primary',code: str='23951',columns=None,
                 maximum_requests: int=8,maximum_polls: int=3,maximum_bytes: int=MAX_BYTES,
                 live_company_only=False, fixture_collection=False):
        from ...multi_source.types import legacy_network_client
        if legacy_network_client(session):
            raise FilteredDownloadError('worker_execution_required')
        if not callable(reserve) or not callable(finish) or min_interval < 12.1:
            raise FilteredDownloadError('authorization_required')
        self.reserve = reserve
        if (not re.fullmatch(r'd_[a-f0-9]{32}',dataset_id) or not 1<=maximum_requests<=600
                or not 1<=maximum_polls<=3 or not 1024<=maximum_bytes<=MAX_BYTES):
            raise FilteredDownloadError('resource_scope')
        if fixture_collection:
            from ...worker.acra_provider import OfflineAcraTransport

            if type(session) is not OfflineAcraTransport or not live_company_only:
                raise FilteredDownloadError('resource_scope')
        from ...worker.acra_pilot import FilteredDownloadTransport
        collection=type(session) is FilteredDownloadTransport and session.collection
        if live_company_only and ((dataset_id!=DATASET_ID and not (fixture_collection or collection))
                                  or min_interval<13 or maximum_requests>7):
            raise FilteredDownloadError('resource_scope')
        self.dataset_id=dataset_id;self.base=f'https://api-open.data.gov.sg/v1/public/api/datasets/{dataset_id}'
        if collection:
            selection=session.approval.selection
            if ((dataset_id,side,code)!=(selection.dataset.dataset_id,selection.side,selection.code)
                    or columns not in (None,CANDIDATE_COLUMNS) or not live_company_only):
                raise FilteredDownloadError('request_scope')
            self.body=collection_download_body(selection)
        else:
            self.body=download_body(side=side,code=code,columns=columns,live_company_only=live_company_only,
                                    fixture_collection=fixture_collection)
        self.maximum_requests=maximum_requests;self.maximum_polls=maximum_polls;self.maximum_bytes=maximum_bytes
        self.finish = finish
        self.session = session
        self.sleeper = sleeper
        self.min_interval = min_interval
        self.requests = 0
        self.polls = 0
        self.last_attempt = None
        self.stopped = False
        self.download_bytes = 0
        self.file_complete = False
        self.file_origin_kind = None
        self.file_response = None
        self._issued_url = None

    def _request(self, operation: str, url: str, *, body=None, require_json=False, capture=None) -> bytes:
        if self.stopped:
            raise FilteredDownloadError('batch_stopped')
        if self.requests >= self.maximum_requests:
            raise FilteredDownloadError('request_limit')
        if operation == 'poll_download' and self.polls >= self.maximum_polls:
            raise FilteredDownloadError('poll_limit')
        if self.last_attempt is not None:
            self.sleeper(max(0, self.min_interval - (time.monotonic() - self.last_attempt)))
        parameters = body if body is not None else ({'official_poll_issued_url': True}
                                                    if operation == 'download_file' else {})
        ticket = self.reserve(operation, parameters)
        self.requests += 1
        if operation == 'poll_download':
            self.polls += 1
        self.last_attempt = time.monotonic()
        started = self.last_attempt
        status = None
        size = 0
        code = 'network_error'
        diagnostic = None
        response = None
        download_session = None
        try:
            headers = {'Accept': 'text/csv' if operation == 'download_file' else 'application/json',
                       'Accept-Encoding': 'identity', 'User-Agent': 'VerdantRock ACRA bounded validation'}
            kwargs = {'headers': headers, 'timeout': (10, 20), 'stream': True, 'allow_redirects': False, 'verify': True}
            if body is not None:
                headers['Content-Type'] = 'application/json'
                kwargs['json'] = body
            session=self.session
            if operation=='download_file' and isinstance(self.session,requests.Session):
                # A poll-delegated file must not inherit API auth, cookies,
                # default headers, environment/netrc or proxy credentials.
                download_session=requests.Session();download_session.trust_env=False
                download_session.mount('https://',requests.adapters.HTTPAdapter(max_retries=0))
                session=download_session
            response = session.request('GET', url, **kwargs)
            status = int(response.status_code)
            if status != (200 if operation in {'download_file', 'metadata','discovery'} else 201):
                retry_after = (parse_retry_after(response.headers.get('Retry-After'))
                               if status == 429 or status in RETRYABLE_HTTP_STATUSES else None)
                error, size, state = read_error_body(response, byte_limit=MAX_ERROR_BYTES,
                                                      deadline=time.monotonic() + 3)
                diagnostic = diagnose_body(status, error, body_state=state)
                if retry_after is not None:
                    diagnostic.update(retry_after_status=retry_after.status,
                                      retry_after_seconds=retry_after.delay_seconds)
                raise FilteredDownloadError('api_http_error', diagnostic)
            if require_json:
                media = response.headers.get('Content-Type', '').split(';', 1)[0].strip().casefold()
                if media != 'application/json':
                    raise FilteredDownloadError('metadata_content_type')
                if response.headers.get('Content-Encoding', '').casefold() not in {'', 'identity'}:
                    raise FilteredDownloadError('unsupported_encoding')
            if capture is not None:
                # Do not decode or inspect CSV before the caller saves evidence.
                media = response.headers.get('Content-Type', '').split(';', 1)[0].strip().lower()
                encoding = response.headers.get('Content-Encoding', '').strip().lower()
                self.file_response = dict(http_status=status,
                    content_type=media if re.fullmatch(r'[a-z0-9.+-]{1,60}/[a-z0-9.+-]{1,60}', media) else None,
                    content_encoding=encoding if encoding in {'', 'identity','gzip','br','deflate','zstd'} else 'other')
                length = response.headers.get('Content-Length')
                declared = None
                if length is not None:
                    if not re.fullmatch(r'[0-9]{1,18}', length):
                        raise FilteredDownloadError('invalid_content_length')
                    declared = int(length)
                    self.file_response['declared_bytes'] = declared
                    if declared > self.maximum_bytes:
                        raise FilteredDownloadError('file_size_limit')
                content = bytearray()
                try:
                    for chunk in receive_file_chunks(response.raw, maximum_bytes=self.maximum_bytes,
                            declared_bytes=declared, deadline=started + 30):
                        size += len(chunk)
                        content.extend(chunk)
                except FileReceiveError as error:
                    size = error.byte_count
                    raise
                self.file_complete = True
                self.file_response['downloaded_at'] = datetime.now(timezone.utc).isoformat()
            elif operation == 'download_file':
                encoding = response.headers.get('Content-Encoding', '').casefold()
                if encoding not in {'', 'identity'}:
                    raise FilteredDownloadError('unsupported_encoding')
                length = response.headers.get('Content-Length')
                if length is not None:
                    try:
                        declared = int(length)
                    except (ValueError, TypeError):
                        raise FilteredDownloadError('invalid_content_length') from None
                    if declared < 0 or declared > self.maximum_bytes:
                        raise FilteredDownloadError('byte_limit')
                # Read the physical header alone before any body line. It cannot
                # contain quotes/newlines in the verified nine names.
                content = bytearray()
                while not content.endswith(b'\n'):
                    chunk = response.raw.read(1)
                    if not chunk:
                        raise FilteredDownloadError('missing_header')
                    content.extend(chunk)
                    size += len(chunk)
                    if len(content) > 65536 or time.monotonic() - started > 30:
                        raise FilteredDownloadError('header_limit')
                try:
                    header = next(csv.reader([content.decode('utf-8-sig')], strict=True))
                    if len(header) != 9 or set(header) != set(self.body['columnNames']):
                        raise FilteredDownloadError('unsafe_projection')
                except (UnicodeError, csv.Error):
                    raise FilteredDownloadError('unsafe_projection') from None
                while size < self.maximum_bytes:
                    if time.monotonic() - started > 30:
                        raise FilteredDownloadError('time_limit')
                    chunk = response.raw.read(min(4096, self.maximum_bytes - size))
                    if not chunk:
                        self.file_complete = True
                        break
                    size += len(chunk)
                    content.extend(chunk)
                if not self.file_complete:
                    raise FilteredDownloadError('byte_limit')
                self.download_bytes = size
            else:
                read_diagnostics = []
                content, size, state = read_error_body(response, byte_limit=65536,
                    deadline=time.monotonic() + 20, diagnostic_sink=read_diagnostics.append)
                if state or content is None:
                    if read_diagnostics:
                        diagnostic = read_diagnostics[0]
                        raise FilteredDownloadError('network_error', diagnostic)
                    raise FilteredDownloadError('response_limit' if state == 'too_large' else 'response_read')
            code = 'ok'
            raw = bytes(content)
            if capture is not None:
                capture(raw, self.file_response)
            return raw
        except FilteredDownloadError as error:
            self.stopped = True
            if code != 'ok':
                code = error.code
            raise
        except Exception as error:
            self.stopped = True
            diagnostic = classify_network_error(error, http_status=status)
            raise FilteredDownloadError('network_error', diagnostic) from None
        finally:
            if capture is not None:
                self.download_bytes = size
            if response is not None:
                response.close()
            if download_session is not None:download_session.close()
            self.finish(ticket, status=code, http_status=status, response_bytes=size,
                        elapsed_seconds=round(time.monotonic() - started, 3), diagnostic=diagnostic)

    def initiate(self) -> None:
        payload = _strict_json(self._request('initiate_download', self.base + '/initiate-download', body=self.body))
        if (type(payload.get('code')) is not int or payload.get('errorMsg')
                or not isinstance(payload.get('data'), dict)
                or not isinstance(payload['data'].get('message'), str)):
            self.stopped = True
            raise FilteredDownloadError('response_format')

    def metadata(self) -> dict:
        return _strict_json(self.metadata_bytes())

    def metadata_bytes(self, *, require_json=False) -> bytes:
        return self._request('metadata',
            f'https://api-production.data.gov.sg/v2/public/api/datasets/{self.dataset_id}/metadata',
            require_json=require_json)

    def discover(self) -> dict:
        return _strict_json(self._request('discovery',
            'https://api-production.data.gov.sg/v2/public/api/collections/2/metadata?withDatasetMetadata=true'))

    def poll(self) -> str | None:
        payload = _strict_json(self._request('poll_download', self.base + '/poll-download', body=self.body))
        data = payload.get('data')
        if (type(payload.get('code')) is not int or payload.get('errorMsg')
                or not isinstance(data, dict) or not isinstance(data.get('status'), str)):
            self.stopped = True
            raise FilteredDownloadError('response_format')
        if not data.get('url'):
            return None
        url = validate_download_url(data['url'])
        host = urlsplit(url).hostname
        self.file_origin_kind = ('official_poll_data_gov' if host == 'data.gov.sg' or host.endswith('.data.gov.sg')
                                 else 'official_poll_delegated_cloudfront' if host.endswith('.cloudfront.net')
                                 else 'official_poll_delegated_s3')
        self._issued_url = url
        from ...worker.acra_pilot import FilteredDownloadTransport
        if type(self.session) is FilteredDownloadTransport:
            self.session.accept_polled_url(url)
        return url

    def download(self, url: str, *, capture=None) -> bytes:
        url = validate_download_url(url)
        if url != self._issued_url:
            raise FilteredDownloadError('download_not_delegated')
        return self._request('download_file', url, capture=capture)
