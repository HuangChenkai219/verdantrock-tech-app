"""Source-owned projection cannot turn Review access into CRM/Sales permission."""
from test_m3_api import api
from test_m1_application import stores


def test_historical_review_access_does_not_grant_crm(api):
    from verdantrock_leads.lead_collection.contracts import LeadQuery
    service=api['lead']
    row=service.query(LeadQuery(provider='sg_acra')).items[0]
    projected=service.crm_projection(row.id)
    assert projected['eligible'] is False
    assert projected['prefills']=={}
    assert projected['blocked_reason'] in {'sales_not_eligible','rights_denied'}
