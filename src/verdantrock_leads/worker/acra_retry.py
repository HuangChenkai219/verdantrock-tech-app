"""Decide whether a settled ACRA read can use a fresh, authorized attempt."""

from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import format_datetime, parsedate_to_datetime
from math import ceil
import re
from typing import Literal


RETRYABLE_HTTP_STATUSES = frozenset({502, 503, 504})
READ_ONLY_OPERATIONS = frozenset({"metadata", "discovery"})
MAX_RETRY_AFTER_SECONDS = 86_400
MIN_RETRY_DELAY_SECONDS = 13
MAX_RETRY_DELAY_SECONDS = 60


@dataclass(frozen=True)
class RetryAfter:
    status: Literal["missing", "invalid", "valid", "too_long"]
    delay_seconds: int | None = None


@dataclass(frozen=True)
class RetryDecision:
    delay_seconds: int | None
    reason: str


def parse_retry_after(value: object, *, now: datetime | None = None) -> RetryAfter:
    """Project one delay-seconds or IMF-fixdate header into safe bounded data."""
    if value is None:
        return RetryAfter("missing")
    if not isinstance(value, str) or len(value) > 128 or not value.isascii():
        return RetryAfter("invalid")
    header = value.strip(" \t")
    if re.fullmatch(r"[0-9]+", header):
        seconds = int(header)
    else:
        try:
            target = parsedate_to_datetime(header)
            if target.tzinfo is not timezone.utc or format_datetime(target, usegmt=True) != header:
                return RetryAfter("invalid")
            anchor = now if now is not None else datetime.now(timezone.utc)
            seconds = max(0, ceil((target - anchor).total_seconds()))
        except (TypeError, ValueError, OverflowError):
            return RetryAfter("invalid")
    if seconds > MAX_RETRY_AFTER_SECONDS:
        return RetryAfter("too_long")
    return RetryAfter("valid", seconds)


def decide_retry(operation: str, *, outcome: str, attempts: int, remaining_attempts: int,
                 remaining_seconds: float, http_status: int | None = None,
                 retry_after: RetryAfter = RetryAfter("missing")) -> RetryDecision:
    """Require confirmed HTTP and new budget. The caller owns the send fence."""
    if outcome != "confirmed_http":
        return RetryDecision(None, "retry_outcome_unproven")
    if type(http_status) is int and http_status == 429:
        return RetryDecision(None, "retry_shared_cooldown")
    if not isinstance(operation, str) or operation not in READ_ONLY_OPERATIONS:
        return RetryDecision(None, "retry_operation_ineligible")
    if type(http_status) is not int or http_status not in RETRYABLE_HTTP_STATUSES:
        return RetryDecision(None, "retry_http_ineligible")
    if type(attempts) is not int or attempts != 1:
        return RetryDecision(None, "retry_attempt_limit")
    if type(remaining_attempts) is not int or remaining_attempts < 1:
        return RetryDecision(None, "retry_budget_exhausted")

    if not isinstance(retry_after, RetryAfter):
        return RetryDecision(None, "retry_after_invalid")
    delay = MIN_RETRY_DELAY_SECONDS
    if retry_after.status == "too_long":
        return RetryDecision(None, "retry_after_exceeds_cap")
    if retry_after.status == "valid" and type(retry_after.delay_seconds) is int and retry_after.delay_seconds >= 0:
        delay = max(delay, retry_after.delay_seconds)
    elif retry_after.status != "missing" or retry_after.delay_seconds is not None:
        return RetryDecision(None, "retry_after_invalid")
    if delay > MAX_RETRY_DELAY_SECONDS:
        return RetryDecision(None, "retry_after_exceeds_cap")
    if type(remaining_seconds) not in {int, float} or not delay < remaining_seconds < float("inf"):
        return RetryDecision(None, "retry_deadline")
    return RetryDecision(delay, "retry_transient_http")
