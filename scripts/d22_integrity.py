"""Read-only protected historical evidence inventory. No database writes."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'desktop/evidence/d22'


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def freeze():
    baseline = json.loads((ROOT / 'desktop/evidence/d21/before.json').read_text('utf-8'))
    protected = dict(baseline['immutable'])
    for folder in ('desktop/evidence/d21', 'docs/d21'):
        for path in (ROOT / folder).rglob('*'):
            if path.is_file(): protected[str(path)] = digest(path)
    path = ROOT / 'desktop/D21_ACCEPTANCE.md'
    protected[str(path)] = digest(path)
    changed = [name for name, sha in protected.items() if digest(Path(name)) != sha]
    if changed: raise RuntimeError('Historical evidence drift: ' + repr(changed))
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / 'before.json'
    if target.exists(): raise RuntimeError('freeze_already_exists')
    target.write_text(json.dumps({'immutable': protected}, indent=2, ensure_ascii=False), 'utf-8')
    print(json.dumps({'protected': len(protected), 'historical_unchanged': True}))


def verify():
    data = json.loads((OUT / 'before.json').read_text('utf-8'))
    changed = [name for name, sha in data['immutable'].items() if not Path(name).is_file() or digest(Path(name)) != sha]
    result = {'protected': len(data['immutable']), 'unchanged': not changed, 'changed': changed}
    (OUT / 'integrity.json').write_text(json.dumps(result, indent=2, ensure_ascii=False), 'utf-8')
    print(json.dumps(result, ensure_ascii=False))
    if changed: raise SystemExit(1)


if __name__ == '__main__':
    import sys
    freeze() if sys.argv[1:] == ['freeze'] else verify()
