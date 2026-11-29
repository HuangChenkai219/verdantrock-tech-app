"""Fixed-clock checks for the existing Worker calendar as used by ACRA automation."""
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from verdantrock_leads.worker.acra_automation_schedule import (
    AcraAutomationSchedule,
    evaluate_schedule,
)


def at(day, hour=0, minute=0, second=0):
    return datetime(2026, 11, day, hour, minute, second, tzinfo=UTC)


def test_automation_defaults_to_off_and_never_selects_a_slot_when_disabled():
    settings = AcraAutomationSchedule()
    assert settings.model_dump() == {
        'enabled': False,
        'timezone': 'Asia/Shanghai',
        'local_time': '08:00',
        'missed_policy': 'skip',
        'shards': ['Others'],
        'background': False,
    }
    decision = evaluate_schedule(settings, now=at(29), next_run_at=at(29))
    assert decision.next_run_at is None
    assert decision.due_at is None
    assert decision.occurrence_key is None


@pytest.mark.parametrize('change', [
    {'timezone': 'invalid/timezone'},
    {'local_time': '8:00'},
    {'local_time': '24:00'},
    {'local_time': '08:60'},
    {'local_time': '08:00:01'},
    {'missed_policy': 'all'},
    {'shards': []},
    {'shards': ['A', 'A']},
    {'shards': ['*']},
    {'shards': ['A', 'C', 'Others', 'A']},
    {'enabled': 'true'},
    {'background': 'false'},
])
def test_settings_validate_bounded_cadence_and_shards(change):
    with pytest.raises(ValidationError):
        AcraAutomationSchedule(**change)


def test_initialize_from_current_time_and_do_not_replay_disabled_interval():
    settings = AcraAutomationSchedule(enabled=True, missed_policy='coalesce')
    decision = evaluate_schedule(settings, now=at(29, 0, 5), next_run_at=None)
    assert decision.next_run_at == at(30)
    assert decision.due_at is None
    assert decision.occurrence_key is None


def test_uses_local_date_in_original_daily_occurrence_key():
    settings = AcraAutomationSchedule(enabled=True, local_time='00:00')
    decision = evaluate_schedule(settings, now=at(28, 16), next_run_at=None)
    assert decision.due_at == at(28, 16)
    assert decision.occurrence_key == 'daily:2026-11-29'
    assert decision.next_run_at == at(29, 16)


def test_advanced_cursor_survives_restart_and_clock_rollback():
    settings = AcraAutomationSchedule(enabled=True)
    decision = evaluate_schedule(settings, now=at(29), next_run_at=at(29))
    assert decision.occurrence_key == 'daily:2026-11-29'
    persisted = decision.next_run_at.isoformat()
    for now in (at(29), at(28, 23), at(29, 0, 1)):
        restart = evaluate_schedule(settings, now=now, next_run_at=datetime.fromisoformat(persisted))
        assert restart.next_run_at == at(30)
        assert restart.due_at is None
        assert restart.occurrence_key is None


@pytest.mark.parametrize(('policy', 'now', 'due_at'), [
    ('skip', at(29, 0, 1), at(29)),
    ('skip', at(29, 0, 1, 1), None),
    ('coalesce', at(29, 1), at(29)),
    ('coalesce', at(29, 1, 0, 1), None),
])
def test_a_forward_jump_only_considers_latest_slot_within_policy_window(policy, now, due_at):
    settings = AcraAutomationSchedule(enabled=True, missed_policy=policy)
    decision = evaluate_schedule(settings, now=now, next_run_at=at(21))
    assert decision.next_run_at == at(30)
    assert decision.due_at == due_at
    assert decision.occurrence_key == ('daily:2026-11-29' if due_at is not None else None)


def test_dst_missing_time_skips_day():
    settings = AcraAutomationSchedule(enabled=True, timezone='America/New_York', local_time='02:30')
    now = datetime(2026, 3, 8, tzinfo=UTC)
    decision = evaluate_schedule(settings, now=now, next_run_at=None)
    assert decision.next_run_at == datetime(2026, 3, 9, 6, 30, tzinfo=UTC)
    assert decision.occurrence_key is None


def test_dst_overlap_uses_first_fold_and_does_not_repeat():
    settings = AcraAutomationSchedule(enabled=True, timezone='America/New_York', local_time='01:30')
    first = at(1, 5, 30)
    planned = evaluate_schedule(settings, now=first - timedelta(minutes=30), next_run_at=None)
    assert planned.next_run_at == first
    dispatch = evaluate_schedule(settings, now=first, next_run_at=planned.next_run_at)
    assert dispatch.occurrence_key == 'daily:2026-11-01'
    assert dispatch.next_run_at == at(2, 6, 30)
    second = evaluate_schedule(settings, now=at(1, 6, 30), next_run_at=dispatch.next_run_at)
    assert second.occurrence_key is None
    assert second.next_run_at == dispatch.next_run_at


def test_rejects_naive_clocks_and_cursor_that_does_not_match_a_scheduled_slot():
    settings = AcraAutomationSchedule(enabled=True)
    with pytest.raises(ValueError, match='aware_clock_required'):
        evaluate_schedule(settings, now=at(29).replace(tzinfo=None), next_run_at=None)
    with pytest.raises(ValueError, match='aware_clock_required'):
        evaluate_schedule(settings, now=at(29), next_run_at=at(29).replace(tzinfo=None))
    with pytest.raises(ValueError, match='schedule_cursor_mismatch'):
        evaluate_schedule(settings, now=at(29), next_run_at=at(28, 0, 1))
