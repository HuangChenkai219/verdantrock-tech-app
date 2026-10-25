"""Synthetic envelope following the published open field-descriptor object.

Not a reconstruction of D14 or evidence of any current official record value.
"""
from datetime import datetime,timezone
import json
from test_d15_datastore import payload


def test_unspecified_descriptor_metadata_types_do_not_become_business_fields():
    from verdantrock_leads.lead_collection.acra_datastore import validate_response
    value=payload()
    value['result']['fields'][0]['type']={'label':'UNKNOWN PRIVATE DESCRIPTOR'}
    projected,rows,_,_=validate_response(json.dumps(value).encode(),synthetic=True,
        observed_at=datetime.now(timezone.utc),config_dir='config')
    assert len(rows)==1 and rows[0].synthetic
    assert 'UNKNOWN PRIVATE DESCRIPTOR' not in json.dumps(projected)
    assert all(set(d)=={'id'} for d in projected['result']['fields'])
