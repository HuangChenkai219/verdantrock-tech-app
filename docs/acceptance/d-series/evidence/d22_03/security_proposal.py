"""Read exact security targets and freeze a proposal, without changing descriptors."""
import importlib.util,json
from pathlib import Path
from audit import ROOT,OUT,dump,sha
spec=importlib.util.spec_from_file_location('d22_windows_query',OUT.parent/'d22_01/inspect_windows.py');wm=importlib.util.module_from_spec(spec);spec.loader.exec_module(wm)
workspace=ROOT/'data/test_tmp/d1_3_d5cf0d0c-4bb4-455c-86b0-9f0fb1542bc1'
names=['owner-host.json','owner-session.dpapi','owner-bound','desktop-connection.json','settings.json','identities.json','d13-manifest.json',
       'd14b-employees.json','d4-run.json','d4-start.lock','d4-run.lock','d4-runs',
       'management.sqlite3','worker.sqlite3','leads.sqlite3','osm_leads.sqlite3','protocol.sqlite3','crm.sqlite3','material.sqlite3']
targets=[]
for p in [workspace,*[workspace/n for n in names]]:
    confidential=p.name in ['owner-host.json','owner-session.dpapi','desktop-connection.json']
    recursive_new=p.name=='d4-runs'
    old=wm.descriptor(p)
    targets.append(dict(path=str(p),original=old,original_sha256=sha(p) if p.is_file() else None,
        proposed_label='S:(ML;OICI;NW;;;ME)' if recursive_new else 'S:(ML;;NWNR;;;ME)' if confidential else 'S:(ML;;NW;;;ME)',
        dacl_change='NONE on existing original data; stop for new approval if required',
        missing_target_policy='Do not create during planning; runtime may create only previously approved session/control files in its authorized phase',
        approved=False,executed=False))
dump('security-change-proposal.json',dict(status='PROPOSED_NOT_APPROVED',executed=False,
    new_runtime_root='D:/Thoma/VerdantRock-D22-Trusted',
    new_runtime_dacl_template='D:P(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)(A;OICI;FA;;;<current Windows user matching original SID>)',
    new_runtime_label='S:(ML;OICI;NW;;;ME)',existing_data_targets=targets,
    no_project_or_dev_local_recursive_relabel=True,no_original_data_dacl_widening=True,
    constraints=['Proposed target root not created; actual inherited labels and DACL require later preflight',
        'Hold and verify original ancestor directory identities with existing parent-pinning pattern; never treat Low ancestors as immutable',
        'Verify file IDs with one consistent handle-based Windows representation; do not compare zero DirEntry file IDs',
        'Runtime profile and all actual additional sidecars/control files must be in approved exact manifest before activation'],
    rollback='Save original SDDL bytes/representation per existing target; restore only when current descriptor equals this task applied descriptor and all owned services are stopped; keep logs and DB facts'))
extra=[]
for rel in ['desktop/src-tauri/src/exports.rs','desktop/src-tauri/src/workspaces.rs']:
    p=ROOT/rel;extra.append(dict(path=rel,sha256=sha(p),purpose='Reuse existing parent handles/path checks; Release workspace IPC already denied'))
dump('source-evidence-additional.json',extra)
print(json.dumps(dict(exact_existing_or_absent_targets=len(targets),executed=False,new_runtime_created=False)))
