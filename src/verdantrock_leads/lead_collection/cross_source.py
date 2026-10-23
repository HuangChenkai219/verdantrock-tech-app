"""Permission-first cross-source advisory, using the existing name matcher.

Only current API+association-permitted place projections enter this calculation.
No source content, relationship, Company or qualification is written here.
"""
from rapidfuzz.fuzz import ratio
from ..b2b_sources.acra.adapter import normalize_entity_name
from .bridges import session_at
from .errors import LeadError


def pair(registry,place):
    permissions=set(place.permitted_destinations)
    if (place.country_code!=registry.country_code or 'map_api:association' not in permissions
        or 'map_api:company_name' not in permissions or not place.fields.get('company_name')):return None
    left=(registry.registration or {}).get('uen')
    right=(place.registration or {}).get('uen') if 'map_api:registration' in permissions else None
    similarity=ratio(normalize_entity_name(registry.fields.get('company_name','')),normalize_entity_name(place.fields['company_name']))
    conflict=bool(left and right and left!=right)
    shared=bool(left and right and left==right)
    if not conflict and not shared and similarity<92:return None
    synthetic=registry.synthetic or place.synthetic
    return dict(place_id=place.id,place_provider=place.provider,source_version=place.source_version,
        synthetic=synthetic,source_origin='synthetic_or_mixed' if synthetic else 'retained_real',real_relationship_eligible=not synthetic,
        status='conflict' if conflict else 'pending_review',identity_confirmed=False,automatic_merge=False,
        reasons=['registration_identifier_conflict'] if conflict else ['shared_registration_identifier_requires_review'] if shared else ['similar_name_requires_identity_review'],
        confidence_kind='identifier_conflict' if conflict else 'identifier_requires_independent_evidence' if shared else 'name_similarity_only',
        independent_evidence_required=True,existing_permission_required=True,persisted=False)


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
        suggestions=[result for place in permitted if (result:=pair(registry,place)) is not None]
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
