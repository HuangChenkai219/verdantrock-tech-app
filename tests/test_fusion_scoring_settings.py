import sqlite3
from uuid import uuid4

import pytest

from verdantrock_leads.api.auth import ApiError, Principal
from verdantrock_leads.lead_collection.fusion_scoring import ScoringRules
from verdantrock_leads.lead_collection.scoring_settings import KIND, ScoringSettings
from verdantrock_leads.management.contracts import EmployeeWrite
from verdantrock_leads.management.service import ManagementService


def test_owner_score_revision_is_immutable_and_replayable(tmp_path):
    path = tmp_path / 'management.sqlite3'
    management = ManagementService.create(path, isolated_root=tmp_path)
    owner = management.bootstrap_employee(EmployeeWrite(
        issuer='https://scoring.fixture.invalid', subject='test-owner',
        display_name='Isolated owner', role='admin', countries=['SG']))
    principal = Principal(employee_id=owner['id'], role='admin', countries=['SG'])
    verified = [owner]
    settings = ScoringSettings(management, ScoringRules, lambda _: verified[0])
    first = settings.read(principal, writable=True)['current']['revision']
    replacement = ScoringRules(version='sg-lead-score.v2', review_threshold=78)
    operation = str(uuid4())

    saved = settings.save(principal, operation, first, replacement)
    assert settings.save(principal, operation, first, replacement) == saved
    assert settings.current_rules().review_threshold == 78
    with pytest.raises(ApiError, match='revision_conflict'):
        settings.save(principal, str(uuid4()), first, replacement)
    with pytest.raises(sqlite3.IntegrityError, match='immutable'):
        with management.connect(True) as con:
            con.execute('DELETE FROM objects WHERE kind=?', (KIND,))

    reopened = ScoringSettings(ManagementService(path, isolated_root=tmp_path), ScoringRules, lambda _: verified[0])
    assert reopened.read(principal, writable=False)['history'][0]['revision'] == replacement.revision
    assert reopened.operation(principal, operation) == saved
    verified[0] = None
    with pytest.raises(ApiError, match='owner_session_required'):
        reopened.save(principal, operation, first, replacement)
