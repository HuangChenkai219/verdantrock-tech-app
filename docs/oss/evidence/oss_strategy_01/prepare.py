"""Register this documentation task in the existing catalog and coverage source.

Idempotent for this task only. Never changes business feature objects or old
report records. Run before the original documentation generators.
"""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[4]
OUT=Path(__file__).resolve().parent
TASK='OSS-STRATEGY-01'
REPORT='docs/acceptance/oss/OSS-STRATEGY-01_ACCEPTANCE_REPORT.md'
DOCS={
 'docs/acceptance/oss/OSS_OPEN_SOURCE_REUSE_POLICY.md':'active_reuse_policy',
 'docs/acceptance/oss/OSS-01_IMPLEMENTATION_PLAN.md':'active_overall_plan',
 'docs/acceptance/oss/OSS-01.2-R3-04_INTERNAL_USE_REPLAN.md':'active_forward_replan',
}
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(p): return json.loads((ROOT/p).read_text('utf-8'))
def write(p,obj,crlf=False):
 s=json.dumps(obj,ensure_ascii=False,indent=2)+'\n'
 if crlf:s=s.replace('\n','\r\n')
 (ROOT/p).write_bytes(s.encode('utf-8'))

c=load('docs/acceptance/catalog.json')
entry=dict(task_id=TASK,category='oss',reports=[dict(path=REPORT,
 status='CONDITIONAL：策略与规划已完成；旧迁移总校验存在既存FAIL，未实施集成',archive_sha256=sha(ROOT/REPORT))],
 archive_status='唯一正文；保留全部历史结论；后续任务待单独批准')
old=next((i for i,x in enumerate(c['tasks']) if x['task_id']==TASK),None)
if old is None:c['tasks'].append(entry)
else:c['tasks'][old]=entry
for path,role in DOCS.items():
 if not any(x['path']==path for x in c['documents']):
  c['documents'].append(dict(task_id=TASK,category='oss',type=role,path=path,source=path))
write('docs/acceptance/catalog.json',c,True)
f=load('docs/coverage/features.json')
f['user_requirements']['user:'+TASK]='内部员工使用场景下优先复用成熟源码；技术A-D、许可和执行授权分离；重排R3-04后续任务，不改历史结论，不实施业务/依赖/数据库/真实来源，不提交Git。'
for path in [REPORT,*DOCS]:
 f['requirements'][path]=dict(signature=sha(ROOT/path),features=['SOURCE-OVERTURE','WORKSPACE-DEVELOPMENT'],
  note='当前策略与规划文档；不是组件接管、原生/生产验收或真实授权。历史商业分发BLOCKED原文保留。')
write('docs/coverage/features.json',f,True)

baseline=load('docs/oss/evidence/oss_strategy_01/baseline.json')
additional=['AGENTS.md','docs/acceptance/README.md','docs/coverage/SYNC_PROCESS.md',
 'docs/architecture/ARCHITECTURE_BASELINE.md','docs/development/WINDOWS_DEVELOPMENT_POLICY.md',
 'pyproject.toml','src/verdantrock_leads/providers.py',
 'src/verdantrock_leads/multi_source/overture_controlled/local_locator.py',
 'src/verdantrock_leads/multi_source/overture_controlled/parquet.py',
 'docs/oss/evidence/oss_01_2_r2/fixed-requirements.lock']
reviewed=dict(task=TASK,scope='Historical reports, actual source, active policy and frozen evidence; not new runtime tests',
 history_reports=baseline['history_reports'],
 additional=[dict(path=p,sha256_at_task_start=baseline['files'].get(p),
                  sha256_current=sha(ROOT/p)) for p in additional],
 decisions=[
  'OSS-01.1: 33 candidates; no complete mature/legal replacement; components preferred',
  'R1/R2 offline evidence is historical; no fresh runtime or performance pass counted',
  'R3-01 source/workflow identified but independent strict build proof remains blocked',
  'R3-02 actual static versions and conditional severe risks remain gates for selected binary',
  'R3-03 baseline 9/51/511 and R3-04-01 forward projection 9/55/507 retained separately',
  'Current core already uses PyArrow; geometry and matching have existing mature dependencies',
  'Accepted architecture already uses a single-company internal tenant; no architecture redesign needed'])
write('docs/oss/evidence/oss_strategy_01/reviewed-inputs.json',reviewed)
sources=dict(task=TASK,access_date='2026-11-17',method='Public web tool primary-source review; no private credentials or API/data collection',
 responses_are_not_locally_saved_http_bodies=True,
 observations=[
  dict(url='https://www.gnu.org/licenses/gpl-faq.html#InternalDistribution',result='official search excerpts available; earlier direct-open timeout retained as limitation',
       finding='Private use/modification inside one organisation distinguished from providing copies outside it'),
  dict(url='https://www.gnu.org/licenses/agpl-3.0.html#section13',result='official licence search text reviewed; alternate direct-open attempts timed out',
       finding='Modified covered version with remote network interaction may trigger corresponding-source offer; internal network is not blanket exemption'),
  dict(url='https://www.mozilla.org/en-US/MPL/2.0/FAQ/',result='official page and search reviewed',
       finding='Internal organisation use versus external distribution; covered-file scope and browser delivery distinction'),
  dict(url='https://www.apache.org/licenses/LICENSE-2.0',result='official licence page reviewed',
       finding='Applicable licence/copyright, modification notice and NOTICE preservation; no trademark grant')],
 boundaries='Management rules, not legal opinion or per-component licence clearance. No false HTTP status, saved-body SHA, newest version or blanket exemption claims.')
write('docs/oss/evidence/oss_strategy_01/license-source-review.json',sources)
print(json.dumps(dict(task=TASK,registered_documents=len(DOCS)+1,business_features_unchanged=True)))
