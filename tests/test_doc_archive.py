"""Documentation-only archive rules, no business imports or database access."""
from pathlib import Path
import importlib.util
import json
import sys
import pytest

MODULE=Path(__file__).resolve().parents[1]/'tools/doc_archive/archive.py'
spec=importlib.util.spec_from_file_location('doc_archive',MODULE)
archive=importlib.util.module_from_spec(spec)
spec.loader.exec_module(archive)

@pytest.mark.parametrize('task,module,expected',[
 ('OSS-01.2-R1','security','oss'),('D26.6.2-Fix','platform','d-series'),
 ('D3','materials','d-series'),('CRM-02','crm','crm'),
 ('DOC-ARCHIVE-01','documentation','platform'),('M4-Lite','materials','materials'),
 ('TASK5.2.12','leads','lead-collection'),('UNKNOWN-01','unknown','other')])
def test_category_precedence(task,module,expected):
 assert archive.category_for(task,module)==expected

def test_report_name_does_not_make_a_formal_acceptance():
 assert archive.document_kind('TEST_REPORT.md','# 测试报告\n\n规划：尚未执行测试。')=='test'
 assert archive.document_kind('REPORT.md','# 实施计划\n\n下一阶段验收标准：不得提前实施。')=='technical'
 assert archive.document_kind('ACCEPTANCE_REPORT.md','# 待审批申请\n\n这是申请草案，未执行。')!='acceptance'

def test_real_acceptance_requires_content_evidence():
 text='# D24 统一实施与验收报告\n\n最终验收：仅DEV_LOCAL合成环境通过。测试24项通过。\n'
 assert archive.document_kind('D24_ACCEPTANCE.md',text)=='acceptance'

def test_copy_with_link_relocation_keeps_every_non_url_byte(tmp_path):
 old=tmp_path/'old/report.md';old.parent.mkdir();asset=tmp_path/'evidence/result.json';asset.parent.mkdir();asset.write_text('{}')
 raw=b'# verdict: FAIL\r\n\r\n[proof](../evidence/result.json)\r\n'
 new=tmp_path/'docs/acceptance/d-series/report.md'
 revised,patches=archive.relocate_links(raw,old,new,tmp_path,{})
 assert b'verdict: FAIL\r\n' in revised
 assert patches and archive.undo_link_patches(revised,patches)==raw
 assert (new.parent/patches[0]['new_url']).resolve()==asset.resolve()

def test_collision_never_overwrites_a_different_report(tmp_path):
 target=tmp_path/'report.md';target.write_text('existing')
 with pytest.raises(FileExistsError):archive.safe_copy(b'different',target)
 assert target.read_text()=='existing'

def test_status_is_from_verdict_not_arbitrary_test_pass():
 text='# Task\n测试100 PASS\n\n## 最终验收结论\n整体部分通过，真实授权未验收。'
 status,quote=archive.extract_status(text)
 assert status=='部分通过' and '部分通过' in quote

def test_safe_task_identifier_rejects_paths():
 with pytest.raises(ValueError):archive.canonical_path('../D26',Path('.'))

def test_archive_rules_and_acceptance_plan_are_not_completed_reports():
 assert archive.document_kind('README.md','# 正式验收报告管理规范\n\n每个任务完成后生成报告，PASS／FAIL如实填写。')=='technical'
 assert archive.document_kind('M4_ACCEPTANCE_PLAN.md','# 桌面外壳开发准入验收计划\n\nREADY_FOR_DESKTOP_SHELL 需要检查。')=='technical'

def test_inline_code_is_not_a_live_link(tmp_path):
 old=tmp_path/'report.md';(tmp_path/'asset.json').write_text('{}')
 raw=b'Example: `[proof](asset.json)`\n'
 new=tmp_path/'archive/report.md'
 revised,patches=archive.relocate_links(raw,old,new,tmp_path,{})
 assert revised==raw and not patches

def test_archived_reports_preserve_original_bytes_except_recorded_urls():
 root=MODULE.parents[2]
 rows=json.loads((root/'docs/acceptance/platform/evidence/doc_archive_01/archive-ledger.json').read_text(encoding='utf-8'))
 assert rows
 for r in rows:
  migration=root/'docs/acceptance/platform/evidence/doc_archive_01/relocation-ledger.json'
  if migration.exists():
   journal=json.loads(migration.read_text(encoding='utf-8'))
   assert journal['state']=='COMMITTED'
   assert not (root/r['path']).exists()
   original=_relocator().read_legacy_document(r['path'],root,journal)
  else:original=(root/r['path']).read_bytes()
  copy=(root/r['destination']).read_bytes()
  later=root/'docs/acceptance/platform/evidence/doc_archive_01/task-documents-ledger.json'
  if later.exists():
   current=copy;copy=_taskdocs().read_previous_bytes(r['destination'],root)
   if current!=copy:
    version=json.loads(later.read_text(encoding='utf-8'))
    edit=next(e for e in version['edits'] if e['path']==r['destination'])
    assert archive.sha256(current)==edit['after_sha256']
  assert archive.sha256(original)==r['sha256']
  assert archive.sha256(copy)==r['archive_sha256']
  assert archive.undo_link_patches(copy,r['link_patches'])==original

def test_catalog_has_one_row_per_task_and_all_targets_exist():
 root=MODULE.parents[2];catalog=json.loads((root/'docs/acceptance/catalog.json').read_text(encoding='utf-8'))
 tasks=catalog['tasks'];ids=[r['task_id'] for r in tasks]
 assert len(ids)==len(set(ids))
 for task in tasks:
  assert task['reports']
  for report in task['reports']:assert (root/report['path']).is_file()

def test_historical_failures_and_blocked_sources_stay_visible():
 root=MODULE.parents[2];catalog=json.loads((root/'docs/acceptance/catalog.json').read_text(encoding='utf-8'))
 rows={r['task_id']:r for r in catalog['tasks']}
 assert '部分通过' in rows['OSS-01.2']['reports'][0]['status']
 assert all(s in rows['OSS-01.2-R1']['reports'][0]['status'] for s in ['部分通过','FAIL','BLOCKED'])
 verdicts=[r['status'] for r in rows['D26.6.2']['reports']]
 assert any('历史 FAIL' in s for s in verdicts) and any('重新技术验收通过' in s for s in verdicts)

def test_index_is_rendered_from_reviewed_catalog():
 root=MODULE.parents[2];catalog=json.loads((root/'docs/acceptance/catalog.json').read_text(encoding='utf-8'))
 assert (root/'docs/acceptance/INDEX.md').read_text(encoding='utf-8')==archive.render_index(catalog,root)

def _relocator():
 sys.path.insert(0,str(MODULE.parent))
 import relocate
 return relocate

def _pair(tmp_path):
 old=tmp_path/'old/report.md';old.parent.mkdir();old.write_bytes(b'# Historical verdict: FAIL\n')
 new=tmp_path/'docs/acceptance/platform/report.md';new.parent.mkdir(parents=True);new.write_bytes(old.read_bytes())
 return {'path':old.relative_to(tmp_path).as_posix(),'destination':new.relative_to(tmp_path).as_posix(),
         'sha256':archive.sha256(old.read_bytes()),'archive_sha256':archive.sha256(new.read_bytes()),'link_patches':[]},old,new

def test_retirement_requires_explicit_approval(tmp_path):
 row,old,new=_pair(tmp_path)
 with pytest.raises(PermissionError):_relocator().retire_single(row,tmp_path,approved=False)
 assert old.exists() and new.exists()

def test_retirement_refuses_changed_canonical(tmp_path):
 row,old,new=_pair(tmp_path);new.write_bytes(b'tampered')
 with pytest.raises(ValueError):_relocator().retire_single(row,tmp_path,approved=True)
 assert old.exists()

def test_retirement_refuses_original_drift(tmp_path):
 row,old,new=_pair(tmp_path);old.write_bytes(b'unexpected edit')
 with pytest.raises(ValueError):_relocator().retire_single(row,tmp_path,approved=True)
 assert old.read_bytes()==b'unexpected edit'

def test_retirement_keeps_one_file_and_can_restore_original_bytes(tmp_path):
 row,old,new=_pair(tmp_path);expected=old.read_bytes()
 _relocator().retire_single(row,tmp_path,approved=True)
 assert not old.exists() and new.exists()
 assert _relocator().restore_original(row,tmp_path)==expected

def test_retirement_rejects_outside_root_paths(tmp_path):
 row,old,new=_pair(tmp_path);row['path']='../outside.md'
 with pytest.raises(ValueError):_relocator().retire_single(row,tmp_path,approved=True)
 assert old.exists()

def test_repointing_changes_only_approved_target(tmp_path):
 root=tmp_path;source=root/'plan.md';old=root/'old.md';old.write_text('old');new=root/'new.md';new.write_text('new');other=root/'other.md';other.write_text('other')
 raw=f'[approved](old.md)\n[other](<{other.as_posix()}>)\n'.encode()
 revised,patches=archive.relocate_links(raw,source,source,root,{str(old.resolve()):new},only_mapped=True)
 assert len(patches)==1 and b'[approved](new.md)' in revised
 assert f'[other](<{other.as_posix()}>)'.encode() in revised

def test_restoration_rejects_tampered_canonical(tmp_path):
 row,old,new=_pair(tmp_path);_relocator().retire_single(row,tmp_path,approved=True);new.write_bytes(b'tampered')
 with pytest.raises(ValueError):_relocator().restore_original(row,tmp_path)

def test_document_alias_cannot_replace_a_database_integrity_read(tmp_path):
 row,old,new=_pair(tmp_path);row['path']='data/real.sqlite3'
 journal={'originals':[row],'edited_documents':[]}
 with pytest.raises(ValueError):_relocator().read_legacy_document(row['path'],tmp_path,journal)

def test_approved_real_migration_has_one_canonical_per_report():
 root=MODULE.parents[2];p=root/'docs/acceptance/platform/evidence/doc_archive_01/relocation-ledger.json'
 assert p.exists(), 'Approved migration has not executed yet'
 journal=json.loads(p.read_text(encoding='utf-8'))
 assert journal['state']=='COMMITTED' and len(journal['retired_done'])==136
 assert len(journal['edited_documents'])==37
 assert sum(len(e['link_patches']) for e in journal['edited_documents'])==126
 for row in journal['originals']:
  assert not (root/row['path']).exists()
  assert (root/row['destination']).is_file()

def test_external_protected_template_uses_physical_bytes_only(tmp_path):
 root=tmp_path/'repo';root.mkdir();template=tmp_path/'workbuddy';template.mkdir()
 source=template/'view.tsx';source.write_bytes(b'protected external template')
 assert _relocator().protected_bytes(source,root,{'originals':[],'edited_documents':[]})==source.read_bytes()


def test_verify_relocation_checks_journal_only_and_preserves_evidence(tmp_path,monkeypatch,capsys):
 row,old,canonical=_pair(tmp_path)
 module=_relocator();module.retire_single(row,tmp_path,approved=True)
 journal={'state':'COMMITTED','originals':[row],'retired_done':[row['path']],'edited_documents':[]}
 evidence=tmp_path/'relocation-integrity.json';evidence.write_bytes(b'original audit result')
 def load(name):
  assert name=='relocation-ledger.json'
  return journal
 monkeypatch.setattr(module,'ROOT',tmp_path)
 monkeypatch.setattr(module,'OUT',tmp_path)
 monkeypatch.setattr(module.run,'load',load)
 module.verify()
 result=json.loads(capsys.readouterr().out)
 assert result['approved_single_canonical'] and result['historical_reports_restorable']==1
 assert result['current_database_protection']=='NOT_EVALUATED'
 canonical.write_bytes(b'changed canonical')
 with pytest.raises(SystemExit):module.verify()
 assert json.loads(capsys.readouterr().out)['historical_reports_restorable']==0
 assert evidence.read_bytes()==b'original audit result'

def test_location_guard_rejects_misplaced_report_and_allows_plan(tmp_path):
 report=tmp_path/'BAD_ACCEPTANCE_REPORT.md';report.write_text('# T 正式验收报告\n\n日期：2026。最终结论：通过。',encoding='utf-8')
 (tmp_path/'PLAN.md').write_text('# 项目验收计划\n\n尚未验收。',encoding='utf-8')
 result=archive.check_report_locations(tmp_path)
 assert not result['passed'] and result['outside_acceptance']==['BAD_ACCEPTANCE_REPORT.md']
 dest=tmp_path/'docs/acceptance/platform';dest.mkdir(parents=True);report.rename(dest/report.name)
 assert archive.check_report_locations(tmp_path)['passed']

def test_current_workspace_has_no_acceptance_report_outside_archive():
 result=archive.check_report_locations(MODULE.parents[2])
 assert result['passed'], result['outside_acceptance']

def test_location_inventory_does_not_count_norm_or_index_as_reports(tmp_path):
 folder=tmp_path/'docs/acceptance';folder.mkdir(parents=True)
 (folder/'README.md').write_text('# 正式Markdown验收报告与唯一正文归档规范\n\nPASS／FAIL必须如实填写。',encoding='utf-8')
 (folder/'INDEX.md').write_text('# 正式验收报告统一索引\n\n历史通过、失败并存。',encoding='utf-8')
 (folder/'T_ACCEPTANCE_REPORT.md').write_text('# T验收报告\n\n日期：2026；结论：通过。',encoding='utf-8')
 result=archive.check_report_locations(tmp_path)
 assert result['acceptance_reports_found']==['docs/acceptance/T_ACCEPTANCE_REPORT.md']

@pytest.mark.parametrize('name',['T_ACCEPTANCE_REPORT.md','review.md'])
def test_location_guard_catches_english_acceptance_reports(tmp_path,name):
 (tmp_path/name).write_text('# T Acceptance Report\nDate: 2026-11-16\nResult: PASS\n',encoding='utf-8')
 result=archive.check_report_locations(tmp_path)
 assert not result['passed'] and result['outside_acceptance']==[name]

def test_location_guard_does_not_silently_ignore_unreadable_report_candidate(tmp_path):
 (tmp_path/'T_ACCEPTANCE_REPORT.md').write_bytes(b'\xff\xfe\x00')
 result=archive.check_report_locations(tmp_path)
 assert not result['passed']
 assert result['unreadable_report_candidates']==['T_ACCEPTANCE_REPORT.md']

def _taskdocs():
 sys.path.insert(0,str(MODULE.parent))
 import task_documents
 return task_documents

def test_task_document_version_view_restores_only_url_changes(tmp_path):
 path=tmp_path/'docs/acceptance/platform/task.md';path.parent.mkdir(parents=True)
 old=b'# Original\n[x](old.md)\n';text=old.decode();start=text.index('old.md');patch={'start':start,'end':start+6,'old_url':'old.md','new_url':'new.md'}
 current=old.replace(b'old.md',b'new.md');path.write_bytes(current)
 journal={'state':'COMMITTED','moves':[{'path':'task.md','destination':'docs/acceptance/platform/task.md','before_sha256':archive.sha256(old),'after_sha256':archive.sha256(current),'link_patches':[patch],'generated':False}],'edits':[]}
 assert _taskdocs().read_previous_bytes('task.md',tmp_path,journal)==old

def test_task_document_view_cannot_alias_business_database(tmp_path):
 journal={'state':'COMMITTED','moves':[{'path':'data/worker.sqlite3','destination':'docs/acceptance/platform/task.md','before_sha256':'0','after_sha256':'0','link_patches':[],'generated':False}],'edits':[]}
 with pytest.raises(ValueError):_taskdocs().read_previous_bytes('data/worker.sqlite3',tmp_path,journal)

def test_task_scope_preserves_non_report_files(tmp_path):
 (tmp_path/'README.md').write_text('# readme')
 (tmp_path/'AGENTS.md').write_text('# instructions')
 (tmp_path/'M3_API_CONTRACT.md').write_text('# API contract')
 (tmp_path/'M9_IMPLEMENTATION.md').write_text('# M9 implementation')
 retained=['README.md','AGENTS.md','M3_API_CONTRACT.md']
 result=_taskdocs().scope_violations(tmp_path,retained,paths=['README.md','AGENTS.md','M3_API_CONTRACT.md','M9_IMPLEMENTATION.md'])
 assert result==['M9_IMPLEMENTATION.md']

def test_task_scope_requires_classification_even_for_readme_or_license_names(tmp_path):
 paths=['new/README.md','new/AGENTS.md','new/SKILL.md','new/licenses/task.md','new/NOTICE_TASK.md']
 for rel in paths:
  path=tmp_path/rel;path.parent.mkdir(parents=True,exist_ok=True);path.write_text('# Task implementation')
 assert _taskdocs().scope_violations(tmp_path,[],paths=paths)==paths
