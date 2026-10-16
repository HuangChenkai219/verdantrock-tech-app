"""Temporary database and injected HTTP only; exercise the real acceptance entry."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from verdantrock_leads.b2b_sources.acra.db import ACRARun, ACRACall
from test_task5_2_acra_service import setup_db
from test_task5_2_acra_adapter import metadata
from test_task5_2_4_filtered_transport import Transport, Response
from verdantrock_leads.b2b_sources.acra.filtered_download import CANDIDATE_COLUMNS
from verdantrock_leads.b2b_sources.acra.filtered_transport import FilteredDownloadClient
from verdantrock_leads.b2b_sources.acra.quality import registry_quality


def test_runner_records_one_run_and_three_attempts_then_permanently_blocks_reexecution(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path('scripts').resolve()))
    spec = importlib.util.spec_from_file_location('trial524', Path('scripts/task5_2_4_filtered_trial.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    engine, config, _ = setup_db(tmp_path)
    main = tmp_path / 'leads.sqlite3'
    # Use the exact URL of the migrated temporary engine.
    app = SimpleNamespace(app=SimpleNamespace(database_url=str(engine.url)))
    monkeypatch.setattr(module, 'context', lambda: (app,config,main,tmp_path/'no_osm.sqlite3'))
    monkeypatch.setattr(module, 'verify', lambda **_: {'old_rows_exactly_preserved':True})
    for attr in ['BASE','GUARD','RESULT','FINAL']:
        monkeypatch.setattr(module, attr, tmp_path/(attr+'.json'))
    module.BASE.write_text(json.dumps({'plan':module.plan(), 'authorization': {
        'authorization_id':'synthetic_' + str(uuid4())}}))
    payload = metadata()
    for key,mapping in payload['data']['columnMetadata']['metaMapping'].items():
        if key in CANDIDATE_COLUMNS.values():
            mapping['name'] = key
    transport = Transport(Response(200,json.dumps(payload).encode()),
        Response(201,b'{"code":0,"data":{"message":"started"}}'),
        Response(400,b'{"code":400,"name":"Validation Error","errorMsg":"Invalid filters"}'))
    monkeypatch.setattr(module, 'FilteredDownloadClient',
        lambda **kwargs: FilteredDownloadClient(**kwargs,session=transport,sleeper=lambda _:None))
    result = module.execute()
    assert result['network_requests'] == 3 and result['status'] == 'failed'
    assert result['diagnostic']['reason'] == 'invalid_filters'
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(ACRARun)) == 1
        assert session.scalar(select(func.count()).select_from(ACRACall)) == 3
    with pytest.raises(ValueError, match='authorization_already_claimed'):
        module.execute()
    assert len(transport.calls) == 3
    engine.dispose()


def test_existing_quality_report_recognizes_filtered_download_receipts_without_changing_history(tmp_path):
    from datetime import datetime, timezone
    engine, config, _ = setup_db(tmp_path)
    with Session(engine) as session, session.begin():
        session.add(ACRARun(id='synthetic_old_failed_run', authorization_id='synthetic_old_failed',
            authorization_json='{}', plan_json='{}', status='failed',
            started_at=datetime.now(timezone.utc).isoformat(), statistics_json=json.dumps({
                'returned_records':None, 'duplicate_candidates':None})))
        session.add(ACRARun(id='synthetic_filtered_run', authorization_id='synthetic_quality',
            authorization_json='{}', plan_json='{}', status='completed',
            started_at=datetime.now(timezone.utc).isoformat(), statistics_json=json.dumps({
                'records_received':6, 'replay_duplicates':2,
                'csv_validation':{'sample_rows':6,'sample_both_filters_validated':True}})))
        session.add(ACRACall(run_id='synthetic_filtered_run',sequence=1,operation='download_file',
            dataset_id='d_c0650f23e94c42e7a20921f4c5b75c24', parameters_json='{}',status='ok',
            http_status=200,started_at=datetime.now(timezone.utc).isoformat()))
    report = registry_quality(Path(engine.url.database), config)
    assert report['business_metrics_available'] is True
    assert report['real_trial_metrics']['returned_records'] == 6
    assert report['real_trial_metrics']['source_duplicates'] == 2
    assert report['precision'] is None and report['recall'] is None
    engine.dispose()
