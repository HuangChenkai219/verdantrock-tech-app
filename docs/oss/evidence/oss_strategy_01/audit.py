"""Read-only integrity checks for the OSS strategy documentation change.

Only writes documentary evidence below this directory. Does not import project
services, candidate libraries, or open databases. Run with project Python -B.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[4]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'tools/doc_archive'))
import relocate
import archive

SHARED = [
    'AGENTS.md', 'docs/acceptance/INDEX.md', 'docs/acceptance/catalog.json',
    'docs/acceptance/platform/generated/REQUIREMENTS_INDEX.md',
    'docs/coverage/SOURCE_MAP.json', 'docs/coverage/check-result.json',
    'docs/coverage/features.json', 'docs/coverage/inventory.json',
]
NEW_MD = [
    'docs/acceptance/oss/OSS_OPEN_SOURCE_REUSE_POLICY.md',
    'docs/acceptance/oss/OSS-01_IMPLEMENTATION_PLAN.md',
    'docs/acceptance/oss/OSS-01.2-R3-04_INTERNAL_USE_REPLAN.md',
    'docs/acceptance/oss/OSS-STRATEGY-01_ACCEPTANCE_REPORT.md',
]

def sha(p):
    h = hashlib.sha256()
    with Path(p).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()

def dump(name, obj):
    (OUT / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT).decode('utf-8', errors='strict')

def git_state():
    status = git('status', '--porcelain=v1', '-uall').splitlines()
    return dict(branch=git('branch', '--show-current').strip(), head=git('rev-parse', 'HEAD').strip(),
                status=status, tracked_changed=sum(not x.startswith('??') for x in status),
                untracked=sum(x.startswith('??') for x in status),
                staged=git('diff', '--cached', '--name-only').splitlines(),
                index_sha256=sha(ROOT / '.git/index'))

def protected():
    old = json.loads((ROOT / 'docs/oss/evidence/oss_01_2_r3/r3_04_01/baseline.json').read_text('utf-8'))
    checked = {}; errors = []
    for group, entries in old['protected_groups'].items():
        rows = []
        for path, expected in entries.items():
            try:
                actual = hashlib.sha256(relocate.protected_bytes(Path(path))).hexdigest()
                if actual != expected:
                    errors.append(dict(group=group, path=path, expected=expected, actual=actual))
                rows.append(dict(path=path, sha256=actual))
            except Exception as e:
                errors.append(dict(group=group, path=path, error=str(e)))
        checked[group] = rows
    for group in ['native68', 'production_pyarrow_files']:
        rows = []
        for path, expected in old[group].items():
            p = Path(path) if group == 'native68' else ROOT / '.venv' / path
            actual = sha(p) if p.is_file() else None
            rows.append(dict(path=str(p), sha256=actual))
            if actual != expected:
                errors.append(dict(group=group, path=str(p), expected=expected, actual=actual))
        checked[group] = rows
    fonts = []
    for asset in old['assets']:
        p = Path(asset['original_file'])
        actual = sha(p) if p.is_file() else None
        fonts.append(dict(path=str(p), sha256=actual, content_group=asset['content_group']))
        if actual != asset['sha256']:
            errors.append(dict(group='fonts571', path=str(p), expected=asset['sha256'], actual=actual))
    checked['fonts571'] = fonts
    return dict(groups=checked, errors=errors)

def baseline():
    if (OUT / 'baseline.json').exists():
        raise SystemExit('Refusing to overwrite the original task baseline')
    state = git_state()
    names = git('ls-files', '--cached', '--others', '--exclude-standard', '-z').split('\0')
    files = {}
    for name in sorted(set(names)):
        if not name or name.startswith('docs/oss/evidence/oss_strategy_01/'):
            continue
        if any(part == '.env' or part.startswith('.env.') for part in Path(name).parts):
            continue  # never read secrets
        p = ROOT / name
        if p.is_file():
            files[name] = sha(p)
    reports = []
    for p in sorted((ROOT / 'docs/acceptance/oss').glob('*.md')):
        text = p.read_text('utf-8')
        reports.append(dict(path=p.relative_to(ROOT).as_posix(), sha256=sha(p), bytes=p.stat().st_size,
                            headings=[x for x in text.splitlines() if x.startswith('#')]))
    integrity = protected()
    result = dict(task='OSS-STRATEGY-01', utc=datetime.now(timezone.utc).isoformat(), git=state,
                  files=files, history_reports=reports, protected=integrity,
                  allowed_existing_changes=SHARED,
                  business_features=json.loads((ROOT/'docs/coverage/features.json').read_text('utf-8'))['features'])
    dump('baseline.json', result)
    print(json.dumps(dict(git_counts={k:state[k] for k in ['branch','head','tracked_changed','untracked','staged']},
                          files=len(files), history_reports=len(reports),
                          protected_groups={k:len(v) for k,v in integrity['groups'].items()}, errors=integrity['errors'])))
    if integrity['errors']:
        raise SystemExit(1)

def final():
    before = json.loads((OUT/'baseline.json').read_text('utf-8'))
    changes = []; unexpected = []
    for name, expected in before['files'].items():
        p = ROOT / name
        actual = sha(p) if p.is_file() else None
        if actual != expected:
            row = dict(path=name, old_sha256=expected, new_sha256=actual)
            changes.append(row)
            if name not in SHARED:
                unexpected.append(row)
    state = git_state()
    identity_ok = all(state[k] == before['git'][k] for k in ['branch','head','staged','index_sha256'])
    features_ok = before['business_features'] == json.loads((ROOT/'docs/coverage/features.json').read_text('utf-8'))['features']
    integrity = protected()
    # Persist the real integrity observations before checking the report's link
    # to this output itself. The independent policy pass subsequently rechecks
    # the fully written file and all links. No fabricated placeholder is used.
    dump('final-integrity.json', dict(task='OSS-STRATEGY-01', git=state,
         existing_file_changes=changes, unexpected_existing_changes=unexpected,
         protected=integrity, link_check='IN_PROGRESS', passed=False))
    links = []
    for name in [*NEW_MD, 'AGENTS.md']:
        p = ROOT/name
        for _, _, url in archive.link_spans(p.read_text('utf-8')):
            resolved = archive.resolve_link(url,p,ROOT)
            if resolved and not resolved[0].exists():
                links.append(dict(source=name, url=url, resolved=str(resolved[0])))
    result = dict(task='OSS-STRATEGY-01', utc=datetime.now(timezone.utc).isoformat(), git=state,
                  existing_file_changes=changes, unexpected_existing_changes=unexpected,
                  git_identity_and_index_unchanged=identity_ok, business_feature_objects_unchanged=features_ok,
                  protected=integrity, broken_local_links=links,
                  passed=not unexpected and identity_ok and features_ok and not integrity['errors'] and not links)
    dump('final-integrity.json', result)
    print(json.dumps(dict(passed=result['passed'], existing_changes=len(changes), unexpected=unexpected,
                          git_identity_ok=identity_ok, business_features_unchanged=features_ok,
                          protection_errors=integrity['errors'], broken_links=links,
                          git_counts={k:state[k] for k in ['tracked_changed','untracked','staged']})))
    if not result['passed']:
        raise SystemExit(1)

if __name__ == '__main__':
    {'baseline': baseline, 'final': final}[sys.argv[1]]()
