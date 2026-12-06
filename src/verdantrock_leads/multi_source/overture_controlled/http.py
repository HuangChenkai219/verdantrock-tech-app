"""Single-attempt HTTP entity reader; no native S3 or remote URI execution.

Limits cover application-observed HTTP entity bytes, not kernel/TLS/header traffic.
Maximum response credit is durably held BEFORE sending, including uncertain calls.
"""
import hashlib
import re
import time
from urllib.parse import urlsplit,urlencode
from http.cookiejar import DefaultCookiePolicy

import requests
from requests.adapters import HTTPAdapter
from requests.auth import AuthBase
from urllib3.util.retry import Retry

from ...b2b_sources.acra.network_errors import classify_network_error
from ...b2b_sources.acra.network_environment import network_permission
from ...response_diagnostics import ResponseFingerprint, ResponseRejection
from . import TrialError

DOC_URLS=(
    'https://docs.overturemaps.org/guides/places/',
    'https://docs.overturemaps.org/attribution/',
    'https://cdla.dev/permissive-2-0/',
)
STAC='https://stac.overturemaps.org/catalog.json'
ORIGIN='https://overturemaps-us-west-2.s3.amazonaws.com'
ASSET_HOSTS=frozenset({urlsplit(ORIGIN).netloc,'overturemaps-us-west-2.s3.us-west-2.amazonaws.com'})
BODY_DEADLINE_SECONDS = 30
LEGACY_TIMEOUTS = (5, 10, BODY_DEADLINE_SECONDS)
RESUME_TIMEOUTS = (5, 20, 65)


class BodyDeadlineExceeded(requests.ReadTimeout):
    """The local budget for the complete response body elapsed."""


class NoAuth(AuthBase):
    def __call__(self,request):return request


class NoCookies(DefaultCookiePolicy):
    def set_ok(self,*args,**kwargs):return False


def live_session():
    raise TrialError('worker_execution_required')


def _worker_session(campaign):
    from ...worker.overture_range import WorkerRangeCampaign

    if type(campaign) is not WorkerRangeCampaign:
        raise TrialError('worker_execution_required')
    campaign.check()
    session=requests.Session()
    session.trust_env=False
    session.adapters.clear()
    session.mount('https://',HTTPAdapter(max_retries=Retry(total=0,connect=0,read=0,redirect=0,status=0)))
    session.cookies.set_policy(NoCookies())
    return session


def list_url(release):
    if not re.fullmatch(r'[A-Za-z0-9_.-]{1,80}',release):raise TrialError('response_format')
    return ORIGIN+'/?'+urlencode({'list-type':'2','prefix':f'release/{release}/theme=places/type=place/',
        'max-keys':'1000'})


def asset_valid(asset,release):
    if not isinstance(asset,dict) or set(asset)!={'url','size','etag'}:return False
    p=urlsplit(asset['url'])
    return (p.scheme=='https' and p.netloc in ASSET_HOSTS and not p.query and not p.fragment
        and '..' not in p.path and '%' not in p.path and p.path.startswith(f'/release/{release}/theme=places/type=place/')
        and p.path.endswith('.parquet') and type(asset['size']) is int and 12<=asset['size']<=2**40
        and isinstance(asset['etag'],str) and bool(re.fullmatch(r'"[A-Za-z0-9-]{1,100}"',asset['etag'])))


class ControlledHTTP:
    def __init__(self,campaign,*,sender=None,network_confirmed=False):
        from ..types import legacy_network_client
        if legacy_network_client(sender):raise TrialError('worker_execution_required')
        if sender is not None and not campaign.approval.synthetic:raise TrialError('configuration_error')
        self.campaign=campaign;self.sender=sender or live_session()
        self.network_confirmed=network_confirmed

    @classmethod
    def _for_worker(cls,campaign):
        """Use only a leased and authorized Overture execution as the transport owner."""
        transport=cls.__new__(cls)
        transport.sender=_worker_session(campaign)
        if campaign.approval.synthetic:
            transport.sender.close()
            transport.sender=campaign.fixture_transport
        transport.campaign=campaign
        transport.network_confirmed=True
        transport.worker_bound=True
        return transport

    def allowed_request(self,operation,url,byte_range,asset):
        """Default policy unchanged; trusted subclasses may use a stricter profile."""
        state=self.campaign.snapshot()['state']
        allowed=(operation=='stac' and url==STAC or operation=='licence' and url in DOC_URLS
            or operation=='directory' and state.get('release') and url==list_url(state['release']))
        if operation=='range':
            allowed=(asset_valid(asset,state.get('release')) and asset in state.get('assets',[])
                and url==asset['url'] and byte_range is not None)
            if allowed:
                start,end=byte_range
                allowed=type(start) is int and type(end) is int and 0<=start<=end<asset['size']
                if end-start+1>self.campaign.caps.max_response_bytes:raise TrialError('byte_limit')
        return allowed

    def observe_response(self,response,request_id):
        """Optional fixed safe header evidence; no response body logging."""

    def _timeouts(self):
        if (getattr(self,'worker_bound',False)
                and self.campaign.transport_policy=='overture_resume_transport_v1'):
            return RESUME_TIMEOUTS
        return LEGACY_TIMEOUTS

    def pinned_asset_etag(self,url,size):
        """Resolve one sanctioned strong version token before a regional Range run."""
        if not getattr(self,'worker_bound',False) or not self.campaign.allow_head(url,size):
            raise TrialError('worker_execution_required')
        if not self.campaign.approval.synthetic and network_permission(explicitly_authorized=True)!='explicitly_authorized':
            raise TrialError('network_prohibited')
        request_id,ticket=self.campaign.reserve('head',url_key=hashlib.sha256(url.encode()).hexdigest(),requested_range=None)
        self.campaign.authorize_send(request_id,ticket)
        response=None;status=None
        connect_timeout,idle_timeout,_ = self._timeouts()
        try:
            response=self.sender.request('HEAD',url,headers={'User-Agent':'VerdantRockLeads/controlled-trial',
                'Accept-Encoding':'identity'},stream=True,allow_redirects=False,verify=True,
                timeout=(connect_timeout,idle_timeout),auth=NoAuth())
            status=int(response.status_code)
            self.campaign.record(request_id,http_status=status)
            fingerprint=ResponseFingerprint.from_body(execution_id=self.campaign.run_id,usage_id=ticket,
                format='geoparquet',parser_version='overture_controlled_range.v1',http_status=status,
                content_type=response.headers.get('Content-Type'),body=b'',body_state='not_captured')
            etag=response.headers.get('ETag')
            error=('http_error' if status!=200 else 'range_invalid' if response.headers.get('Accept-Ranges')!='bytes'
                or response.headers.get('Content-Length')!=str(size) or not isinstance(etag,str)
                or not re.fullmatch(r'"[A-Za-z0-9-]{1,100}"',etag) else None)
            if error:
                self.campaign.record(request_id,error=error,fingerprint=fingerprint,
                                     rejection=ResponseRejection(stage='transport',code=error))
                raise TrialError(error)
            self.campaign.record(request_id,complete=True,fingerprint=fingerprint)
            self.campaign.checkpoint_etag(etag)
            return etag
        except TrialError:
            raise
        except requests.RequestException as error:
            self.campaign.record(request_id,error='needs_reconciliation',uncertain=True,
                                 rejection=ResponseRejection(stage='transport',code='needs_reconciliation'))
            self.campaign.record_failure(request_id,classify_network_error(error,http_status=status))
            raise TrialError('needs_reconciliation') from None
        finally:
            if response is not None:response.close()

    def get(self,operation,url,*,byte_range=None,asset=None,max_bytes=None):
        worker=getattr(self,'worker_bound',False)
        if worker:
            self.campaign.check()
        if (not self.campaign.approval.synthetic
                and network_permission(explicitly_authorized=self.network_confirmed)!='explicitly_authorized'):
            raise TrialError('network_prohibited')
        if not self.allowed_request(operation,url,byte_range,asset):raise TrialError('url_denied')
        request_id,ticket=self.campaign.reserve(operation,url_key=hashlib.sha256(url.encode()).hexdigest(),
            requested_range=list(byte_range) if byte_range else None)
        if worker:
            self.campaign.authorize_send(request_id,ticket)
        elif not self.campaign.approval.synthetic:
            time.sleep(self.campaign.ledger.wait_seconds(ticket))
        credit=self.campaign.snapshot()['state']['calls'][-1]['credit']
        ceiling=min(credit,max_bytes or credit)
        headers={'User-Agent':'VerdantRockLeads/controlled-trial','Accept-Encoding':'identity'}
        if byte_range:
            headers.update(Range=f'bytes={byte_range[0]}-{byte_range[1]}',**{'If-Match':asset['etag']})
        response=None;completed=False;status=None
        content_type=None;body=bytearray();body_state='not_captured'
        body_started=None;body_reader_time=0.0
        connect_timeout,idle_timeout,body_timeout = self._timeouts()
        def fingerprint(state):
            if status is None or not 100<=status<=599:return None
            return ResponseFingerprint.from_body(execution_id=self.campaign.run_id,usage_id=ticket,
                format='geoparquet' if byte_range else 'binary',parser_version='overture_controlled_range.v1',
                http_status=status,content_type=content_type,body=body,body_state=state)
        try:
            response=self.sender.request('GET',url,headers=headers,stream=True,allow_redirects=False,
                verify=True,timeout=(connect_timeout,idle_timeout),auth=NoAuth())
            status=int(response.status_code)
            content_type=response.headers.get('Content-Type')
            self.campaign.record(request_id,http_status=status)
            if status!=(206 if byte_range else 200):raise TrialError('http_error')
            self.observe_response(response,request_id)
            if response.headers.get('Content-Encoding','identity').lower() not in {'','identity'}:
                body_state='unsupported_encoding'
                raise TrialError('response_format')
            length=response.headers.get('Content-Length')
            if length is not None and (not str(length).isdigit() or len(str(length))>12):
                raise TrialError('response_format')
            length=int(length) if length is not None else None
            if length is not None and length>ceiling:
                body_state='too_large'
                raise TrialError('byte_limit')
            if byte_range:
                expected=f'bytes {byte_range[0]}-{byte_range[1]}/{asset["size"]}'
                if (response.headers.get('Content-Range')!=expected
                    or length!=byte_range[1]-byte_range[0]+1):raise TrialError('range_invalid')
                if response.headers.get('ETag')!=asset['etag']:raise TrialError('asset_changed')
            body_state='incomplete';body_started=time.monotonic();deadline=body_started+body_timeout
            response.raw.decode_content=False
            while length is None or len(body)<length:
                if worker:self.campaign.check()
                remaining=ceiling-len(body)
                if remaining<=0:
                    body_state='too_large'
                    raise TrialError('byte_limit')
                read_started=time.monotonic()
                if read_started>=deadline:raise BodyDeadlineExceeded()
                try:
                    data=response.raw.read(min(65536,remaining,(length-len(body)) if length is not None else remaining))
                finally:
                    body_reader_time+=time.monotonic()-read_started
                if not data:
                    if length is not None and len(body)!=length:raise TrialError('response_format')
                    break
                self.campaign.record(request_id,received=len(data));body.extend(data)
                if time.monotonic()>=deadline:raise BodyDeadlineExceeded()
            self.campaign.record(request_id,complete=True,fingerprint=fingerprint('complete'));completed=True
            return bytes(body)
        except TrialError as error:
            if not completed:self.campaign.record(request_id,error=error.code,fingerprint=fingerprint(body_state),
                rejection=ResponseRejection(stage='transport',code=error.code))
            raise
        except Exception as error:
            diagnostic=classify_network_error(error,http_status=status)
            if worker and diagnostic['category']=='read_timeout':
                diagnostic['read_timeout_origin']='body_deadline' if isinstance(error,BodyDeadlineExceeded) else 'transport'
                if body_started is not None:
                    diagnostic['body_elapsed_ms']=round(1000*(time.monotonic()-body_started))
                    diagnostic['body_reader_ms']=round(1000*body_reader_time)
            self.campaign.record(request_id,error='needs_reconciliation',uncertain=True,fingerprint=fingerprint(body_state),
                rejection=ResponseRejection(stage='transport',code='needs_reconciliation'))
            if worker:
                self.campaign.record_failure(request_id,diagnostic)
            else:
                # Fixed diagnostics only, never exception text, URL, headers or response.
                self.campaign.change(lambda con,status,state:state.update(network_diagnostic=diagnostic) and None)
            raise TrialError('needs_reconciliation') from None
        finally:
            if response is not None:response.close()
