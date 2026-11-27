"""Permission-first cross-source advisory, using the existing name matcher.

Only current API+association-permitted place projections enter this calculation.
No source content, relationship, Company or qualification is written here.
"""
import unicodedata

from rapidfuzz.fuzz import ratio

from ..b2b_sources.acra.adapter import valid_uen
from .bridges import session_at
from .errors import LeadError


_SG_SUFFIXES = (
    ('private limited', 'pte ltd'), ('pte limited', 'pte ltd'), ('pte ltd', 'pte ltd'),
    ('limited liability partnership', 'llp'), ('llp', 'llp'),
    ('limited', 'ltd'), ('ltd', 'ltd'),
)


def _text(value):
    if not isinstance(value, str):
        return ''
    raw = unicodedata.normalize('NFKC', value).casefold()
    return ' '.join(''.join(c if c.isalnum() or unicodedata.category(c).startswith('M') else ' '
                           for c in raw).split())


def _name_parts(value, country):
    name = _text(value)
    if country == 'SG':
        for observed, canonical in _SG_SUFFIXES:
            suffix = ' ' + observed
            if name.endswith(suffix):
                base = name[:-len(suffix)]
                return base + ' ' + canonical, base, canonical
    return name, name, None


def _name_score(left, right, country):
    a, a_base, a_suffix = _name_parts(left, country)
    b, b_base, b_suffix = _name_parts(right, country)
    if not a or not b:
        return None, False
    suffix_conflict = bool(a_suffix and b_suffix and a_suffix != b_suffix)
    score = ratio(a, b)
    if a_base != a or b_base != b:
        score = max(score, ratio(a_base, b_base) * (0.94 if a_suffix != b_suffix else 1))
    return score, suffix_conflict


def _address_score(left, right):
    a, b = _text(left), _text(right)
    if any(len(s.split()) < 3 or not any(c.isdecimal() for c in s) for s in (a, b)):
        return None
    return ratio(a, b)


def _identifier(registration, country):
    fields = registration or {}
    uen = (fields.get('uen') or '').strip().upper()
    if uen:
        return (country, 'singapore_uen', 'uen', uen) if country == 'SG' and valid_uen(uen) else None
    authority, namespace = ((fields.get(key) or '').strip().casefold() for key in ('authority', 'namespace'))
    number = (fields.get('registration_number') or '').strip()
    return (country, authority, namespace, number) if authority and namespace and number else None


def _compare_identifiers(left, right):
    if not left or not right:
        return 'unavailable'
    if left[:-1] != right[:-1]:
        return 'incomparable_scope'
    return 'same_scoped_identifier' if left[-1] == right[-1] else 'conflicting_scoped_identifier'


def _source_ref(record):
    return dict(id=record.id, provider=record.provider, source_version=record.source_version)


def pair(registry, place):
    permissions = set(place.permitted_destinations)
    country = registry.country_code
    if (not country or country != place.country_code or 'map_api:association' not in permissions
            or 'map_api:company_name' not in permissions):
        return None
    permitted = {key: place.fields[key] for key in ('company_name', 'alternate_name', 'address')
                 if 'map_api:' + key in permissions and key in place.fields}
    source = {key: registry.fields[key] for key in ('company_name', 'alternate_name', 'address')
              if key in registry.fields}
    identifier = _compare_identifiers(_identifier(registry.registration, country),
        _identifier(place.registration, country) if 'map_api:registration' in permissions else None)
    shared = identifier == 'same_scoped_identifier'
    conflict = identifier == 'conflicting_scoped_identifier'
    name, suffix_conflict = _name_score(source.get('company_name'), permitted.get('company_name'), country)
    alias = False
    for left_key, right_key in (('company_name', 'alternate_name'), ('alternate_name', 'company_name'),
                                ('alternate_name', 'alternate_name')):
        score, _ = _name_score(source.get(left_key), permitted.get(right_key), country)
        if score is not None and (name is None or score > name):
            name, alias = score, True
    address = _address_score(source.get('address'), permitted.get('address'))
    left_region = _text(registry.region)
    right_region = _text(place.region) if 'map_api:region' in permissions else ''
    region = 100 if left_region == right_region else 0
    if not left_region or not right_region:
        region = None
    if not shared and (name is None or (name < 88 and not (name >= 75 and (address or 0) >= 90))):
        return None
    weights = [(name, 0.75), (address, 0.23), (region, 0.02)]
    measured = [(score, weight) for score, weight in weights if score is not None]
    combined = 100 if shared else sum(score * weight for score, weight in measured) / sum(weight for _, weight in measured)
    match_fields = [key for key, score in [('name', name), ('address', address), ('region', region)]
                    if score is not None and score >= 88]
    if shared:
        match_fields.append('registration_identifier')
    if alias:
        match_fields.append('authorized_alternate_name')
    conflict_fields = (['registration_identifier'] if conflict else []) + (['legal_suffix'] if suffix_conflict else [])
    evidence = {'registry': _source_ref(registry), 'candidate': _source_ref(place)}
    synthetic=registry.synthetic or place.synthetic
    return dict(place_id=place.id,place_provider=place.provider,source_version=place.source_version,
        synthetic=synthetic,source_origin='synthetic_or_mixed' if synthetic else 'retained_real',real_relationship_eligible=not synthetic,
        status='conflict' if conflict else 'pending_review',identity_confirmed=False,automatic_merge=False,
        reasons=['registration_identifier_conflict'] if conflict else ['shared_registration_identifier_requires_review'] if shared else ['similar_name_requires_identity_review'],
        confidence_kind='identifier_conflict' if conflict else 'identifier_requires_independent_evidence' if shared else 'name_similarity_only',
        independent_evidence_required=True,existing_permission_required=True,persisted=False,
        registration_comparison=identifier, ruleset='cross_source_advisory.v2',
        scores={key: round(value, 2) if value is not None else None for key, value in
                [('name', name), ('address', address), ('country', 100), ('region', region), ('candidate', combined)]},
        score_kind='ranking_not_probability', match_fields=match_fields, conflict_fields=conflict_fields,
        evidence=evidence, registry_record=dict(id=registry.id, kind=registry.kind, fields=source),
        candidate_record=dict(id=place.id, kind=place.kind, fields=permitted),
        review_recommendation='resolve_identity_conflict' if conflict else 'review_place_relationship')


def assess(app,candidate_id):
    with session_at(app.database) as session:
        row,record,rights=app.registry.read(session,candidate_id)
        if not app.registry.permits(record,rights,'crm'):raise LeadError('rights_denied')
        registry=app.registry.view(row,session)
        raw,partial=app.overture.records(session)
        permitted=[]
        for source,company,location in raw:
            if company.country_code!=record.country_code:continue
            place=app.overture.view(session,source,company,location)
            if 'map_api:association' in place.permitted_destinations and 'map_api:company_name' in place.permitted_destinations:permitted.append(place)
        overture_available=bool(permitted);osm_available=False
        raw_osm,osm_partial=app.maps.records();partial=partial or osm_partial
        for source,industry,exists,assessment in raw_osm:
            if source.country_code!=record.country_code:continue
            place=app.maps.view(source,industry,exists,assessment)
            if 'map_api:association' in place.permitted_destinations and 'map_api:company_name' in place.permitted_destinations:
                permitted.append(place);osm_available=True
        suggestions=sorted((result for place in permitted if (result:=pair(registry,place)) is not None),
            key=lambda item: (item['status']=='conflict', item['registration_comparison']!='same_scoped_identifier',
                              -item['scores']['candidate'], item['place_provider'], item['place_id']))
        # OSM hard ceiling remains odbl: don't inspect names/tags or derive a
        # hidden match/count in the general employee HTTP projection.
        providers=dict(osm=dict(status='available' if osm_available else 'blocked',reason=None if osm_available else 'odbl_http_association_not_authorized'),
            overture=dict(status='available' if overture_available else 'blocked',reason=None if overture_available else 'no_current_country_and_field_authorized_place'))
    places={r.id:r for r in permitted};persisted=[];withdrawn_support=False
    from .relationships import RelationshipService
    from .contracts import RelationshipPermission
    for r in app.relationships():
        if r['candidate_id']!=candidate_id:continue
        if r['place_id'] not in places:
            # Keep withdrawn source identifiers/fields hidden, but do not erase
            # the fact that this candidate's prior confirmation needs recheck.
            withdrawn_support=withdrawn_support or r['status']=='confirmed'
            continue
        place=places[r['place_id']];current=True
        try:RelationshipService._permission(RelationshipPermission.model_validate(r['permission']))
        except (ValueError,LeadError):current=False
        current=current and r['source_versions']==[registry.source_version,place.source_version]
        item={k:r[k] for k in ('relationship_id','candidate_id','place_id','revision')}
        item.update(recorded_status=r['status'],status=r['status'] if current else 'requires_recheck',
            synthetic=registry.synthetic or place.synthetic,source_support_current=current)
        persisted.append(item)
    confirmed=[r for r in persisted if r['status']=='confirmed']
    real_confirmed=any(not r['synthetic'] for r in confirmed)
    status='requires_recheck' if withdrawn_support or any(r['status']=='requires_recheck' for r in persisted) else 'reviewed_relationships_present' if real_confirmed else 'isolated_reviewed_relationships_present' if confirmed else 'not_confirmed'
    return dict(candidate_id=candidate_id,country_code=record.country_code,status=status,real_relationships_confirmed=real_confirmed,
        suggestions=suggestions,persisted_relationships=persisted,providers=providers,partial=partial,
        assessed_scope='bounded_current_permitted_place_projections',automatic_merge=False,
        factory_confirmation='unknown',sales_approval=registry.confirmations.get('sales','pending'),
        network_requests=0,limitation='No suggestion is an independently confirmed legal/factory/customer relationship; review through existing permission/evidence journal only.')
