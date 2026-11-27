"""Semantic evidence index: states both proof and limits; no business effects."""
from pathlib import Path
from audit import ROOT, OUT, dump, sha

if __name__=='__main__':
    meanings={
        'baseline.json':('Task-start hashes and Git/protection context','Does not grant authority'),
        'owner-selection.json':('Exact human selection of the zero-network isolated preparation scope','Not native Owner proof or execution/production approval'),
        'database-audit.json':('298 actual SQLite paths, schema/count/metadata/receipt and immutable read checks','Not 298 active authorities, not production admission'),
        'workspace-audit.json':('Safe settings/manifests, current DEV_LOCAL pointer, Owner-host file presence','Does not decrypt or validate a trusted host; suffix test directories are not asserted valid workspaces'),
        'runtime-snapshot.json':('No native process observed; actual artifact hashes; TCP observation BLOCKED','No HTTP health, SID/EXE trust or current native database read proof'),
        'csv-file-audit.json':('Expected registered file identity and 16 checked CSV candidate paths','Absence in this bounded workspace search is not a full-machine absence claim'),
        'csv-pending-verification.json':('Original payload/projection hashes, current existing validator accepts 3 retained user-provided rows and unexpired retention','No full original CSV hash check, no new data acquisition, no current legal/human approval'),
        'target-identity-review.json':('Exact original D22 three-database bindings; original-vs-copy path evidence','No Store activation, identity rewrite, or production target selection'),
        'owner-state.json':('Zero actual Owner/policy/decision records in inspected existing Management databases','Does not deny the existence of the human company owner or identities on other machines'),
        'code-and-history-index.json':('Actual source/function line locations and document/evidence hashes','Source availability is not runtime or external service success'),
        'lri01-inheritance.json':('All 48 LRI-01 source changes still match their delivered hashes','Does not repeat LRI-01 test counts as new LRI-02 results'),
        'test-results.json':('31 unique current-task contracts: 29 fixtures, 2 retained-real temporary-target replays','No real Owner, new provider request or formal write acceptance'),
        'first-attempts.json':('Initial stalls/failures and independent follow-ups','Initial failed or incomplete attempts are not counted as PASS'),
        'command-results.json':('Recorded local audit/validator/test command output hashes and exit codes','Not authorization to rerun mutation-capable application commands'),
        'gate-results.json':('Final original project Render and no-Render gate results','Coverage is bookkeeping, not business authorization'),
        'reviewed-registration.json':('Exact existing feature/document associations reviewed','No business feature, native or production status promotion'),
        'gap-matrix.json':('Existing LRI-F03/F05/F06 and runtime-observation limits remain explicit','Not a second official issue ledger or historical status rewrite'),
        'final-integrity.json':('Final original source/DB/history/protection/Git comparisons','Does not prove external data rights or real/native execution')}
    records=[]
    for name,(proves,limits) in meanings.items():
        path=OUT/name
        if not path.is_file():raise FileNotFoundError(name)
        records.append(dict(path=path.relative_to(ROOT).as_posix(),sha256=sha(path),proves=proves,cannot_prove=limits))
    dump('evidence-index.json',dict(task='LRI-02',evidence=records,raw_logs_and_XML='delivery-manifest.json contains all other artifact paths and hashes',overall_status='BLOCKED',next_task_started=False))
    print(len(records))
