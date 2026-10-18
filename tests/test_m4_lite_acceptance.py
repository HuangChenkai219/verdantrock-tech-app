"""Acceptance classification cannot hide uncontained P0 or missing evidence."""
import importlib.util
from pathlib import Path


def module():
    path=Path(__file__).resolve().parents[1]/'scripts/m4_lite_acceptance.py'
    spec=importlib.util.spec_from_file_location('m4_lite_acceptance',path)
    result=importlib.util.module_from_spec(spec);spec.loader.exec_module(result)
    return result


def test_ready_with_deferred_external_source_is_never_production_ready():
    m=module();checks={name:True for name in m.REQUIRED_CHECKS}
    result=m.evaluate(checks,[dict(id='source',severity='P1',safely_isolated=True,isolation_verified=True,feature_enabled=False)])
    assert result['desktop_status']=='READY_FOR_DESKTOP_SHELL'
    assert result['deferred_status']=='DEFERRED_NON_GATING' and result['production_ready'] is False


def test_uncontained_p0_blocks_even_when_all_smoke_tests_pass():
    m=module()
    result=m.evaluate(dict.fromkeys(m.REQUIRED_CHECKS,True),[dict(id='bad',severity='P0',feature_enabled=True)])
    assert result['desktop_status']=='BLOCKED_BY_P0' and result['blocking_issue_ids']==['bad']


def test_isolation_claim_without_verification_cannot_hide_p0():
    m=module()
    result=m.evaluate(dict.fromkeys(m.REQUIRED_CHECKS,True),[dict(id='bad',severity='P0',safely_isolated=True,feature_enabled=False)])
    assert result['desktop_status']=='BLOCKED_BY_P0'


def test_disabled_verified_p0_can_be_deferred_without_weakening_checks():
    m=module()
    result=m.evaluate(dict.fromkeys(m.REQUIRED_CHECKS,True),[dict(id='closed',severity='P0',safely_isolated=True,isolation_verified=True,feature_enabled=False)])
    assert result['desktop_status']=='READY_FOR_DESKTOP_SHELL' and result['production_ready'] is False


def test_missing_evidence_does_not_emit_false_ready_or_invent_a_p0_defect():
    m=module();checks=dict.fromkeys(m.REQUIRED_CHECKS,True);checks.pop('core_tests')
    result=m.evaluate(checks,[])
    assert result['desktop_status'] is None and result['assessment_state']=='incomplete'


def test_formal_data_change_or_unauthorized_http_is_never_waived():
    m=module();checks=dict.fromkeys(m.REQUIRED_CHECKS,True)
    assert m.evaluate(checks,[],external_http_requests=1)['desktop_status']=='BLOCKED_BY_P0'
    assert m.evaluate(checks,[],formal_databases_unchanged=False)['desktop_status']=='BLOCKED_BY_P0'
