"""Stable identity for the two dedicated ACRA C SQLite stores."""
from contextlib import closing
from pathlib import Path
import sqlite3

from ...lead_collection.contracts import fingerprint
from .candidate_schema import REVISION
from .filtered_transport import DATASET_ID
from .isolated_candidates import FILENAME


def schema_hash(con):
    return fingerprint([tuple(row) for row in con.execute(
        'SELECT type,name,tbl_name,sql FROM sqlite_schema ORDER BY type,name')])


def describe(candidate, protocol, authority):
    candidate, protocol = Path(candidate), Path(protocol)
    if (candidate.name!=FILENAME or protocol.name!='acra-c-pilot-protocol.sqlite3'
            or candidate.parent!=protocol.parent or candidate.samefile(protocol)
            or any(path.resolve(strict=True)!=path for path in (candidate,protocol))):
        raise ValueError('acra_review_binding_mismatch')
    with closing(sqlite3.connect(candidate.as_uri()+'?mode=ro',uri=True)) as db:
        info=db.execute('SELECT revision,authority_id FROM acra_c_candidate_schema').fetchall()
        revision=db.execute('SELECT version_num FROM alembic_version').fetchall()
        if info!=[(REVISION,authority)] or revision!=[('0007',)]:
            raise ValueError('acra_review_binding_mismatch')
        candidate_schema=schema_hash(db)
    with closing(sqlite3.connect(protocol.as_uri()+'?mode=ro',uri=True)) as db:
        revision=db.execute('SELECT version_num FROM alembic_version').fetchall()
        catalog=db.execute('SELECT dataset_id,shard,enabled,synthetic,origin,name FROM datasets').fetchall()
        from ...worker.collection_live import standing_datasets

        required=(DATASET_ID,'C',0,0,'official_page',"ACRA Information on Corporate Entities ('C')")
        supported={required,*((d.dataset_id,d.shard,0,0,'official_page',d.name) for d in standing_datasets() if d.shard!='C')}
        if revision!=[('acra_batch0003',)] or required not in catalog or set(catalog)-supported:
            raise ValueError('acra_review_binding_mismatch')
        return dict(candidate_schema=candidate_schema,protocol_schema=schema_hash(db),candidate_authority=authority)


class ObservedStoreSeal:
    def __init__(self, binding, value):
        self.candidate=Path(binding['candidate'])
        self.protocol=Path(binding['protocol'])
        self.value=dict(value)
        self.validate()

    def validate(self):
        if describe(self.candidate,self.protocol,self.value['candidate_authority'])!=self.value:
            raise ValueError('acra_review_binding_mismatch')

    def check_candidate(self, con, path):
        authority=con.execute('SELECT revision,authority_id FROM acra_c_candidate_schema').fetchall()
        if (path!=self.candidate or path.resolve(strict=True)!=path
                or [tuple(row) for row in authority]!=[(REVISION,self.value['candidate_authority'])]
                or schema_hash(con)!=self.value['candidate_schema']):
            raise ValueError('acra_review_binding_mismatch')
