"""One isolated authority, explicit initialization and process-safe transactions."""
from contextlib import contextmanager
from pathlib import Path
import sqlite3
from uuid import uuid4
from alembic import command
from alembic.config import Config
from ..multi_source.usage import UsageLedger
from .contracts import WorkerError
from ..legacy_archive import D22_WORKER_AUTHORITY_ID, RETIRED, is_d22_database

ROOT=Path(__file__).resolve().parents[3]


def protect(path:Path):
    if is_d22_database(path, 'worker.sqlite3'):
        raise WorkerError(RETIRED)
    for name in ('leads.sqlite3','osm_leads.sqlite3','acra_tasks.sqlite3'):
        formal=ROOT/'data'/name
        if path.resolve()==formal.resolve() or path.exists() and formal.exists() and path.samefile(formal):
            raise WorkerError('protected_database')


class Store:
    @classmethod
    def create(cls,path):
        path=Path(path).resolve();protect(path)
        path.parent.mkdir(parents=True,exist_ok=True)
        if path.exists():raise WorkerError('already_initialized')
        # Exclusive creation prevents two initializers racing an empty authority.
        with path.open('xb'):pass
        config=Config();config.set_main_option('script_location',str(ROOT/'worker_migrations'))
        config.set_main_option('sqlalchemy.url','sqlite:///'+path.as_posix())
        command.upgrade(config,'head')
        UsageLedger(path)  # Reuse the owning ledger's existing schema initializer.
        with sqlite3.connect(path) as con:
            con.executemany('INSERT INTO worker_meta VALUES(?,?)',[
                ('authority_id',str(uuid4())),('authority_path',str(path)),('mode','isolated_only')])
            con.executemany('INSERT INTO worker_sources VALUES(?,?,?)',[
                ('fixture',1,'fixture-v1'),('sg_acra',1,'local-read-v1')])
        return cls(path)

    def __init__(self,path):
        self.path=Path(path).resolve();protect(self.path)
        if not self.path.is_file():raise WorkerError('database_unavailable')
        with self.connect() as con:
            if con.execute('SELECT version_num FROM alembic_version').fetchone()[0] not in {'worker0001','worker0002','worker0003','worker0004','worker0005'}:
                raise WorkerError('schema_version')
            meta=dict(con.execute('SELECT key,value FROM worker_meta'))
        if meta.get('authority_path')!=str(self.path):raise WorkerError('authority_path_mismatch')
        if meta.get('authority_id') == D22_WORKER_AUTHORITY_ID:
            raise WorkerError(RETIRED)
        if meta.get('mode')!='isolated_only':raise WorkerError('real_network_disabled')
        self.authority_id=meta['authority_id']

    def install_usage_governance(self, *, synthetic_company=None):
        """Add the extension on a test copy; activate writers only on a pristine authority."""
        from .usage_governance_schema import INACTIVE, MODE_KEY, SCHEMA, WRITE_GUARDS
        from .usage_policy import identifier

        company = identifier(synthetic_company) if synthetic_company is not None else INACTIVE
        if synthetic_company == INACTIVE:
            raise WorkerError('invalid_input')
        if any((self.path.parent/name).exists() for name in
               ('windows-dev-profile.json','owner-host.json','desktop-connection.json')):
            raise WorkerError('protected_database')
        with self.queue_write('install') as con:
            mode = con.execute('SELECT value FROM worker_meta WHERE key=?',(MODE_KEY,)).fetchone()
            if mode and (company==INACTIVE or mode[0]!=INACTIVE):
                if company!=INACTIVE and mode[0]!=company:
                    raise WorkerError('authority_path_mismatch')
                if mode[0]!=INACTIVE:
                    from .queue_guard import install
                    install(con)
                return
            if con.execute('SELECT version_num FROM alembic_version').fetchone()[0] != 'worker0005':
                raise WorkerError('schema_version')
            # Legacy rows have no reliable company/account scope or send evidence.
            if company!=INACTIVE and con.execute("""SELECT EXISTS(SELECT 1 FROM provider_usage)
                OR EXISTS(SELECT 1 FROM worker_plans) OR EXISTS(SELECT 1 FROM worker_runs)""").fetchone()[0]:
                raise WorkerError('protected_database')
            if mode is None:
                for sql in SCHEMA:
                    con.execute(sql)
            if company!=INACTIVE:
                for sql in WRITE_GUARDS:
                    con.execute(sql)
                from .queue_guard import install
                install(con)
            con.execute("""INSERT INTO worker_meta VALUES(?,?)
                ON CONFLICT(key) DO UPDATE SET value=excluded.value""",(MODE_KEY,company))

    def governed_usage(self, *, clock=None, evidence_verifier=None):
        from .usage_governance import GovernedUsage
        return GovernedUsage(self, clock=clock, evidence_verifier=evidence_verifier)

    @contextmanager
    def queue_write(self,action):
        with self.connect(True) as con:
            if action!='install':
                from .queue_guard import require_installed
                require_installed(con)
            with self.queue_scope(con,action):yield con

    def queue_scope(self,con,action):
        from .queue_guard import scope
        return scope(con,self.path,action)

    @contextmanager
    def connect(self,write=False):
        from .queue_guard import QueueConnection, permission, transaction_authorizer
        con=sqlite3.connect(self.path.as_uri()+'?mode=rw',uri=True,timeout=30,factory=QueueConnection)
        con.queue_owner=str(self.path);con.queue_scopes=[]
        con.queue_authorizer=lambda *args:transaction_authorizer(con,*args)
        con.set_authorizer(con.queue_authorizer)
        con.create_function('d2662_queue_write',2,lambda table,verb:permission(con,table,verb))
        con.row_factory=sqlite3.Row;con.execute('PRAGMA foreign_keys=ON');con.execute('PRAGMA busy_timeout=30000')
        try:
            if write:con.execute('BEGIN IMMEDIATE')
            else:con.execute('PRAGMA query_only=ON')
            yield con
            if write:con.commit()
        except BaseException:
            if write:con.rollback()
            raise
        finally:
            con.queue_scopes.clear()
            con.close()
