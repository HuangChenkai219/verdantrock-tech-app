"""CRM-owned SQLite repository and atomic unit of work; no foreign module SQL."""
from contextlib import contextmanager
from pathlib import Path
import json
import sqlite3

VERSION='crm0001'
SCHEMA='''
CREATE TABLE crm_version(version TEXT NOT NULL, bound_path TEXT NOT NULL);
CREATE TABLE crm_objects(id TEXT PRIMARY KEY,kind TEXT NOT NULL,revision TEXT NOT NULL,value TEXT NOT NULL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL);
CREATE INDEX crm_kind ON crm_objects(kind,created_at,id);
CREATE TABLE crm_receipts(actor TEXT NOT NULL,operation_id TEXT NOT NULL,digest TEXT NOT NULL,result TEXT NOT NULL,at TEXT NOT NULL,PRIMARY KEY(actor,operation_id));
CREATE TABLE crm_audit(id INTEGER PRIMARY KEY AUTOINCREMENT,actor TEXT NOT NULL,target TEXT NOT NULL,action TEXT NOT NULL,revision TEXT NOT NULL,at TEXT NOT NULL);
CREATE TABLE crm_active_links(lead_id TEXT PRIMARY KEY,link_id TEXT NOT NULL UNIQUE,customer_id TEXT NOT NULL);
'''

class CrmRepository:
    @staticmethod
    def validate(path,root):
        path=Path(path).absolute();root=Path(root).absolute();project=Path(__file__).resolve().parents[2];formal=project/'data'
        if not path.resolve().is_relative_to(root.resolve()) or formal.is_relative_to(root.resolve()) or (root.resolve().is_relative_to(formal) and not root.resolve().is_relative_to(formal/'test_tmp')):
            raise ValueError('isolated_crm_required')
        if path!=path.resolve() or root!=root.resolve():raise ValueError('unsafe_crm_path')
        for part in [path,*path.parents]:
            if part.is_symlink() or getattr(part,'is_junction',lambda:False)():raise ValueError('unsafe_crm_path')
        if path.exists() and path.stat().st_nlink!=1:raise ValueError('unsafe_crm_path')
        return path,root

    def __init__(self,path:Path,*,isolated_root:Path):
        self.path,self.isolated_root=self.validate(path,isolated_root)
        if not self.path.is_file(): raise ValueError('crm_not_initialized')
        stat=self.path.stat();self.file_identity=(stat.st_dev,stat.st_ino)
        with self.connect() as con:
            row=con.execute('SELECT version,bound_path FROM crm_version').fetchone()
            if not row or row['version']!=VERSION or row['bound_path']!=str(self.path):
                raise ValueError('crm_identity_mismatch')

    @classmethod
    def create(cls,path:Path,*,isolated_root:Path):
        path,root=cls.validate(path,isolated_root)
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('xb'): pass
        with sqlite3.connect(path) as con:
            con.executescript(SCHEMA)
            con.execute('INSERT INTO crm_version VALUES(?,?)',(VERSION,str(path)))
        return cls(path,isolated_root=root)

    @contextmanager
    def connect(self,write=False):
        self.validate(self.path,self.isolated_root)
        stat=self.path.stat()
        if (stat.st_dev,stat.st_ino)!=self.file_identity:raise ValueError('crm_identity_mismatch')
        con=sqlite3.connect(self.path.as_uri()+'?mode=rw',uri=True,isolation_level=None,timeout=10)
        con.row_factory=sqlite3.Row
        try:
            con.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
            if not write: con.execute('PRAGMA query_only=ON')
            yield con
            con.commit()
        except BaseException:
            con.rollback();raise
        finally: con.close()

    @staticmethod
    def decode(row):
        if row is None:return None
        result=dict(row);result['value']=json.loads(result['value']);return result

    def get(self,con,identity):
        return self.decode(con.execute('SELECT * FROM crm_objects WHERE id=?',(str(identity),)).fetchone())

    def rows(self,con,kind):
        return [self.decode(row) for row in con.execute('SELECT * FROM crm_objects WHERE kind=? ORDER BY created_at,id',(kind,))]

    def save(self,con,row):
        con.execute('INSERT INTO crm_objects VALUES(?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET revision=excluded.revision,value=excluded.value,updated_at=excluded.updated_at',
            (row['id'],row['kind'],row['revision'],json.dumps(row['value'],ensure_ascii=False,sort_keys=True),row['created_at'],row['updated_at']))
