"""Bounded uncached HTTP; never propagate response bodies, keys or raw exceptions."""
import json
import time
from email.utils import parsedate_to_datetime
import requests
from .types import ProviderError
from .usage import UsageLedger
from .config import Limits


class Transport:
    def __init__(self, ledger: UsageLedger, provider: str, run_id: str, limits: Limits,
                 user_agent: str, session=None, sleeper=time.sleep):
        self.ledger, self.provider, self.run_id, self.limits = ledger, provider, run_id, limits
        self.user_agent = user_agent
        self.session = session or requests.Session()
        self.sleeper = sleeper
        self.last_attempt = None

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
            code = "network_error"
            retryable = True
            try:
                response = self.session.request(method, url, headers={"User-Agent": self.user_agent, **(headers or {})},
                    json=json, data=data, timeout=self.limits.timeout_seconds, stream=True, allow_redirects=False)
                if response.status_code != 200:
                    code = "http_error"
                    retryable = response.status_code in {429, 500, 502, 503, 504}
                    # No raw response text/error messages. Honour Retry-After; refuse waits >60s.
                    raw_delay = response.headers.get("Retry-After", "")
                    retry_delay = float(raw_delay) if raw_delay.isdigit() else min(60, 2 ** (attempt + 1))
                    if retry_delay > 60:
                        retryable = False
                    if response.status_code in {401, 403}:
                        public_code = "api_access_denied"
                    elif response.status_code == 429:
                        public_code = "api_quota"
                    else:
                        public_code = f"api_http_{response.status_code}"
                else:
                    content = bytearray()
                    for chunk in response.iter_content(chunk_size=65536):
                        content.extend(chunk)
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
                raise ProviderError(exc.code) from None
            except Exception:
                # Transport libraries can include full URL/credentials/body in exception text.
                public_code, code = "network_error", "network_error"
            finally:
                if response is not None:
                    response.close()
            self.ledger.finish(ticket, code)
            if not retryable or attempt == self.limits.retries:
                raise ProviderError(public_code) from None
        raise ProviderError("request_failed")
