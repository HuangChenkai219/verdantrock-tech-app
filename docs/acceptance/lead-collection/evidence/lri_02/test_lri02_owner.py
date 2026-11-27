"""Additional Single Owner cardinality check over a temporary synthetic authority."""
import pytest
from test_d22_owner_runtime import env, owner_session
from verdantrock_leads.api.auth import ApiError

def test_lri02_second_owner_enrollment_cannot_create_another_identity(env):
    runtime, service, call, apply, clock=env
    token, original=owner_session(env)
    with pytest.raises(ApiError,match='owner_already_enrolled'):
        apply('enroll',dict(display_name='SYNTHETIC forbidden second Owner'))
    assert len(service.list('owner_identity')['items'])==1
    assert len(service.list('employee')['items'])==1
    assert call('status',bearer=token)['owner']['value']['employee_id']==original['result']['value']['employee_id']
