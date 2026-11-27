"""Record observed D22-01 findings; never deploys or changes a binding."""
import json
from audit import ROOT,OUT,dump,sha

EXPECTED='0cdb46cd895f347fd6cf358071af8fe16d80e7fb4c5343012df61c0e5e3d1948'
CURRENT='893de9c328446f46d51b0b4e1b45d6b8475e35c895182eb7d883f55e2e25f061'
HOST='41d7cfe73b229bf4a9bcd82821f73e5656d503907dcf39d26ab2df51ded0ee8d'
artifacts=json.loads((OUT/'native-artifact-manifest.json').read_text('utf-8'))
assert len(artifacts)==38 and not any(r['sha256']==EXPECTED for r in artifacts)
dump('binding-verification.json',dict(
    evidence_origin='Sanitized transcription of actual read-only Medium tool result during D22-01; no secrets retained; not a new credential authentication',
    execution=dict(python='D:/Python/python.exe',rid=8192,scope='TOKEN_QUERY and current-user CryptUnprotectData only; no UAC, Token adjustment, Store or provision'),
    source='src/verdantrock_leads/management/owner_runtime.py',
    source_sha256='a1ec12d8e580c3ea4b94399f1b93eb53c0cb31c7f781488f8bd17df730374d21',
    method='AST-selected original _unprotect and current_windows_sid_sha256 definitions; sealed host read only; only booleans and public hashes printed',
    dpapi_decrypt_valid=True,sid_matches=True,workspace_matches=True,key_length_valid=True,
    host_sha256_before=HOST,host_sha256_after=HOST,stored_native_sha256=EXPECTED,
    selected_debug_sha256=CURRENT,checked_exe_paths=38,distinct_exe_hashes=36,matching_exe_paths=[],
    status='BLOCKED',reason='No checked existing EXE matches original host native pin; deployment and rebinding stopped'))
dump('system-python-probe.json',dict(
    evidence_origin='Actual earlier D22-01 read-only system Python token and distribution-metadata query; recorded without rerunning installation or startup',
    executable='D:/Python/python.exe',version='3.14.5',actual_process_rid=8192,
    no_uac_or_token_adjustment=True,backend_import_test='NOT RUN',
    missing_distributions=['fastapi','uvicorn','pydantic','SQLAlchemy','alembic','psutil','requests','pyarrow','PyYAML'],
    conclusion='Existing base Python alone is insufficient; a reviewed isolated copy of pinned runtime dependency closure would be required'))
dump('runtime-plan.json',dict(status='BLOCKED',implemented=False,
    proposed_directory='D:/Thoma/VerdantRock-D22-Trusted',directory_created=False,
    parent_evidence='windows-and-toolchain.json',parent_label='No explicit Low label observed; implicit Medium is not proof of effective write protection',
    intended_toolchain='Existing Python 3.14.5 and reviewed byte-identical existing dependency/native closure; no new packages or rebuild yet',
    dependency_versions='windows-and-toolchain.json',
    original_workspace=str(ROOT/'data/test_tmp/d1_3_d5cf0d0c-4bb4-455c-86b0-9f0fb1542bc1'),
    deployment_steps_after_approval=[
        'Resolve exact EXE pin without creating a new identity or workspace',
        'Recheck parent/child DACL, owner, MIC, reparse points, Low write access and exact normal-user process before trusting runtime',
        'CreateNew byte-write only reviewed runtime closure; do not copy source SACL or whole repository; record per-file source/destination/hash/version',
        'Keep original authority/database/DPAPI identity paths; original launcher ROOT-relative code cannot simply be copied and executed',
        'Review writable original data/host path as a residual trust boundary; do not claim a protected executable alone protects all identity data',
        'Use Worker/Management original contract; resolve session-write authorization separately before starting any original services',
        'Verify per-file MIC and actual child tokens, Low write denial and no elevation; stop if descriptors must change',
        'Then test original GUI, API health, restart and independent DEV_LOCAL under explicitly approved write bounds'],
    low_write_access_test='NOT RUN',runtime_closure_copy='NOT RUN',new_security_descriptors='NOT RUN',
    security_descriptor_change_requires_fresh_approval=True))
dump('binding-change-proposal.json',dict(approved=False,executed=False,
    preferred='Recover original byte-identical EXE with expected SHA256; do not guess from name/version',
    existing_host_sha256=HOST,original_native_sha256=EXPECTED,
    alternative_selected_debug_path='desktop/src-tauri/target/debug/verdantrock-desktop.exe',alternative_selected_debug_sha256=CURRENT,
    scope_if_separately_approved='Only native_exe_sha256 field in existing sealed host; retain original key, SID, workspace and version; no Owner enrollment, policy or business/source approvals',
    prerequisites=['Review and freeze chosen artifact and runtime source/dependency closure',
        'Recheck host hash, no concurrent launcher/services and current Owner/challenge state; any enrolled identity requires separate review',
        'Prepare fresh task-specific exclusive backup/pending/audit paths; never remove existing d22-fix records',
        'Synthetic atomic/failure/rollback tests; current-user normal Medium only; no admin',
        'Compare frozen input hashes immediately before atomic replacement and verify preserved fields without logging secrets'],
    old_script_not_to_run='scripts/d22_fix_rebind.py is a historical one-shot: its OLD_EXE currently does not match original stored pin and backups/audit are protected',
    impact='Changes trust pin, not proof of Owner credential verification; does not permit source collection or DB writes',
    rollback='Restore only exact original sealed envelope from exclusive approved backup if safe/no concurrent changes; verify original hash; old pin will reject newer EXE again. Never restore DB snapshots or erase consumption/UNKNOWN facts. Runtime deployment rollback only stops/removes approved new runtime after ensuring it owns no unique data; no rollback performed now.'))
dump('startup-write-surface.json',dict(status='BLOCKED',executed=False,items=[
    dict(path='scripts/d22_windows.py',function='main',effect='provision then manager(start); --prepare-only skips GUI but still provisions/starts; not a safe read-only diagnostic'),
    dict(path='scripts/d22_owner_host.py',function='provision / load_host',effect='Existing host enforces EXE pin; absent host creation must not be invoked here'),
    dict(path='scripts/d4_workspaces.py',function='start / refresh_session / mutation',effect='Writes Management challenges/sessions/audit, desktop-connection and workspace registry even when reusing startup'),
    dict(path='scripts/d4_workspaces.py',function='supervise / internal_child',effect='Worker may heartbeat/poll/update queues; cannot infer DB immutability from launching only'),
    dict(path='desktop/src-tauri/src/owner.rs',function='host',effect='Verifies actual EXE, SID and original workspace; preserves rejection on mismatch')],
    resolution='Before runtime startup, explicitly approve bounded original operational session/lifecycle writes or review a contract-preserving alternative. This task does not bypass session checks or approve writes.'))
matrix=[
('T01','普通 Explorer 双击启动','BLOCKED','NOT RUN','未创建可信运行目录；现有 EXE 与原绑定不符'),
('T02','CMD 启动链','BLOCKED','STATIC ONLY','原 batch 引号和根目录解析已核对；完整新链未执行'),
('T03','Python 进程完整性','CONDITIONAL','ACTUAL PREREQUISITE','系统 Python 只读进程实测 8192；D22 完整可信运行环境未建立'),
('T04','桌面 EXE 完整性','BLOCKED','STATIC LABEL ONLY','现有 debug 文件继承 Low；未启动 EXE，不能推称 Medium'),
('T05','原有安全检查','PASS','ACTUAL NEGATIVE + STATIC','8192 阈值不变；实际拒绝发生在 provision 前'),
('T06','Low 进程启动拒绝','PASS','ACTUAL NEGATIVE','实际 4096，exit 1，原错误保留'),
('T07','D22 数据库原始绑定','PASS','ACTUAL READ ONLY','D22 7库、DEV_LOCAL 6库只读核验，路径与摘要不变'),
('T08','DPAPI / SID 绑定','PASS','ACTUAL READ ONLY','当前用户可解密；SID/路径/密钥长度校验通过，不代表 Owner 凭据认证'),
('T09','Owner Host 绑定','BLOCKED','ACTUAL HASH COMPARISON','加密原件未变；38路径/36摘要未找到原生 pin 对应 EXE'),
('T10','后端 API 健康检查','BLOCKED','NOT RUN','不启动原管理器：其会写入原 Management，超出本轮原库不变边界'),
('T11','关闭后重新启动','BLOCKED','NOT RUN','完整新运行链未启动'),
('T12','DEV_LOCAL 独立启动','BLOCKED','STATIC/INTEGRITY ONLY','配置、代码及历史库不变；实际启动同样涉及原库会话/运行写入，未运行')]
dump('acceptance-matrix.json',[dict(id=i,item=n,status=s,execution=e,evidence=r) for i,n,s,e,r in matrix])
dump('failures-and-rechecks.json',dict(items=[
    dict(id='readonly-checks-01',result='FAIL',cause='Audit helper queried objects.type; real schema uses kind',production_defect=False,log='readonly-checks-01.txt'),
    dict(id='readonly-checks-02',result='PASS',change='Only new audit helper query corrected to objects.kind; original Low negative evidence reused unchanged',log='readonly-checks-02.txt')],
    expected_low_exit=dict(result='PASS',exit_code=1,reason='Expected safety refusal, not startup success',log='low-launch-first-attempt.txt')))
print(json.dumps(dict(acceptance_rows=len(matrix),counts={s:sum(r[2]==s for r in matrix) for s in ['PASS','CONDITIONAL','BLOCKED']})))
