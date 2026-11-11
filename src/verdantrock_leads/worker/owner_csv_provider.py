"""Closed Owner-reviewed CSV adapter over the existing Worker and ingress."""
from pathlib import Path
from .received_acra_provider import ReceivedAcraProvider
from .contracts import WorkerError
from ..lead_collection.owner_csv import OwnerCsvReception
from ..lead_collection.acra_csv import processing_sha
from ..lead_collection.business_ingress import BusinessIngress
from ..lead_collection.router import CountrySourceRouter
from ..lead_collection.contracts import fingerprint


class OwnerCsvProvider(ReceivedAcraProvider):
    def __init__(self, *, management, database, config_dir, capture_id, runtime):
        self.management = management
        self.database = Path(database).resolve()
        self.source = OwnerCsvReception(management, capture_id, config_dir=config_dir, runtime=runtime)
        self.ingress = BusinessIngress(self.database, self.source)
        self.router = CountrySourceRouter(config_dir, self.database)

    @property
    def permission_version(self):
        return fingerprint(dict(mode='owner_reviewed_csv.v1', seal=self.source.observation_id,
            processing_code=processing_sha(), config=self.source.config.model_dump(mode='json'),
            router=self.router.config.model_dump(mode='json')))


class OwnerCsvRegistry:
    def __init__(self, adapter):
        if type(adapter) is not OwnerCsvProvider: raise WorkerError('real_network_disabled')
        self.adapter = adapter

    def validate(self, spec, worker_path): self.adapter.validate(spec, worker_path)
    def authorize_plan(self, spec, worker_path): self.adapter.validate(spec, worker_path)

    def authorize_run(self, row):
        from ..api.auth import ApiError
        source=self.adapter.source
        matches=[r for r in self.adapter.management.list('owner_worker_binding',limit=100)['items']
                 if r['value']['plan_id']==row['plan_id'] and r['value']['capture_id']==source.capture_id]
        if len(matches)!=1:raise WorkerError('authorization_missing')
        value=matches[0]['value']
        try:
            with self.adapter.management.connect() as con:
                source.runtime.validate_decision(con,value['decision_id'],'worker_execution',value['subject_sha256'])
        except ApiError:raise WorkerError('authorization_revoked') from None
        # Carry the exact run decision into the final management-locked ingress
        # guard. Revocation cannot race between dispatch and target commit.
        source.execution_decision_id=value['decision_id']
