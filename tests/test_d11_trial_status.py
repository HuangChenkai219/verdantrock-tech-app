from pathlib import Path
import shutil
import pytest

ROOT=Path(__file__).resolve().parents[1]


def evidence(tmp_path):
    for name in ['intent.json','attempt-consumed.json','request-result.json','integrity.json']:
        shutil.copyfile(ROOT/'desktop/evidence/d10_trial'/name,tmp_path/name)
    return tmp_path


def test_actual_persistent_timeout_is_consumed_unknown_and_not_ingested(tmp_path):
    from verdantrock_leads.lead_collection.trial_status import trial_status
    value=trial_status(evidence(tmp_path))
    assert value['status']=='ATTEMPT_CONSUMED_TIMEOUT'
    assert value['attempts']==1 and value['timeout_seconds']==35
    assert value['response_verified'] is False and value['request_sent']=='unknown'
    assert value['objects'] is None and value['response_bytes'] is None
    assert value['authorization_consumed'] and value['new_authorization_required']
    assert not value['package_generated'] and not value['worker_ingested']
    assert value['ingested_count']==0 and not value['current_execution_enabled']
    assert value['last_proven_stage']=='attempt_consumed_before_https'
    assert value['query_sha256']=='c78a0e401a21b98bc4a852b075a47043760477c7105ab417645ed043110d5b0b'
    assert value['scope']['bbox'][0]==103.72613079999996


@pytest.mark.parametrize('name',['intent.json','attempt-consumed.json','request-result.json','integrity.json'])
def test_missing_or_tampered_evidence_never_becomes_ready(tmp_path,name):
    from verdantrock_leads.lead_collection.trial_status import trial_status
    path=evidence(tmp_path)/name;path.write_bytes(path.read_bytes()+b' ')
    with pytest.raises(ValueError):trial_status(tmp_path)
    path.unlink()
    with pytest.raises(ValueError):trial_status(tmp_path)


def test_historical_proposal_is_pinned_independently_of_current_configuration(tmp_path):
    from verdantrock_leads.lead_collection.trial_status import trial_status,PROPOSAL
    file=tmp_path/'proposal.json';shutil.copyfile(PROPOSAL,file)
    assert trial_status(evidence(tmp_path),file)['query_sha256']
    file.write_bytes(file.read_bytes()+b' ')
    with pytest.raises(ValueError):trial_status(tmp_path,file)
