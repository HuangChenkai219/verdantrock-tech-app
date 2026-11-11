"""IANA daily occurrences: nonexistent local time skips; fold uses first occurrence."""
from datetime import datetime,timedelta,timezone
from zoneinfo import ZoneInfo
from .contracts import DailySchedule

UTC=timezone.utc
DEV_LOCAL_CATCH_UP_SECONDS=3600


def next_occurrence(schedule:DailySchedule,after:datetime,*,inclusive=False)->datetime:
    if after.tzinfo is None:raise ValueError('aware_clock_required')
    zone=ZoneInfo(schedule.timezone); start=max(schedule.anchor_date,after.astimezone(zone).date())
    for offset in range(1100):
        day=start+timedelta(days=offset)
        if (day-schedule.anchor_date).days%schedule.every_days:continue
        for clock in schedule.local_times or [schedule.local_time]:
            h,m,s=map(int,clock.split(':'))
            wall=datetime(day.year,day.month,day.day,h,m,s)
            candidate=wall.replace(tzinfo=zone,fold=0).astimezone(UTC)
            if candidate.astimezone(zone).replace(tzinfo=None)!=wall:continue
            if candidate>after or inclusive and candidate==after:return candidate
    raise ValueError('schedule_range')


def latest_due(schedule:DailySchedule,after:datetime,now:datetime)->datetime:
    """Bounded coalescing, no day-by-day traversal of an arbitrary downtime."""
    zone=ZoneInfo(schedule.timezone)
    for offset in range(1100):
        day=now.astimezone(zone).date()-timedelta(days=offset)
        if day<schedule.anchor_date:break
        if (day-schedule.anchor_date).days%schedule.every_days:continue
        for clock in reversed(schedule.local_times or [schedule.local_time]):
            h,m,s=map(int,clock.split(':'))
            wall=datetime(day.year,day.month,day.day,h,m,s)
            candidate=wall.replace(tzinfo=zone,fold=0).astimezone(UTC)
            if candidate.astimezone(zone).replace(tzinfo=None)!=wall:continue
            if after<=candidate<=now:return candidate
    return after


def dispatch_due(schedule:DailySchedule, first_due:datetime, now:datetime, *, catch_up_limit:int|None=None):
    """Choose at most one slot. The limit is an optional runtime policy for DEV_LOCAL."""
    if schedule.missed_policy == 'coalesce':
        due = latest_due(schedule,first_due,now)
        if catch_up_limit is None or (now-due).total_seconds() <= catch_up_limit:
            return due
    elif (now-first_due).total_seconds() <= schedule.grace_seconds:
        return first_due
    return None
