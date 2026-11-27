"""Final read-only comparison; writes only this stage's audit evidence."""
from pathlib import Path
from collections import defaultdict
import datetime, hashlib, json, re, subprocess, sys
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'docs/oss/evidence/oss_01_2_r3/r3_03'
REPORT = 'docs/acceptance/oss/OSS-01.2-R3-03_ACCEPTANCE_REPORT.md'
SHARED = {'docs/acceptance/INDEX.md', 'docs/acceptance/catalog.json',
          'docs/acceptance/platform/generated/REQUIREMENTS_INDEX.md',
          'docs/coverage/SOURCE_MAP.json', 'docs/coverage/check-result.json',
          'docs/coverage/features.json', 'docs/coverage/inventory.json'}
load = lambda p: json.loads(Path(p).read_text(encoding='utf-8-sig'))
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()

def write(name, value):
    p = OUT / name
    if p.exists():
        raise FileExistsError(p)
    p.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def main():
    b = load(OUT / 'baseline.json')
    errors = []
    git = lambda *a: subprocess.check_output(['git', *a], cwd=ROOT, text=True, encoding='utf-8').strip()
    state = {'branch': git('branch', '--show-current'), 'head': git('rev-parse', 'HEAD'),
             'status': git('status', '--porcelain=v1', '-uall'),
             'staged': git('diff', '--cached', '--name-only'),
             'index_sha256': sha(ROOT / git('rev-parse', '--git-path', 'index'))}
    for k in ['branch', 'head', 'staged', 'index_sha256']:
        if state[k] != b['git'][k]:
            errors.append('Git changed: ' + k)
    changed, missing = [], []
    for f, h in b['files'].items():
        if not (ROOT / f).is_file():
            missing.append(f)
        elif sha(ROOT / f) != h:
            changed.append(f)
    errors += missing + [f for f in changed if f not in SHARED]
    sys.path.insert(0, str(ROOT / 'tools/doc_archive'))
    import relocate
    groups = {}
    for group, items in b['protected_groups'].items():
        bad = []
        for absolute, v in items.items():
            h = hashlib.sha256(relocate.protected_bytes(Path(absolute))).hexdigest()
            if h != v['before_sha256'] or h != v['historical_sha256']:
                bad.append(absolute)
        groups[group] = {'checked': len(items), 'mismatches': bad}
        errors.extend(bad)
    manifests = {}
    for rel, before in b['prior_manifests'].items():
        m = load(ROOT / rel)
        bad, shared = [], []
        for f, v in m['files'].items():
            if not (ROOT / f).is_file():
                bad.append(f)
            elif sha(ROOT / f) != v['sha256']:
                (shared if f in SHARED else bad).append(f)
        body_same = sha(ROOT / rel) == before['manifest_sha256']
        manifests[rel] = {'entries': len(m['files']), 'manifest_unchanged': body_same,
                          'immutable_mismatches': bad, 'controlled_shared_index_drift': shared}
        errors.extend(bad)
        if not body_same:
            errors.append(rel)
    native_bad = [f for f, h in b['native68_before'].items() if sha(f) != h]
    production_bad = [f for f, h in b['production_pyarrow_files'].items() if sha(ROOT / '.venv' / f) != h]
    errors.extend(native_bad + production_bad)
    site = ROOT / '.pytest-tmp/oss-01-2-r2/env-fixed/Lib/site-packages'
    groups_now = defaultdict(list)
    asset_bad = []
    for x in b['assets']:
        p = site / x['path']
        if sha(p) != x['sha256'] or p.stat().st_size != x['bytes']:
            asset_bad.append(x['path'])
        groups_now[x['sha256']].append(x['path'])
    errors.extend(asset_bad)
    if dict(groups_now) != b['content_groups']:
        errors.append('569 content group mapping')
    issues = load(ROOT / 'docs/d6/issues.json')
    sources = load(ROOT / 'config/source_admission.disabled.json')
    source_disabled = sources['runtime_enabled'] is False and len(sources['candidates']) == 23 and all(
        x['enabled'] is False and x['max_requests'] == 0 and x['max_cost_microusd'] == 0 for x in sources['candidates'])
    if len(issues['issues']) != 89 or not source_disabled:
        errors.append('issue/source counts or disabled state')
    features = load(ROOT / 'docs/coverage/features.json')
    prior_features = json.loads(git('show', 'HEAD:docs/coverage/features.json'))
    feature_states_unchanged = features['features'] == prior_features['features']
    if not feature_states_unchanged:
        errors.append('business feature state changed')
    catalog = load(ROOT / 'docs/acceptance/catalog.json')
    task = next(t for t in catalog['tasks'] if t['task_id'] == 'OSS-01.2-R3-03')
    catalog_sha_ok = task['reports'][0]['archive_sha256'] == sha(ROOT / REPORT)
    if not catalog_sha_ok:
        errors.append('report catalog SHA')
    commands = load(OUT / 'command-results.json')
    if any(x['exit_code'] != 0 for x in commands['gate_commands']):
        errors.append('gate command failed')
    planned = {str(OUT / n) for n in ['final-integrity.json', 'evidence-index.json', 'delivery-manifest.json']}
    link_errors, link_count = [], 0
    for rel in [REPORT, 'docs/acceptance/INDEX.md']:
        p = ROOT / rel
        for href in re.findall(r'\]\(([^)]+)\)', p.read_text(encoding='utf-8')):
            url = urlsplit(href.strip('<>'))
            if url.scheme or not url.path:
                continue
            target = (p.parent / unquote(url.path)).resolve()
            link_count += 1
            if not target.exists() and str(target) not in planned:
                link_errors.append({'document': rel, 'href': href})
    errors.extend(str(x) for x in link_errors)
    result = {'task': 'OSS-01.2-R3-03', 'utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'status': 'PASS' if not errors else 'FAIL', 'git_before': b['git'], 'git_after': state,
              'existing_files_checked': len(b['files']), 'existing_file_changes': changed, 'missing': missing,
              'allowed_active_files': sorted(SHARED), 'protected_groups': groups, 'prior_manifests': manifests,
              'production_pyarrow': {'version': '23.0.1', 'files_checked': len(b['production_pyarrow_files']), 'mismatches': production_bad},
              'sdk_native_files': {'checked': len(b['native68_before']), 'mismatches': native_bad},
              'assets': {'checked': len(b['assets']), 'groups': len(groups_now), 'mismatches': asset_bad},
              'issues': 89, 'disabled_candidates': 23, 'source_state_unchanged_and_disabled': source_disabled,
              'business_features': len(features['features']), 'business_feature_states_unchanged': feature_states_unchanged,
              'catalog_report_sha_verified': catalog_sha_ok,
              'local_links': {'checked': link_count, 'errors': link_errors, 'deferred_actual_checks': sorted(planned)},
              'errors': errors,
              'limits': 'File comparisons only; no database opens, candidate execution or production changes. Shared generated indexes intentionally differ from old snapshots; immutable manifests remain intact.'}
    write('final-integrity.json', result)
    if errors:
        raise SystemExit(json.dumps(errors, ensure_ascii=False))
    evidence = []
    for p in sorted(OUT.rglob('*')):
        if not p.is_file():
            continue
        name = p.name
        purpose = ('Final authoritative decision/projection' if '-final.' in name else
                   'Initial retained failure or first projection' if 'first' in name else
                   'Official source response or extracted licence text' if p.parent.name in {'public', 'candidates'} or 'license' in name and name.endswith('.txt') else
                   'Audit evidence, provenance, consistency or gate record; see content and artifact-relationships.json')
        evidence.append({'path': p.relative_to(ROOT).as_posix(), 'bytes': p.stat().st_size, 'sha256': sha(p), 'purpose': purpose})
    scripts = list((ROOT / 'prototypes/oss_01_2_r3_03').glob('*.py'))
    write('evidence-index.json', {'task': 'OSS-01.2-R3-03', 'report': REPORT, 'records': evidence,
           'authoritative_final': ['asset-license-decisions-final.json', 'license-risk-matrix-final.json', 'findings-summary-final.json', 'source-verification-final.json'],
           'initial_records_retained': True, 'note': 'Evidence index excludes itself and the later manifest to avoid hash cycles. delivery-manifest.json covers this index and all delivered files.'})
    files = sorted(set([p for p in OUT.rglob('*') if p.is_file()] + scripts + [ROOT / REPORT] + [ROOT / f for f in SHARED]))
    write('delivery-manifest.json', {'task': 'OSS-01.2-R3-03', 'self_excluded': True,
          'files': {p.relative_to(ROOT).as_posix(): {'sha256': sha(p), 'bytes': p.stat().st_size,
                     'purpose': 'Active catalog/coverage controlled update' if p.relative_to(ROOT).as_posix() in SHARED else 'R3-03 audit deliverable; not production component'} for p in files}})
    print(json.dumps({'integrity': result['status'], 'protected': groups, 'changed': changed,
                      'evidence_files': len(evidence), 'delivered_files': len(files), 'errors': errors}, ensure_ascii=False))

if __name__ == '__main__':
    main()
