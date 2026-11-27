"""Synthetic DEV_LOCAL matching and disclosure cases."""
import pytest

from verdantrock_leads.lead_collection.cross_source import pair
from verdantrock_leads.lead_collection.contracts import LeadView
from test_m1_application import stores
from test_m1_3_overture import seed, service


def views(*, name='Northstar Materials Pte Ltd', other='Northstar Materials Private Limited',
          left=None, right=None, country='SG', place_fields=None, extra=(), region=None):
    common = dict(review_status='pending', confirmations={}, attribution='synthetic',
                  source_version='1', synthetic=True)
    registry = LeadView(**common, id='registry', provider='sg_acra', source_record_id='a',
                        kind='registry_candidate', country_code='SG', region=region,
                        permitted_destinations=[], registration=left,
                        fields={'company_name': name, 'address': '18 River Road Singapore 123456'})
    place = LeadView(**common, id='place', provider='overture', source_record_id='x',
                      kind='map_place', country_code=country, region=region,
                      registration=right, fields={'company_name': other, **(place_fields or {})},
                      permitted_destinations=['map_api:company_name', 'map_api:association', *extra])
    return registry, place


@pytest.mark.parametrize(('left','right','expected'), [
    ({'uen':'202612345A'}, {'uen':'202612345A'}, 'same_scoped_identifier'),
    ({'uen':'202612345A'}, {'uen':'202612346B'}, 'conflicting_scoped_identifier'),
    ({'authority':'A','namespace':'local','registration_number':'001'},
     {'authority':'B','namespace':'local','registration_number':'001'}, 'incomparable_scope'),
    ({'authority':'A','namespace':'local','registration_number':'001'},
     {'authority':'A','namespace':'local','registration_number':'001'}, 'same_scoped_identifier'),
    ({'registration_number':'001'}, {'registration_number':'001'}, 'unavailable'),
])
def test_scoped_identifiers(left, right, expected):
    x = pair(*views(left=left, right=right, extra=['map_api:registration']))
    assert x['registration_comparison'] == expected
    assert not x['identity_confirmed'] and not x['automatic_merge']
    assert pair(*views(left=left, right=right, country='MY', extra=['map_api:registration'])) is None


def test_explanations_and_address_permission():
    kwargs = dict(other='Northstar Materails Pte Ltd', place_fields={'address':'18 River Rd Singapore 123456'}, region='SG-C')
    allowed = pair(*views(**kwargs, extra=['map_api:address', 'map_api:region']))
    denied = pair(*views(**kwargs))
    assert allowed['scores']['address'] > 90 and allowed['scores']['region'] == 100
    assert denied['scores']['address'] is None and denied['scores']['region'] is None
    assert 'River' not in str(denied['candidate_record'])
    assert allowed['evidence']['candidate']['provider'] == 'overture'
    assert allowed['review_recommendation'] == 'review_place_relationship'
    missing = pair(*views(other='Northstar Materials', place_fields={'address':'Singapore'}, extra=['map_api:address']))
    assert missing['scores']['address'] is None


def test_multilingual_alias_must_be_supplied_and_permitted():
    args = dict(other='北星建材', place_fields={'alternate_name':'Northstar Materials Pte Ltd'})
    assert pair(*views(**args)) is None
    result = pair(*views(**args, extra=['map_api:alternate_name']))
    assert result['scores']['name'] == 100 and 'authorized_alternate_name' in result['match_fields']


def test_subsidiary_or_place_is_never_promoted():
    x = pair(*views(other='Northstar Materials Pte Ltd', left={'uen':'202612345A'},
                    right={'uen':'202612346B'}, extra=['map_api:registration']))
    assert x['status'] == 'conflict' and x['conflict_fields'] == ['registration_identifier']
    assert x['candidate_record']['kind'] == 'map_place'
    assert x['registry_record']['kind'] == 'registry_candidate'
    assert not x['persisted'] and not x['identity_confirmed']


def test_empty_names_are_unknown_not_a_perfect_match():
    left, right = views(name='', other='')
    assert pair(left, right) is None


def test_multiple_candidates_use_existing_review_read_and_rank_best_first(stores):
    from sqlalchemy.orm import Session
    from verdantrock_leads.lead_collection.cross_source import assess
    from verdantrock_leads.models import MatchResult
    from verdantrock_leads.storage import persist

    first = seed(stores)
    lower = first.model_copy(update={'source_record_id': 'low-ranked',
                                     'company_name': 'SINTHETIC CONCRET PTE LTD'})
    with Session(stores['engine']) as db, db.begin():
        persist(db, lower, MatchResult(match_score=42, status='review'))
    app = service(stores)
    items = assess(app, stores['candidate_id'])['suggestions']
    assert len(items) == 2
    assert items[0]['scores']['candidate'] > items[1]['scores']['candidate']
    assert items[0]['registry_record']['kind'] == 'registry_candidate'
    assert all(not item['automatic_merge'] for item in items)
    assert app.relationships() == []
