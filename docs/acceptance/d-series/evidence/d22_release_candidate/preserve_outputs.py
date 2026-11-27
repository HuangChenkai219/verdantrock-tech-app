"""Record existing build outputs without executing or writing them."""
from pathlib import Path
from audit import ROOT,OUT,dump,sha
p=ROOT/'desktop/src-tauri/target/debug/verdantrock-desktop.exe'
files=[]
for q in sorted((ROOT/'desktop/dist').rglob('*')):
    if q.is_file():files.append(dict(path=q.relative_to(ROOT).as_posix(),sha256=sha(q),bytes=q.stat().st_size))
dump('original-output-baseline.json',dict(debug_exe=dict(path=p.relative_to(ROOT).as_posix(),sha256=sha(p),bytes=p.stat().st_size),
    frontend_dist_files=files,full_target_tree_content_hash='NOT RUN: build gate stopped before any tool invocation; existing main EXE and dist bytes protected explicitly',
    write_operations_to_original_outputs=0))
print('Existing debug EXE and frontend dist recorded; no build process or output write')
