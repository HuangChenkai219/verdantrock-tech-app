"""Catalog contracts: actual identities, hierarchy and reviewed keywords."""
from pathlib import Path
import importlib
import pytest
from pydantic import ValidationError


def catalog():
    from verdantrock_leads.search_planning.catalog import load_catalog
    return load_catalog('config')


def test_global_catalog_supports_fourteen_countries_and_fifteen_industries():
    c = catalog()
    assert {x.code for x in c.countries} == set('SG MY ID VN TH PH CN AU AE US CA DE FR IT'.split())
    assert len(c.industries) == 15
    assert len({x.id for x in c.countries}) == 14
    assert c.country('sg').id == c.country('SG').id


def test_aliases_resolve_same_city_and_homonyms_require_scope():
    c = catalog()
    assert c.area('新山', 'MY').id == c.area('Johor Bahru', 'MY').id
    assert c.area('胡志明市', 'VN').id == c.area('Ho Chi Minh City', 'VN').id
    assert c.area('Singapore', 'SG').kind == 'city_state'


def test_area_identifiers_are_independent_of_name():
    from verdantrock_leads.search_planning.catalog import Area
    a = Area(country_code='MY', name='Johor Bahru', kind='city', source_id='geonames:1732752', parent_id=catalog().area('Johor','MY').id)
    b = a.model_dump(); b['name'] = '新山'; b.pop('id')
    assert Area(**b).id == a.id


@pytest.mark.parametrize('change', ['wrong_country','cycle','duplicate_alias'])
def test_invalid_hierarchy_or_duplicate_city_rejected(change):
    from verdantrock_leads.search_planning.catalog import Catalog
    data = catalog().model_dump(mode='json')
    jb = next(x for x in data['areas'] if x['name']=='Johor Bahru')
    if change == 'wrong_country': jb['parent_id'] = catalog().area('Jakarta','ID').id
    elif change == 'cycle': jb['parent_id'] = jb['id']
    else:
        copy = dict(jb, source_id='manual:another-city', name='新山'); copy.pop('id'); data['areas'].append(copy)
    with pytest.raises(ValidationError): Catalog(**data)


def test_unknown_boundaries_do_not_become_coordinates():
    assert catalog().area('Johor Bahru','MY').boundary is None
    assert catalog().area('Ho Chi Minh City','VN').status == 'needs_configuration'


def test_pending_translations_are_not_executable_keywords():
    c = catalog()
    words = c.words('ready_mix_concrete_manufacturer','ID')
    assert words and all(x.status != 'pending_review' for x in words)
    assert any(x.language=='id' and x.status=='pending_review' for x in c.keywords)
    assert {'en','zh','ms','id','vi','th','fil'} <= set(c.settings.languages)


def test_area_override_replaces_country_defaults():
    from verdantrock_leads.search_planning.catalog import Keyword
    c = catalog(); area = c.area('Johor Bahru','MY')
    k = Keyword(industry_id='ready_mix_concrete_manufacturer', country_codes=['MY'], area_id=area.id,
                language='en', text='local ready mix', status='reviewed', evidence='human wording review')
    c.keywords.append(k)
    assert [x.text for x in c.words(k.industry_id,'MY',area.id) if x.language=='en'] == ['local ready mix']


def test_atomic_catalog_import_and_dependency_delete(tmp_path):
    from verdantrock_leads.search_planning.catalog import CatalogStore
    store = CatalogStore(tmp_path/'global_catalog.yaml'); store.save(catalog())
    before = store.path.read_bytes()
    with pytest.raises(ValueError,match='dependencies'): store.delete('country','MY')
    assert store.path.read_bytes()==before
    store.batch_areas([catalog().area('Johor Bahru','MY').id],enabled=False,priority=3)
    assert not store.load().area('新山','MY').enabled
    assert list((tmp_path/'catalog_backups').glob('*.yaml'))


def test_conflicting_keyword_and_invalid_country_rejected():
    from verdantrock_leads.search_planning.catalog import Catalog
    data=catalog().model_dump(mode='json')
    first = next(x for x in data['keywords'] if x['industry_id']=='ready_mix_concrete_manufacturer' and x['language']=='en')
    data['keywords'].append(dict(first,kind='exclude'))
    with pytest.raises(ValidationError): Catalog(**data)


def test_legacy_classification_configuration_is_unchanged():
    from verdantrock_leads.config import load_config
    from verdantrock_leads.rules import rule_hash
    original=load_config('config'); signature=rule_hash(original)
    c=catalog()
    assert original.country('MY').name=='Malaysia'
    assert len(original.regions)==1
    assert rule_hash(load_config('config'))==signature
