"""Bounded uncached HTTP; never propagate response bodies, keys or raw exceptions."""
import json
import time
import requests
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from .google_errors import parse_google_error
from .types import ProviderError,legacy_network_client
from .usage import UsageLedger
from .config import Limits


def _google_error_code(response, fallback: str, max_bytes: int) -> str:
    """Compatibility wrapper for callers needing just the public code."""
    return parse_google_error(response, fallback, max_bytes)[0]


def _retry_after_seconds(value: str) -> float | None:
    """Both RFC delay-seconds and HTTP-date, without persisting header text."""
    if value.isdigit():
        # Bound parsing even if an untrusted server supplies an enormous number.
        return float(value) if len(value)<10 else float('inf')
    try:
        date=parsedate_to_datetime(value)
        if date.tzinfo is None:return None
        return max(0,(date-datetime.now(timezone.utc)).total_seconds())
    except (TypeError,ValueError,OverflowError):return None


class Transport:
    def __init__(self, ledger: UsageLedger, provider: str, run_id: str, limits: Limits,
                 user_agent: str, session=None, sleeper=time.sleep, retry_policy=None):
        # Fixtures do not grant execution authority. A legacy transport cannot
        # create a live Session or accept a real requests Session.
        if legacy_network_client(session):
            raise ProviderError('worker_execution_required')
        self.ledger, self.provider, self.run_id, self.limits = ledger, provider, run_id, limits
        self.user_agent = user_agent
        self.session = session
        self.sleeper = sleeper
        self.last_attempt = None
        self.response_bytes_received = 0
        self.http_status_codes: list[int] = []
        self.retry_policy = retry_policy

    def request(self, method: str, url: str, *, operation: str, sku: str, cost: int,
                headers: dict | None = None, json: dict | None = None, data=None) -> dict:
        retry_delay = 0.0
        for attempt in range(self.limits.retries + 1):
            interval = (max(0, self.limits.min_interval_seconds - (time.monotonic() - self.last_attempt))
                        if self.last_attempt is not None else 0)
            self.sleeper(max(interval, retry_delay))
            ticket = self.ledger.reserve(self.provider, self.run_id, operation, sku, cost, self.limits)
            self.sleeper(self.ledger.wait_seconds(ticket))
            self.last_attempt = time.monotonic()
            response = None
            diagnostics = None
            code = "network_error"
            retryable = True
            try:
                response = self.session.request(method, url, headers={"User-Agent": self.user_agent, **(headers or {})},
                    json=json, data=data, timeout=self.limits.timeout_seconds, stream=True, allow_redirects=False)
                self.http_status_codes.append(int(response.status_code))
                if response.status_code != 200:
                    code = "http_error"
                    retryable = response.status_code in {429, 500, 502, 503, 504}
                    if self.provider == 'osm' and response.status_code == 429:
                        retryable = False
                    # No raw response text/error messages. Honour Retry-After; refuse waits >60s.
                    raw_delay = response.headers.get("Retry-After", "")
                    maximum = self.retry_policy.max_backoff_seconds if self.retry_policy else 60
                    base = self.retry_policy.backoff_base_seconds if self.retry_policy else 2
                    requested_delay = _retry_after_seconds(raw_delay)
                    retry_delay = requested_delay if requested_delay is not None else min(maximum, base ** (attempt + 1))
                    if retry_delay > maximum:
                        retryable = False
                    if response.status_code in {401, 403}:
                        public_code = "api_access_denied"
                    elif response.status_code == 429:
                        public_code = "api_quota"
                    else:
                        public_code = f"api_http_{response.status_code}"
                    if self.provider == "google_places":
                        public_code, diagnostics = parse_google_error(response, public_code, self.limits.max_response_mb * 1024 * 1024)
                else:
                    content = bytearray()
                    for chunk in response.iter_content(chunk_size=65536):
                        content.extend(chunk)
                        self.response_bytes_received += len(chunk)
                        if len(content) > self.limits.max_response_mb * 1024 * 1024:
                            code, retryable = "response_limit", False
                            raise ProviderError("response_limit")
                    try:
                        value = __import__("json").loads(content)
                    except (ValueError, UnicodeError):
                        code, retryable = "format_error", False
                        raise ProviderError("response_format") from None
                    if not isinstance(value, dict) or "error" in value:
                        code, retryable = "format_error", False
                        raise ProviderError("response_format")
                    self.ledger.finish(ticket, "ok")
                    return value
            except ProviderError as exc:
                self.ledger.finish(ticket, code)
                raise ProviderError(exc.code, diagnostics=exc.diagnostics) from None
            except Exception as exc:
                # Transport libraries can include full URL/credentials/body in exception text.
                public_code, code = "network_error", "network_error"
                if self.provider == 'osm':
                    from .reliability import network_code
                    public_code = network_code(exc)
                    base = self.retry_policy.backoff_base_seconds if self.retry_policy else 2
                    maximum = self.retry_policy.max_backoff_seconds if self.retry_policy else 60
                    retry_delay = min(maximum, base ** (attempt + 1))
            finally:
                if response is not None:
                    response.close()
            self.ledger.finish(ticket, code)
            if not retryable or attempt == self.limits.retries:
                raise ProviderError(public_code, diagnostics=diagnostics) from None
        raise ProviderError("request_failed")
