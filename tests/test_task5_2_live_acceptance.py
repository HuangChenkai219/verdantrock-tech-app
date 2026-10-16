"""Acceptance instrumentation uses protocol fixtures only, never live HTTP."""
import importlib.util
import json
from pathlib import Path
import sys
import pytest
from test_task5_2_acra_adapter import DATASET,NOW,metadata,row,page
from verdantrock_leads.b2b_sources.acra.config import load_acra
from verdantrock_leads.b2b_sources.acra.adapter import ACRAError

sys.path.insert(0,str(Path('scripts').resolve()))
spec=importlib.util.spec_from_file_location('acra_live_acceptance',Path('scripts/task5_2_live_acceptance.py'))
runner=importlib.util.module_from_spec(spec);spec.loader.exec_module(runner)


class OfflineMetadata:
    def get(self,operation,dataset_id):
        assert operation=='metadata' and dataset_id==DATASET
        return metadata()


def test_receipt_counts_overlap_and_excludes_raw_private_or_company_content():
    adapter=runner.AggregateAuditAdapter(load_acra('config'),OfflineMetadata(),synthetic=True)
    schema=adapter.metadata(DATASET)
    primary,_=adapter.parse_page(page([row()]),schema,side='primary',code='23951',limit=10,offset=0,observed_at=NOW)
    secondary,_=adapter.parse_page(page([row(secondary_ssic_code='23951'),
        row(uen='202612346B',secondary_ssic_code='23951')]),schema,side='secondary',code='23951',limit=10,offset=0,observed_at=NOW)
    assert len(primary)==1 and len(secondary)==2
    evidence=adapter.aggregate()
    assert evidence['distinct_received_valid_uen']==2 and evidence['primary_secondary_duplicate_uen']==1
    assert evidence['valid_uen_records']==3 and evidence['metadata']['schema_valid']
    saved=json.dumps(evidence)
    for forbidden in ('PRIVATE','personal@example','SYNTHETIC CONCRETE','202612345A','202612346B'):
        assert forbidden not in saved


def test_receipt_retains_received_count_when_filter_validation_fails():
    adapter=runner.AggregateAuditAdapter(load_acra('config'),OfflineMetadata(),synthetic=True)
    schema=adapter.metadata(DATASET)
    with pytest.raises(ACRAError,match='filter_unverified'):
        adapter.parse_page(page([row(primary_ssic_code='99999')]),schema,side='primary',code='23951',limit=10,offset=0,observed_at=NOW)
    evidence=adapter.aggregate()
    assert evidence['pages'][0]['received_records']==1 and evidence['pages'][0]['exact_filter_matches']==0
    assert evidence['primary_secondary_duplicate_uen'] is None


def test_acceptance_runner_refuses_changed_user_scope():
    config=load_acra('config');runner.authorize_scope(config)
    config.pilot.code='23959'
    with pytest.raises(ValueError,match='scope'):runner.authorize_scope(config)
