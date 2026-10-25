"""Pure authority predicates with fabricated approval dictionaries, not real seals."""
from copy import deepcopy
from datetime import datetime,timedelta,timezone
from types import SimpleNamespace
from uuid import uuid4
import pytest
from test_d12_reception import packet


def approval():
    from verdantrock_leads.lead_collection.acra_reception import CapturePolicy
    _,value=packet();value.update(synthetic=False,protocol_review='current_official_verified',authorization_request_id=uuid4())
    policy=CapturePolicy.model_validate(value);now=datetime.now(timezone.utc)
    row=dict(kind='authorization_request',owner='requester',revision='1',value=dict(status='approved_non_executable',request=dict(
        scope=dict(country_code='SG',providers=['sg_acra'],purposes=['registry_identity'],industries=['ready_mix_concrete_manufacturer']),license_reference=policy.owner_reference,
        source_version='2026-10-14T09:16:54+00:00',maximum_requests=6,maximum_daily_requests=6,maximum_cost_microusd=0,
        valid_from=(now-timedelta(minutes=1)).isoformat(),valid_until=(now+timedelta(minutes=10)).isoformat())))
    return policy,row,now


@pytest.mark.parametrize('limit',[1,5])
def test_six_receipts_need_six_authorized_requests(limit):
    from verdantrock_leads.lead_collection.acra_reception import capture_authority
    policy,row,now=approval();row['value']['request']['maximum_requests']=limit
    with pytest.raises(ValueError):capture_authority(SimpleNamespace(get=lambda _:row),'reviewer',policy,'2026-10-14T09:16:54+00:00',now)


def test_exact_budget_valid_window_and_expired_at_commit():
    from verdantrock_leads.lead_collection.acra_reception import capture_authority
    policy,row,now=approval();store=SimpleNamespace(get=lambda _:row)
    assert capture_authority(store,'reviewer',policy,'2026-10-14T09:16:54+00:00',now)=='1'
    with pytest.raises(ValueError):capture_authority(store,'reviewer',policy,'2026-10-14T09:16:54+00:00',now+timedelta(hours=1))
    row['value']['request']['maximum_daily_requests']=5
    with pytest.raises(ValueError):capture_authority(store,'reviewer',policy,'2026-10-14T09:16:54+00:00',now)


def test_other_industry_approval_cannot_cover_received_concrete_records():
    from verdantrock_leads.lead_collection.acra_reception import capture_authority
    policy,row,now=approval();row['value']['request']['scope']['industries']=['furniture']
    with pytest.raises(ValueError):capture_authority(SimpleNamespace(get=lambda _:row),'reviewer',policy,'2026-10-14T09:16:54+00:00',now)
