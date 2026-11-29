"""Explicit identity query scope and validated registry projection for Datastore."""
from datetime import datetime
from hashlib import sha256

from pydantic import Field, model_validator

from ..models import SafeModel
from ...lead_collection.contracts import fingerprint
from .adapter import ACRAAdapter, ACRAError, missing_registry_text, valid_uen
from .collection_plan import DatasetProfile, IndustryQuery
from .config import ACRAConfig, Dataset
from .content_screening import require_screened_rows, screen_value
from .filtered_download import CANDIDATE_COLUMNS
from .filtered_transport import _strict_json
from .models import DatasetSchema
from .observed_binding import observe
from .pinned_csv import COLUMNS, validate_registry_projection
from .rights_revisions import RightsError


DATASTORE = 'https://data.gov.sg/api/action/datastore_search'
MAX_RESPONSE_BYTES = 256 * 1024


class IdentityScope(SafeModel):
    dataset: DatasetProfile
    industry: IndustryQuery
    uen: str | None = Field(default=None, repr=False)
    legal_name: str | None = Field(default=None, min_length=1, max_length=500, repr=False)

    @model_validator(mode='after')
    def exact_identity(self):
        if (self.uen is None) == (self.legal_name is None):
            raise ValueError('identity_selector_required')
        if self.uen is not None and not valid_uen(self.uen):
            raise ValueError('invalid_uen')
        if self.legal_name is not None and (self.legal_name != self.legal_name.strip()
                or not self.legal_name.isprintable() or missing_registry_text(self.legal_name)
                or screen_value('entity_name', self.legal_name, fixed_values={})[0] != 'pass'):
            raise ValueError('invalid_legal_name')
        return self

    def require_data_rights(self, registry):
        revision = registry.for_dataset(self.dataset).require()
        if not revision.permits(self.industry):
            raise RightsError('source_rights')
        return revision


class DatastoreIdentityQuery:
    def __init__(self, scope, config, raw_metadata, *, synthetic=False):
        scope = IdentityScope.model_validate(scope.model_dump())
        registered = [item for item in config.datasets if item.shard == scope.dataset.shard
                      or item.dataset_id == scope.dataset.dataset_id]
        if registered and [(item.shard, item.dataset_id) for item in registered] != [
                (scope.dataset.shard, scope.dataset.dataset_id)]:
            raise ACRAError('dataset_scope')
        proof = observe(raw_metadata, dataset=scope.dataset)
        if not registered:
            dataset = Dataset(shard=scope.dataset.shard, dataset_id=scope.dataset.dataset_id,
                              page_url=f'https://data.gov.sg/datasets/{scope.dataset.dataset_id}/view')
            config = ACRAConfig.model_validate({**config.model_dump(), 'datasets': [*config.datasets, dataset]})
        # The names published in the column legend are the transport columns.
        # Metadata's internal identifiers are checked by observe(), not sent in filters.
        self.schema = DatasetSchema(dataset_id=proof['dataset_id'], name=proof['dataset_name'],
            release_at=datetime.fromisoformat(proof['last_updated_utc']), columns=CANDIDATE_COLUMNS)
        self.scope = scope
        self.adapter = ACRAAdapter(config, synthetic=synthetic)
        self._proof = proof

    def parameters(self):
        return self.adapter.identity_parameters(self.schema, uen=self.scope.uen,
            legal_name=self.scope.legal_name, industry=self.scope.industry)

    def request_digest(self):
        return fingerprint(dict(endpoint=DATASTORE, parameters=self.parameters(),
                                projection=self._proof['projected_schema_sha256']))

    def validate_projection(self, raw, *, observed_at):
        if not isinstance(raw, bytes) or not raw or len(raw) > MAX_RESPONSE_BYTES:
            raise ACRAError('response_limit')
        payload = _strict_json(raw)
        records, stats = self.adapter.parse_identity_page(payload, self.schema, observed_at=observed_at,
            uen=self.scope.uen, legal_name=self.scope.legal_name, industry=self.scope.industry)
        wire_filters = self._wire_filters()
        filters = {COLUMNS.index(field): value for field, value in wire_filters.items()}
        projection = []
        for line, cells in enumerate(payload['result']['records'], start=1):
            projected = {column: '' if cells[column] is None else cells[column]
                         for column in self.schema.columns.values()}
            projected = validate_registry_projection(projected, line=line, filters=filters)
            require_screened_rows([projected], fixed_values=wire_filters, line_numbers=[line],
                                  ssic_rules=self.adapter.config.ssic.versions[self.adapter.config.ssic_version])
            projection.append(projected)
        evidence = dict(kind='acra_datastore_exact_identity_v1', dataset_id=self.schema.dataset_id,
            response_sha256=sha256(raw).hexdigest(), response_bytes=len(raw), row_count=len(projection),
            request_sha256=self.request_digest(), metadata_sha256=self._proof['raw_metadata_sha256'],
            projection_sha256=self._proof['projected_schema_sha256'], scoped_total=stats['server_total'])
        return records, projection, evidence

    def _wire_filters(self):
        identity = {'uen': self.scope.uen} if self.scope.uen else {'entity_name': self.scope.legal_name}
        return {**identity, 'entity_type_description': 'Local Company', 'entity_status_description': 'Live Company',
                f'{self.scope.industry.side}_ssic_code': self.scope.industry.code}
