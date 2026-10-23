"""Material-owned SQLite transaction boundary, snapshots and immutable versioned BLOBs."""
from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3

VERSION='material0001'
SCHEMA='''
CREATE TABLE material_version(version TEXT NOT NULL,bound_path TEXT NOT NULL);
CREATE TABLE material_objects(id TEXT PRIMARY KEY,kind TEXT NOT NULL,revision TEXT NOT NULL,value TEXT NOT NULL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL);
CREATE INDEX material_kind ON material_objects(kind,created_at,id);
CREATE TABLE material_history(id TEXT NOT NULL,revision TEXT NOT NULL,snapshot TEXT NOT NULL,at TEXT NOT NULL,PRIMARY KEY(id,revision));
CREATE TABLE material_receipts(actor TEXT NOT NULL,operation_id TEXT NOT NULL,digest TEXT NOT NULL,result TEXT NOT NULL,at TEXT NOT NULL,PRIMARY KEY(actor,operation_id));
CREATE TABLE material_audit(id INTEGER PRIMARY KEY AUTOINCREMENT,actor TEXT NOT NULL,target TEXT NOT NULL,action TEXT NOT NULL,revision TEXT NOT NULL,at TEXT NOT NULL);
CREATE TABLE material_blobs(file_id TEXT NOT NULL,revision TEXT PRIMARY KEY,content BLOB NOT NULL,sha256 TEXT NOT NULL,size INTEGER NOT NULL);
'''

class MaterialRepository:
    @staticmethod
    def validate(path,root):
        path=Path(path).absolute();root=Path(root).absolute();formal=Path(__file__).resolve().parents[2]/'data'
        if not path.resolve().is_relative_to(root.resolve()) or formal.is_relative_to(root.resolve()) or (root.resolve().is_relative_to(formal) and not root.resolve().is_relative_to(formal/'test_tmp')):
            raise ValueError('isolated_material_required')
        if path!=path.resolve() or root!=root.resolve():raise ValueError('unsafe_material_path')
        for part in [path,*path.parents]:
            if part.is_symlink() or getattr(part,'is_junction',lambda:False)():raise ValueError('unsafe_material_path')
        for candidate in [path,Path(str(path)+'-journal'),Path(str(path)+'-wal'),Path(str(path)+'-shm')]:
            if candidate.is_symlink() or (candidate.exists() and (not candidate.is_file() or candidate.stat().st_nlink!=1)):raise ValueError('unsafe_material_path')
        return path,root

    def __init__(self,path:Path,*,isolated_root:Path):
        self.path,self.isolated_root=self.validate(path,isolated_root)
        if not self.path.is_file():raise ValueError('material_not_initialized')
        stat=self.path.stat();self.file_identity=(stat.st_dev,stat.st_ino)
        try:
            with self.connect() as con:
                row=con.execute('SELECT version,bound_path FROM material_version').fetchone()
                if not row or row['version']!=VERSION or row['bound_path']!=str(self.path):raise ValueError('material_identity_mismatch')
        except sqlite3.DatabaseError as error:raise ValueError('material_identity_mismatch') from error

    @classmethod
    def create(cls,path:Path,*,isolated_root:Path):
        path,root=cls.validate(path,isolated_root)
        path.parent.mkdir(parents=True,exist_ok=True)
        cls.validate(path,root)
        with path.open('xb'):pass
        with sqlite3.connect(path) as con:
            con.executescript(SCHEMA)
            con.execute('INSERT INTO material_version VALUES(?,?)',(VERSION,str(path)))
        return cls(path,isolated_root=root)

    @contextmanager
    def connect(self,write=False):
        self.validate(self.path,self.isolated_root)
        stat=self.path.stat()
        if (stat.st_dev,stat.st_ino)!=self.file_identity:raise ValueError('material_identity_mismatch')
        con=sqlite3.connect(self.path.as_uri()+'?mode=rw',uri=True,isolation_level=None,timeout=10)
        con.row_factory=sqlite3.Row
        try:
            con.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
            if not write:con.execute('PRAGMA query_only=ON')
            yield con
            con.commit()
        except BaseException:
            con.rollback();raise
        finally:con.close()

    @staticmethod
    def decode(row):
        if row is None:return None
        result=dict(row);result['value']=json.loads(result['value']);return result

    def get(self,con,identity):return self.decode(con.execute('SELECT * FROM material_objects WHERE id=?',(str(identity),)).fetchone())
    def rows(self,con,kind):return [self.decode(row) for row in con.execute('SELECT * FROM material_objects WHERE kind=? ORDER BY created_at,id',(kind,))]
    def save(self,con,row):
        con.execute('INSERT INTO material_objects VALUES(?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET revision=excluded.revision,value=excluded.value,updated_at=excluded.updated_at',(row['id'],row['kind'],row['revision'],json.dumps(row['value'],ensure_ascii=False,sort_keys=True),row['created_at'],row['updated_at']))
        con.execute('INSERT INTO material_history VALUES(?,?,?,?)',(row['id'],row['revision'],json.dumps(row,ensure_ascii=False,sort_keys=True),row['updated_at']))
