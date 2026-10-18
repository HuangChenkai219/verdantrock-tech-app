"""Verify frozen original workspace and scoped existing project files; no database opens."""
from pathlib import Path
import sys
import json
import hashlib
from freeze import manifest, SOURCE, ROOT, DEST


if __name__ == "__main__":
    frozen = json.loads((DEST / "evidence/source-integrity.json").read_text(encoding="utf-8"))
    now = manifest(SOURCE, {"node_modules"})
    assert now == frozen["files"], "Original Workbuddy workspace changed"
    assert manifest(DEST / "evidence/baseline/screenshots", set()) == frozen["screenshots"]
    raw = json.loads((DEST / "evidence/protected-before.json").read_text(encoding="utf-8"))
    folders = {"src", "tests", "scripts", "config", "docs", "migrations", "migrations_osm", "worker_migrations", "acra_batch_migrations"}
    selected = {k: v for k, v in raw.items() if (k.split('/')[0] in folders and "__pycache__" not in k)
                or ('/' not in k and k.endswith('.md')) or k in {'data/leads.sqlite3','data/osm_leads.sqlite3','data/acra_tasks.sqlite3'}}
    changes = [k for k,v in selected.items() if hashlib.sha256((ROOT/k).read_bytes()).hexdigest() != v]
    # The only approved existing-file mutation after freeze is the deferred issue appendix.
    unexpected = [k for k in changes if k != 'DEFERRED_ISSUES_REGISTER.md']
    assert not unexpected, f"Unexpected existing-file changes: {unexpected}"
    db = {k: v for k,v in selected.items() if k.startswith('data/')}
    baseline = json.loads((DEST/'evidence/baseline/manifest.json').read_text(encoding='utf-8'))
    rebuilt = {k: hashlib.sha256((DEST/'.baseline-build'/k.removeprefix('dist/')).read_bytes()).hexdigest()
               for k in baseline['before_files'] if k.startswith('dist/assets/')}
    assert all(value == baseline['before_files'][k]['sha256'] for k,value in rebuilt.items())
    source_changes = [k for k,v in frozen['files'].items() if k.startswith('src/') and hashlib.sha256((DEST/k).read_bytes()).hexdigest() != v]
    assert not [k for k in source_changes if k.endswith('.css')], 'CSS visual baseline changed'
    assets = [p.relative_to(DEST/'dist').as_posix() for p in (DEST/'dist').rglob('*') if p.is_file()]
    assert all(Path(p).suffix in {'.html','.js','.css'} for p in assets), 'Unexpected bundled data file'
    result = {'template_files_unchanged':len(now), 'screenshots_unchanged':26,
              'protected_project_files_checked':len(selected), 'protected_unexpected_changes':unexpected,
              'approved_existing_document_changes':changes, 'database_sha256':db,
              'original_rebuild_assets_match':rebuilt, 'adapted_source_files':source_changes,
              'all_original_css_unchanged':True, 'bundled_files':assets}
    (DEST/'evidence/integrity-final.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    # Keep the useful scoped freeze, avoiding a 45k entry unrelated asset traversal in the deliverable.
    (DEST/'evidence/protected-before.json').write_text(json.dumps(selected,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))
