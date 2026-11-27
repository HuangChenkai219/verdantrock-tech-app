"""Run the project's original documentary gates; never starts application services."""
import json, os, shutil, subprocess
from datetime import datetime, timezone
from audit import ROOT, OUT, dump, sha

if __name__ == '__main__':
    env = os.environ.copy()
    env.update(PYTHONDONTWRITEBYTECODE='1', PYTHONUTF8='1', PYTEST_ADDOPTS='-p no:cacheprovider')
    results = []
    for name, extra in [('coverage-gate-render-final', ['-Render']), ('coverage-gate-check-final', [])]:
        path = OUT / (name + '.txt')
        if path.exists():
            raise FileExistsError('Keep each attempt separately')
        command = [shutil.which('pwsh'), '-NoProfile', '-File', str(ROOT / 'scripts/check-feature-coverage.ps1'), *extra]
        with path.open('w', encoding='utf-8') as stream:
            result = subprocess.run(command, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT)
        row = dict(id=name, command=command, exit_code=result.returncode, utc=datetime.now(timezone.utc).isoformat(), log=path.relative_to(ROOT).as_posix(), sha256=sha(path))
        results.append(row)
        dump('final-gate-results.json', results)
        print(json.dumps(dict(**row, tail=path.read_text('utf-8', errors='replace')[-1500:]), ensure_ascii=True), flush=True)
        if result.returncode:
            raise SystemExit(result.returncode)
