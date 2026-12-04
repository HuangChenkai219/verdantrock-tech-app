"""Read retained Places through existing storage; never query a remote data source.

Legacy Company is a container used by the old collector, not proof of a legal
entity. Ambiguous multi-source containers cannot provide field-level provenance.
Only reviewed CDLA-only observations are eligible for this minimal map profile.
"""
from datetime import datetime, timezone
import json
import math
import re
from typing import Literal
from urllib.parse import urlencode, urlsplit

from pydantic import Field
from sqlalchemy import select, func

from ..b2b_sources.models import SafeModel, RightsGrant, Right, EnterpriseDTO, FieldFact
from ..b2b_sources.adapter import field_allowed
from ..models import SourceRecord, Company, BusinessLocation
from ..multi_source.overture_controlled.local_locator import AWS_PLACES_HOSTS
from ..multi_source.policy import allowed
from .bridges import READ_CAP
from .contracts import LeadView, stable_id
from .errors import LeadError

LICENSE = 'CDLA-Permissive-2.0'
REGIONAL_PROFILE = 'sg_places_2026_11_cdla'
REGIONAL_RELEASE = '2026-11-18.0'
REGIONAL_CDLA_DATASETS = frozenset({'birdeye','brightquery','dac','krick','microsoft','opentravel',
    'pinmeto','renderseo','uberall','meta','overture'})


class OvertureMapPermission(SafeModel):
    """Server-owned destination supplement to existing RightsGrant, not a call grant.

    No default grant is installed. An HTTP caller cannot submit this object.
    Dataset ID is the exact Places release; revocation/version changes close reuse.
    """
    provider: Literal['overture'] = 'overture'
    source_version: str = Field(min_length=1, max_length=80)
    grant: RightsGrant
    map_api: Right = 'unknown'
    map_display: Right = 'unknown'
    geometry: Right = 'unknown'
    association: Right = 'unknown'
    regional_profile: Literal['sg_places_2026_11_cdla'] | None = None
    synthetic: bool = False

    @property
    def storage_permitted(self):
        if self.regional_profile == REGIONAL_PROFILE:
            return (self.source_version==REGIONAL_RELEASE and self.grant.expires_at is not None
                and self.grant.crm_storage==self.grant.csv_export=='denied')
        return self.grant.crm_storage == 'permitted'


def admitted_places_source(item, permission):
    if not isinstance(item,dict) or item.get('license') != LICENSE:
        return False
    if permission.regional_profile is None:
        return True
    dataset=item.get('dataset')
    return isinstance(dataset,str) and dataset.casefold() in REGIONAL_CDLA_DATASETS


class OvertureMapBridge:
    def __init__(self, policies, permission: OvertureMapPermission | None = None):
        self.policies = policies
        self.permission = permission
        self.permission_source = None

    @property
    def permission(self):
        return self.permission_source() if self.permission_source is not None else self._permission

    @permission.setter
    def permission(self, value):
        self._permission = value

    def records(self, session):
        rows = session.execute(select(SourceRecord, Company, BusinessLocation)
            .join(Company, SourceRecord.company_id == Company.internal_id)
            .join(BusinessLocation, SourceRecord.location_id == BusinessLocation.id)
            .where(SourceRecord.source_provider == 'overture')
            .order_by(SourceRecord.source_record_id).limit(READ_CAP+1)).all()
        return rows[:READ_CAP], len(rows) > READ_CAP

    def _eligible(self, session, source, company, location):
        permission = self.permission
        if permission is None:
            return None
        permission = OvertureMapPermission.model_validate(permission.model_dump())
        grant = permission.grant
        now = datetime.now(timezone.utc)
        if (grant.provider_id != 'overture' or grant.product_id != 'places'
            or grant.dataset_id != source.source_version or permission.source_version != source.source_version
            or company.country_code not in grant.countries or 'place' not in grant.identity_kinds
            or grant.reviewed_at > now or grant.expires_at and grant.expires_at <= now
            or source.source_license != LICENSE
            or grant.license_url != 'https://cdla.dev/permissive-2-0/'
            or grant.restricted_for_marketing or not permission.storage_permitted
            or any(x != 'permitted' for x in (grant.commercial_internal,grant.b2b_prospecting,
                                             grant.retention))):
            return None
        if permission.regional_profile is not None:
            received = source.extracted_at
            if received.tzinfo is None:received=received.replace(tzinfo=timezone.utc)
            if received < grant.reviewed_at or received >= grant.expires_at:
                return None
        try:
            metadata = json.loads(source.source_metadata_json or '[]')
        except (TypeError,ValueError):
            return None
        if (not isinstance(metadata,list) or not metadata
            or not all(admitted_places_source(x,permission) for x in metadata)
            or not any(x.get('property') == '' for x in metadata)):
            return None
        count = (session.scalar(select(func.count()).select_from(SourceRecord)
            .where(SourceRecord.company_id == company.internal_id)) if session is not None else 1)
        if count != 1 or location.company_id != company.internal_id:
            return None
        # Legacy same-source refresh changes version/provenance but does not
        # refresh retained name/address/coordinates. Do not relabel stale fields.
        if company.updated_at > source.extracted_at:
            return None
        return permission, metadata

    def preview(self, source, company, location):
        """Validate an unpersisted single-source record for the isolated ingress."""
        return self.view(None,source,company,location)

    def view(self, session, source, company, location):
        eligible = self._eligible(session,source,company,location)
        values, industries, geometry, destinations, attribution, field_evidence = {}, [], None, [], '', {}
        if eligible:
            permission, metadata = eligible
            url = 'https://docs.overturemaps.org/guides/places/'
            observed = source.extracted_at
            if observed.tzinfo is None:
                observed = observed.replace(tzinfo=timezone.utc)
            facts = {'company_name':FieldFact(value=company.company_name,source_url=url,
                observed_at=observed,evidence_kind='industrial_tag',source_field='names.primary')}
            if location.address:
                facts['address'] = FieldFact(value=location.address,source_url=url,observed_at=observed,
                    evidence_kind='industrial_tag',source_field='addresses.freeform')
            if source.basic_category:
                facts['industry_category'] = FieldFact(value=source.basic_category,source_url=url,
                    observed_at=observed,evidence_kind='industrial_tag',source_field='basic_category')
            dto = EnterpriseDTO(provider_id='overture',product_id='places',dataset_id=source.source_version,
                source_record_id=source.source_record_id,country_code=company.country_code,identity_kind='place',facts=facts)
            for field in facts:
                licensed = (field in permission.grant.fields if permission.regional_profile is not None
                            else field_allowed(dto,permission.grant,field,'crm'))
                if licensed and allowed('overture',field,'central',self.policies):
                    key = 'industry' if field == 'industry_category' else field
                    if field == 'industry_category':
                        industries = [source.basic_category]
                    else:
                        values[field] = facts[field].value
                    destinations.append('map_review:'+key)
                    if permission.map_api == 'permitted':
                        destinations.append('map_api:'+key)
                    if (field_allowed(dto,permission.grant,field,'csv')
                        and allowed('overture',field,'csv',self.policies)):
                        destinations.append('map_review_csv:'+key)
                    field_evidence[key] = dict(source_record_id=source.source_record_id,
                        source_version=source.source_version,source_field=facts[field].source_field,
                        observed_at=observed.isoformat(),license=LICENSE)
            if (permission.geometry == 'permitted'
                and all(allowed('overture',f,'central',self.policies) for f in ('latitude','longitude'))
                and all(isinstance(v,(int,float)) and math.isfinite(v) for v in (location.longitude,location.latitude))
                and -180 <= location.longitude <= 180 and -90 <= location.latitude <= 90):
                geometry = dict(type='Point',coordinates=[location.longitude,location.latitude])
                destinations.append('map_review:geometry')
                if permission.map_api == 'permitted':
                    destinations.append('map_api:geometry')
                field_evidence['geometry'] = dict(source_record_id=source.source_record_id,
                    source_version=source.source_version,source_field='bbox.xmin/bbox.ymin (legacy point adapter)',
                    observed_at=observed.isoformat(),accuracy='unknown',license=LICENSE)
            if permission.map_api == 'permitted':
                destinations.append('map_api:provenance')
                if permission.regional_profile is not None:destinations.append('map_api:region')
            if permission.map_display == 'permitted' and permission.map_api == 'permitted':
                destinations.append('map_display')
            if permission.association == 'permitted' and 'company_name' in values:
                destinations.append('map_association')
                if permission.map_api == 'permitted':
                    destinations.append('map_api:association')
            attribution = 'Overture Maps; CDLA-Permissive-2.0; sources: '+', '.join(
                sorted({str(x.get('dataset') or 'unknown') for x in metadata}))
        receipt={}
        for note in json.loads(source.evidence_json or '[]'):
            if isinstance(note,str):
                try:
                    item=json.loads(note)
                except (ValueError,TypeError):
                    continue
                if isinstance(item,dict) and item.get('provenance')=='operator_declared_asset_not_independently_verified':
                    # Evidence strings from legacy stores are untrusted input too.
                    asset=urlsplit(str(item.get('asset_url','')))
                    if (asset.scheme=='https' and asset.hostname in AWS_PLACES_HOSTS
                        and asset.port in {None,443} and not asset.username and not asset.password
                        and not asset.query and not asset.fragment and '..' not in asset.path and '%' not in asset.path
                        and asset.path.startswith(f'/release/{source.source_version}/theme=places/type=place/')
                        and re.fullmatch('[a-f0-9]{64}',str(item.get('sample_sha256','')))):
                        receipt=item
        for field in field_evidence.values():
            if receipt:
                field.update(sample_sha256=receipt.get('sample_sha256'),asset_url=receipt.get('asset_url'),
                    provenance='operator_declared_asset_not_independently_verified')
                if re.fullmatch('[a-f0-9]{64}',str(receipt.get('regional_artifact_sha256',''))):
                    field['regional_artifact_sha256'] = receipt['regional_artifact_sha256']
                if re.fullmatch('[a-f0-9]{64}',str(receipt.get('regional_ranges_sha256',''))):
                    field['regional_ranges_sha256'] = receipt['regional_ranges_sha256']
        return LeadView(id=stable_id('map_place','overture',source.source_record_id),kind='map_place',
            provider='overture',source_record_id=source.source_record_id,source_version=source.source_version,
            country_code=company.country_code,region=location.region,fields=values,industries=industries,
            geometry=geometry,coordinate_kind='source_observation_accuracy_unknown' if geometry else None,
            review_status='pending',confirmations=dict(industry='unknown',existence='unknown',production='unknown',
                factory='unknown',sales='pending',contact='unknown',purchase_need='unknown'),
            source_url=('https://explore.overturemaps.org/?'+urlencode({'id':source.source_record_id})) if eligible else None,
            source_license=source.source_license,
            attribution=attribution,permitted_destinations=destinations,field_evidence=field_evidence,
            synthetic=bool(receipt.get('synthetic')) or bool(self.permission and self.permission.synthetic))

    def permitted_place(self, session, place_id):
        rows,_ = self.records(session)
        for source,company,location in rows:
            if stable_id('map_place','overture',source.source_record_id) == place_id:
                view = self.view(session,source,company,location)
                if 'map_association' not in view.permitted_destinations:
                    raise LeadError('rights_denied')
                return view
        raise LeadError('not_found')
