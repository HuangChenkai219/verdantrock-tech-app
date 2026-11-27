"""Generate current-task documentary delivery hashes without self-hash cycles."""
import hashlib
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[4]
OUT=Path(__file__).resolve().parent
SHARED=['AGENTS.md','docs/acceptance/catalog.json','docs/acceptance/INDEX.md',
        'docs/acceptance/platform/generated/REQUIREMENTS_INDEX.md','docs/coverage/features.json',
        'docs/coverage/inventory.json','docs/coverage/SOURCE_MAP.json','docs/coverage/check-result.json']
def info(p,purpose):
    return dict(path=p.relative_to(ROOT).as_posix(),sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
                bytes=p.stat().st_size,purpose=purpose)
paths=list(OUT.glob('*'))+[ROOT/'docs/oss/component-evaluation.json']
paths+=list((ROOT/'docs/acceptance/oss').glob('OSS-STRATEGY-01*.md'))
paths += [ROOT/'docs/acceptance/oss'/p for p in ['OSS_OPEN_SOURCE_REUSE_POLICY.md','OSS-01_IMPLEMENTATION_PLAN.md','OSS-01.2-R3-04_INTERNAL_USE_REPLAN.md']]
rows=[]
for p in sorted(set(paths)):
    if not p.is_file() or p.name in ['delivery-manifest.json','evidence-index.json']:continue
    rows.append(info(p,'Current-task policy/planning or supporting audit evidence; not production implementation'))
rows += [info(ROOT/p,'Explicitly authorised active policy/catalog update or original-generator output') for p in SHARED]
manifest=dict(schema_version='1.0',task='OSS-STRATEGY-01',self_and_index_excluded=True,
    historical_files_deleted_or_moved=[],files=rows,
    verification_scope='Hashes show documentary integrity; they are not source licences or business authority')
(OUT/'delivery-manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
(OUT/'evidence-index.json').write_text(json.dumps(dict(task='OSS-STRATEGY-01',files=rows,
    manifest='delivery-manifest.json',limits='No runtime, production, licence clearance or new source permission proved'),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(dict(delivery_entries=len(rows),current_task_files=len(rows)-len(SHARED),modified_existing=len(SHARED))))
