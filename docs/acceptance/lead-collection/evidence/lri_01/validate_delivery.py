"""Validate LRI-01 delivered records without executing application code."""
import ast, json, re
from pathlib import Path
from urllib.parse import unquote
from audit import ROOT, OUT, sha, dump

if __name__ == '__main__':
    checks = []
    def check(name, condition, details=None):
        checks.append(dict(id=name, status='PASS' if condition else 'FAIL', details=details))
    report = ROOT / 'docs/acceptance/lead-collection/LRI-01_ACCEPTANCE_REPORT.md'
    sources = json.loads((OUT / 'source-change-register.json').read_text('utf-8'))
    errors = []
    for row in sources:
        p = ROOT / row['path']
        if sha(p) != row['after']:
            errors.append(row['path'])
        ast.parse(p.read_text('utf-8-sig'), filename=str(p))
    ast.parse((ROOT / 'tests/test_lri_01.py').read_text('utf-8-sig'))
    check('source_hashes_and_syntax', not errors, dict(existing_files=len(sources), errors=errors))
    matrix = json.loads((OUT / 'entry-takeover-matrix.json').read_text('utf-8'))
    errors = [r['path'] for r in matrix if sha(ROOT / r['path']) != r['sha256']]
    check('entry_evidence_hashes', not errors, dict(groups=len(matrix), errors=errors))
    missing = []
    links = re.findall(r'\[[^\]]*\]\(([^)]+)\)', report.read_text('utf-8'))
    for link in links:
        value = unquote(link.split('#', 1)[0].strip('<>'))
        if not value or re.match(r'^[a-zA-Z]+://', value):
            continue
        if not (report.parent / value).is_file():
            missing.append(link)
    check('report_local_links', not missing, dict(checked=len(links), missing=missing))
    c = json.loads((ROOT / 'docs/acceptance/catalog.json').read_text('utf-8'))
    entries = [t for t in c['tasks'] if t['task_id'] == 'LRI-01']
    check('single_catalog_entry', len(entries) == 1)
    check('catalog_report_hash', len(entries) == 1 and entries[0]['reports'][0]['archive_sha256'] == sha(report))
    features = json.loads((ROOT / 'docs/coverage/features.json').read_text('utf-8'))
    check('unchanged_business_feature_states', features['features'] == json.loads((OUT / 'business-features-before.json').read_text('utf-8')))
    check('report_requirement_signature', features['requirements'][report.relative_to(ROOT).as_posix()]['signature'] == sha(report))
    check('index_requirement_signature', features['requirements']['docs/acceptance/INDEX.md']['signature'] == sha(ROOT / 'docs/acceptance/INDEX.md'))
    summary = json.loads((OUT / 'test-summary.json').read_text('utf-8'))
    check('deduplicated_business_results', summary['unique_count'] == 365 and summary['counts'] == {'PASS': 365}, summary['counts'])
    integrity = json.loads((OUT / 'final-integrity.json').read_text('utf-8'))
    check('protected_files_and_original_databases', integrity['passed'] and not integrity['errors'])
    gate_results = json.loads((OUT / 'final-gate-results.json').read_text('utf-8'))
    check('original_render_and_drift_gates', len(gate_results) == 2 and all(r['exit_code'] == 0 and sha(ROOT / r['log']) == r['sha256'] for r in gate_results))
    manifest = json.loads((OUT / 'delivery-manifest.json').read_text('utf-8'))
    errors = [r['path'] for r in manifest['added'] if sha(ROOT / r['path']) != r['sha256']]
    check('delivery_manifest_hashes', not errors, dict(files=len(manifest['added']), errors=errors))
    dump('delivery-validation.json', dict(passed=all(r['status'] == 'PASS' for r in checks), checks=checks,
        limits='Documentary checks, not production or native UI acceptance. Manifest excludes its own hash and this validation output to avoid a digest cycle.'))
    print(json.dumps(dict(passed=all(r['status'] == 'PASS' for r in checks), checks=checks), ensure_ascii=True))
    if any(r['status'] != 'PASS' for r in checks):
        raise SystemExit(1)
