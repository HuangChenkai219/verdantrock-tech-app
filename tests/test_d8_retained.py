"""Genuine retained records, offline only; every target is a fresh temp database."""
from pathlib import Path
from datetime import datetime,timezone
import json,sqlite3
from uuid import uuid4

import pytest

ROOT=Path(__file__).resolve().parents[1]


def prepared(tmp_path):
    from verdantrock_leads.lead_collection.retained_acra import freeze_snapshot,RetainedAcraSnapshot
    from verdantrock_leads.lead_collection.business_ingress import BusinessIngress
    from verdantrock_leads.config import load_config
    from verdantrock_leads.multi_source.service import migrate
    config=load_config('config');config.app.database_url='sqlite:///'+(tmp_path/'leads.sqlite3').as_posix();migrate(config)
    freeze_snapshot(ROOT/'data/leads.sqlite3',tmp_path)
    source=RetainedAcraSnapshot(tmp_path,config_dir=ROOT/'config')
    BusinessIngress.initialize(tmp_path/'leads.sqlite3',source.snapshot_id)
    return source,BusinessIngress(tmp_path/'leads.sqlite3',source)


def query():
    from verdantrock_leads.lead_collection.provider_protocol import ProviderQuery
    return ProviderQuery(provider='sg_acra',country_code='SG',region='sg_west_tile8',bbox=(103,1,104,2),industry='ready_mix_concrete_manufacturer',industry_priority=1,provider_priority=1,purposes=['registry_identity'],queries=[],configuration_hash='a'*64,query_id=uuid4(),budget={'max_requests':0,'max_records':20,'max_bytes':2097152,'max_cost_usd':'0'})


def test_real_retained_adaptation_keeps_identity_evidence_and_rights(tmp_path):
    source,_=prepared(tmp_path);batch=source.batch(query())
    assert batch.synthetic is False and len(batch.records)==7 and batch.network_requests==0
    assert all(not r.synthetic and r.registry and r.grant and r.registry.registration_number==r.source_record_id for r in batch.records)
    assert all(set(r.fields)=={'company_name'} and r.geometry is None and r.region=='' for r in batch.records)
    assert all('facility_unknown' in r.quality_flags and r.evidence_reference for r in batch.records)
    assert source.summary()['new_collection'] is False


def test_canonical_business_commit_idempotency_and_reopen(tmp_path):
    from verdantrock_leads.lead_collection.business_ingress import BusinessIngress
    from verdantrock_leads.lead_collection.service import LeadCollectionService
    source,store=prepared(tmp_path);batch=source.batch(query())
    result=store.persist(batch,execution_id='first',plan_id='plan',actor='isolated-worker',countries=['SG'])
    assert result['business_ingested'] and result['counts']['created']==7
    assert store.persist(batch,execution_id='first',plan_id='plan',actor='isolated-worker',countries=['SG'])==result
    duplicate=store.persist(batch,execution_id='second',plan_id='plan',actor='isolated-worker',countries=['SG'])
    assert duplicate['counts']['duplicate']==7 and not duplicate['business_ingested']
    assert BusinessIngress(tmp_path/'leads.sqlite3',source).receipt('sg_acra','first')==result
    with sqlite3.connect(tmp_path/'leads.sqlite3') as c:
        assert c.execute('SELECT count(*) FROM acra_candidates').fetchone()[0]==7
        assert c.execute('SELECT count(*) FROM acra_observations').fetchone()[0]==7
        assert c.execute('SELECT count(*) FROM companies').fetchone()[0]==0
        assert c.execute("SELECT count(*) FROM acra_candidates WHERE sales_approval!='pending'").fetchone()[0]==0


def test_snapshot_tamper_unlicensed_country_and_transaction_failure(tmp_path):
    source,store=prepared(tmp_path);batch=source.batch(query())
    with pytest.raises(ValueError,match='country'):store.persist(batch,execution_id='bad',plan_id='p',actor='w',countries=['MY'])
    with pytest.raises(RuntimeError):store.persist(batch,execution_id='rollback',plan_id='p',actor='w',countries=['SG'],failpoint=lambda stage:(_ for _ in ()).throw(RuntimeError('interrupt')))
    assert store.receipt('sg_acra','rollback') is None
    with sqlite3.connect(tmp_path/'leads.sqlite3') as c:assert c.execute('SELECT count(*) FROM acra_candidates').fetchone()[0]==0
    altered=batch.model_copy(deep=True);altered.records[0].fields['company_name']='forged'
    with pytest.raises(ValueError):store.persist(altered,execution_id='forged',plan_id='p',actor='w',countries=['SG'])
    target=tmp_path/'retained-acra.json';target.write_bytes(target.read_bytes()+b' ')
    with pytest.raises(ValueError,match='snapshot_changed'):source.batch(query())


def test_synthetic_input_can_never_reach_canonical_business_store(tmp_path):
    from test_d7_ingress import batch as synthetic_batch
    source,store=prepared(tmp_path)
    with pytest.raises(ValueError,match='real_retained_required'):
        store.persist(synthetic_batch(),execution_id='test',plan_id='p',actor='w',countries=['SG'])
    assert store.receipt('sg_acra','test') is None


def test_retained_budget_and_untrusted_rights_mirror_fail_closed(tmp_path):
    source,store=prepared(tmp_path);q=query()
    with pytest.raises(ValueError,match='byte_limit'):source.batch(q.model_copy(update={'budget':q.budget.model_copy(update={'max_bytes':1024})}))
    changed=source.batch(q);changed.records[0].rights.csv_export='denied'
    with pytest.raises(ValueError,match='rights_mismatch'):store.persist(changed,execution_id='mirror',plan_id='p',actor='w',countries=['SG'])
    assert store.receipt('sg_acra','mirror') is None


def test_duplicate_keeps_human_judgments_and_sales_separate(tmp_path):
    source,store=prepared(tmp_path);batch=source.batch(query())
    receipt=store.persist(batch,execution_id='initial',plan_id='p',actor='w',countries=['SG'])
    with sqlite3.connect(tmp_path/'leads.sqlite3') as c:
        # Test-only setup of an existing independent decision, never source data.
        c.execute("UPDATE acra_candidates SET status='needs_recheck' WHERE id=?",(receipt['candidate_ids'][0],))
        before=c.execute('SELECT * FROM acra_candidates ORDER BY id').fetchall()
    duplicate=store.persist(batch,execution_id='duplicate',plan_id='p',actor='w',countries=['SG'])
    assert duplicate['counts']['duplicate']==7 and not duplicate['business_ingested']
    with sqlite3.connect(tmp_path/'leads.sqlite3') as c:assert before==c.execute('SELECT * FROM acra_candidates ORDER BY id').fetchall()
