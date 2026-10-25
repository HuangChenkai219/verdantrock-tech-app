"""Closed reviewed CSV adapter; inherits existing Worker/ingress semantics."""
from pathlib import Path
from .received_acra_provider import ReceivedAcraProvider
from .contracts import WorkerError
from ..lead_collection.acra_csv import CsvReception,processing_sha
from ..lead_collection.business_ingress import BusinessIngress
from ..lead_collection.router import CountrySourceRouter
from ..lead_collection.contracts import fingerprint


class CsvAcraProvider(ReceivedAcraProvider):
    def __init__(self,*,management,database,config_dir,capture_id):
        self.management=management;self.database=Path(database).resolve()
        self.source=CsvReception(management,capture_id,config_dir=config_dir)
        self.ingress=BusinessIngress(self.database,self.source);self.router=CountrySourceRouter(config_dir,self.database)

    @property
    def permission_version(self):
        return fingerprint(dict(mode='reviewed_official_csv',seal=self.source.observation_id,processing_code=processing_sha(),
            config=self.source.config.model_dump(mode='json'),router=self.router.config.model_dump(mode='json')))


class CsvAcraRegistry:
    def __init__(self,adapter):
        if type(adapter) is not CsvAcraProvider:raise WorkerError('real_network_disabled')
        self.adapter=adapter
    def validate(self,spec,worker_path):self.adapter.validate(spec,worker_path)
    def authorize_plan(self,spec,worker_path):self.adapter.validate(spec,worker_path)
