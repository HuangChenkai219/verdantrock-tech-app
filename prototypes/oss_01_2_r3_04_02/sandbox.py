"""Process-local isolation for trusted offline fixtures; not an OS security box.

Audit hooks reject Python network/SQLite/process calls and writes outside this
task's scratch/evidence directories. Readers additionally admit exact local
paths and use only local Arrow filesystems. No native remote reader is used.
"""
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
SCRATCH=ROOT/'.pytest-tmp/oss-01-2-r3-04-02'
OUT=ROOT/'docs/oss/evidence/oss_01_2_r3/r3_04_02'
EVENTS=[]
INSTALLED=False

def install():
    global INSTALLED
    if INSTALLED:return
    # SQLAlchemy's import calls platform.machine(), which on Windows lazily
    # calls gethostname as part of uname. Cache this real, local OS inventory
    # before the guard; it performs no DNS lookup or connection. Do not permit
    # any socket event once reader execution starts, and do not fake an Owner.
    import platform
    platform.uname()
    def deny(event,args):
        forbidden=(event.startswith('socket.') and event!='socket.__new__') or event in {'sqlite3.connect','subprocess.Popen','os.system'}
        if event=='open' and isinstance(args[0],(str,bytes)):
            flags=args[2]
            # os flags O_WRONLY/O_RDWR/O_CREAT/O_TRUNC/O_APPEND; Python passes
            # them for normal open too. No reading of credentials is needed.
            if flags & (1|2|64|512|1024):
                p=Path(args[0]).resolve()
                forbidden=not (p.is_relative_to(SCRATCH) or p.is_relative_to(OUT))
        if forbidden:
            EVENTS.append(dict(event=event,target=str(args[0])[:160] if args else None))
            raise RuntimeError('offline_guard:'+event)
    sys.addaudithook(deny);INSTALLED=True

def local(path):
    text=str(path)
    if '://' in text or text.startswith(('\\','//')) or '..' in Path(text).parts:
        raise ValueError('local_path_only')
    p=Path(path).resolve()
    allowed=[ROOT/'.pytest-tmp/oss-01-2-r2',SCRATCH,
             ROOT/'src/verdantrock_leads/lead_collection/offline_fixtures']
    if p.is_symlink() or p.suffix!='.parquet' or not any(p.is_relative_to(x) for x in allowed):
        raise ValueError('input_scope')
    if not p.is_file() or p.stat().st_size>32*1024*1024:raise ValueError('input_byte_limit')
    return p
