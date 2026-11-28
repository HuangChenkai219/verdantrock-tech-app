"""C-pilot observation privileges, separate from enterprise fact permissions."""
from datetime import datetime, timezone
from typing import Literal

from pydantic import ValidationInfo, model_validator

from ..models import RightsGrant, SafeModel
from .filtered_download import DATASET_ID, CANDIDATE_COLUMNS


class CandidateObservationRights(SafeModel):
    grant: RightsGrant
    source_fields: list[str]
    purposes: list[str]
    third_party_distribution: Literal[False] = False

    @model_validator(mode='after')
    def exact_scope(self, info: ValidationInfo):
        g = self.grant
        context = info.context or {}
        expected_dataset = context.get('expected_dataset',context.get('fixture_dataset',DATASET_ID))
        if (g.provider_id, g.product_id, g.dataset_id, g.countries, g.identity_kinds, g.fields) != (
                'sg_acra', 'corporate_entities', expected_dataset, ['SG'], ['legal_entity'], ['company_name']):
            raise ValueError('acra_candidate_scope')
        if (self.source_fields != list(CANDIDATE_COLUMNS.values())
                or self.purposes != ['internal_research','lead_discovery','human_review']
                or g.license_url != 'https://data.gov.sg/open-data-licence'
                or (g.commercial_internal, g.b2b_prospecting, g.retention) != ('permitted',)*3
                or (g.crm_storage, g.csv_export) != ('denied','denied')
                or g.expires_at is None or g.expires_at <= g.reviewed_at or g.restricted_for_marketing):
            raise ValueError('acra_candidate_rights')
        return self

    def require_current(self, now=None):
        now = now or datetime.now(timezone.utc)
        if not self.grant.reviewed_at <= now < self.grant.expires_at:
            raise ValueError('acra_candidate_rights_expired')
