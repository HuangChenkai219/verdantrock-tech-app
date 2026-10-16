"""IANA daily occurrences: nonexistent local time skips; fold uses first occurrence."""
from datetime import datetime,timedelta,timezone
from zoneinfo import ZoneInfo
from .contracts import DailySchedule

UTC=timezone.utc


def next_occurrence(schedule:DailySchedule,after:datetime,*,inclusive=False)->datetime:
    if after.tzinfo is None:raise ValueError('aware_clock_required')
    zone=ZoneInfo(schedule.timezone); start=max(schedule.anchor_date,after.astimezone(zone).date())
    h,m,s=map(int,schedule.local_time.split(':'))
    for offset in range(1100):
        day=start+timedelta(days=offset)
        if (day-schedule.anchor_date).days%schedule.every_days:continue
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
        start=datetime(day.year,day.month,day.day,tzinfo=zone).astimezone(UTC)
        candidate=next_occurrence(schedule,start,inclusive=True)
        if after<=candidate<=now:return candidate
    return after
