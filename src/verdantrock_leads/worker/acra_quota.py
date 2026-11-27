"""Conservative ACRA C policy over the single, existing canonical usage ledger."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from math import isfinite

from .contracts import WorkerError


PROVIDER = "sg_acra"
INTERVAL_SECONDS = 13
WINDOWS = ((10, 2), (60, 5))
OPERATION_CAPS = {"acra_metadata": 2, "acra_initiate_download": 1,
                  "acra_poll_download": 2, "acra_download_file": 1}
FILE = "acra_download_file"


def _day_bounds(now):
    start = now.astimezone(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    return start, start + timedelta(days=1)


def _usage_time(created_at, scheduled_at):
    # Earlier writers used 0 for unscheduled attempts, so include creation as
    # the lower bound rather than dropping those reservations from the window.
    created = datetime.fromisoformat(created_at)
    if created.utcoffset() is None or not isfinite(scheduled_at):
        raise WorkerError("unsafe_resume")
    return max(created.timestamp(), scheduled_at)


def _shared_slots(con, now, usage_id):
    cutoff = now - timedelta(seconds=60)
    return sorted(_usage_time(created, slot) for created, slot in con.execute(
        """SELECT created_at,scheduled_at FROM provider_usage WHERE provider=? AND id!=?
           AND (scheduled_at>=? OR julianday(created_at)>=julianday(?))""",
        (PROVIDER, usage_id, cutoff.timestamp(), cutoff.isoformat())))


@dataclass(frozen=True)
class AcraCQuota:
    # Internal cap for this controlled pilot, including the signed file. It is
    # unrelated to the historical five-attempt discovery policy or vendor quota.
    daily_attempts: int = 6

    def __post_init__(self):
        if type(self.daily_attempts) is not int or self.daily_attempts < 1:
            raise ValueError("invalid_acra_internal_daily_budget")

    def day_usage(self, con, now):
        start, end = _day_bounds(now)
        count = con.execute("""SELECT count(*) FROM provider_usage WHERE provider=? AND
            (substr(created_at,1,10)=? OR (scheduled_at>=? AND scheduled_at<?))""",
            (PROVIDER, start.date().isoformat(), start.timestamp(), end.timestamp())).fetchone()[0]
        return count, end

    def _check_day(self, con, now):
        count, end = self.day_usage(con, now)
        # This check includes the existing reservation. An exception rolls back
        # the original insert on admission or prevents sending at handoff.
        if count > self.daily_attempts:
            raise WorkerError("request_budget")
        return end

    @staticmethod
    def _check_run(con, usage_id, run, operation):
        if operation not in OPERATION_CAPS:
            raise WorkerError("authorization_scope")
        history = con.execute("""SELECT u.operation,u.status,c.http_status FROM provider_usage u
            LEFT JOIN worker_provider_calls c ON c.usage_id=u.id
            WHERE u.provider=? AND u.run_id=? AND u.id!=?""", (PROVIDER, run, usage_id)).fetchall()
        if any(old not in OPERATION_CAPS for old, _, _ in history):
            raise WorkerError("authorization_scope")
        # No retry of a request, including an attempt whose outcome is unknown.
        if any(status in {"reserved", "network_error", "UNKNOWN"} for _, status, _ in history):
            raise WorkerError("unsafe_resume")
        if any(status != "ok" or http in {401, 403, 429} for _, status, http in history):
            raise WorkerError("api_http_error")
        if (sum(previous == operation for previous, _, _ in history) >= OPERATION_CAPS[operation]
                or operation != FILE and sum(previous != FILE for previous, _, _ in history) >= 5):
            raise WorkerError("request_budget")

    def record(self, con, usage_id):
        """Allocate a slot inside UsageLedger's original reservation transaction."""
        provider, run, created_at, operation, cost = con.execute(
            "SELECT provider,run_id,created_at,operation,cost_microusd FROM provider_usage WHERE id=?",
            (usage_id,)).fetchone()
        if provider != PROVIDER or cost != 0:
            raise WorkerError("authorization_scope")
        now = datetime.fromisoformat(created_at)
        self._check_run(con, usage_id, run, operation)
        end = self._check_day(con, now)
        slots = _shared_slots(con, now, usage_id)
        scheduled = max(now.timestamp(), slots[-1] + INTERVAL_SECONDS) if slots else now.timestamp()
        for seconds, ceiling in WINDOWS:
            if len(slots) >= ceiling:
                scheduled = max(scheduled, slots[-ceiling] + seconds)
        if scheduled - now.timestamp() > 60 or scheduled >= end.timestamp():
            raise WorkerError("rate_limit_busy")
        con.execute("UPDATE provider_usage SET scheduled_at=? WHERE id=?", (scheduled, usage_id))

    def start(self, con, usage_id, now):
        """Check the actual handoff, because a reserved slot may have slipped."""
        row = con.execute("""SELECT run_id,created_at,operation,status,scheduled_at
            FROM provider_usage WHERE id=? AND provider=?""", (usage_id, PROVIDER)).fetchone()
        if row is None or row[3] != "reserved":
            raise WorkerError("unsafe_resume")
        when = now.astimezone(timezone.utc)
        if when.date() != datetime.fromisoformat(row[1]).date() or when.timestamp() < row[4]:
            raise WorkerError("rate_limit_busy")
        self._check_run(con, usage_id, row[0], row[2])
        self._check_day(con, when)
        start = when.timestamp()
        slots = _shared_slots(con, when, usage_id)
        if any(abs(start - old) < INTERVAL_SECONDS for old in slots):
            raise WorkerError("rate_limit_busy")
        for seconds, ceiling in WINDOWS:
            bounds = [start, *(v for v in slots if start - seconds < v <= start)]
            if any(sum(begin <= v < begin + seconds for v in slots) >= ceiling for begin in bounds):
                raise WorkerError("rate_limit_busy")
        con.execute("UPDATE provider_usage SET scheduled_at=? WHERE id=?", (start, usage_id))
