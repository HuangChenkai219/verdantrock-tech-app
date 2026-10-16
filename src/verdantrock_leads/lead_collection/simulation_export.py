"""Explicitly labelled Review output for an inert protocol rehearsal only.

No source flags change. Normal M1 exports and every Sales export keep the old
synthetic-record rejection. A client cannot submit this server composition object.
"""
from pathlib import Path
from ..worker.acra_provider import AcraProvider,OfflineAcraTransport,ProviderRegistry
from ..worker.store import protect
from .errors import LeadError


class SimulationReviewPermit:
    def __init__(self,worker,*,isolated_root):
        if type(worker.provider_registry) is not ProviderRegistry: raise LeadError('export_denied')
        adapter=worker.provider_registry.adapter
        if type(adapter) is not AcraProvider or type(adapter.transport) is not OfflineAcraTransport:
            raise LeadError('export_denied')
        root=Path(isolated_root).resolve()
        for path in (worker.path,adapter.database,adapter.store.path):
            protect(path)
            if not path.resolve().is_relative_to(root): raise LeadError('protected_database')
        self.database=adapter.database;self.worker=worker

    def allows(self,database):
        return (Path(database).resolve()==self.database and
            type(self.worker.provider_registry.adapter.transport) is OfflineAcraTransport)
