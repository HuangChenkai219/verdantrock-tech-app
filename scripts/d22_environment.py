"""Optional Windows-local Owner composition in the EXISTING D18 workspace."""
from pathlib import Path
import hashlib

ROOT=Path(__file__).resolve().parents[1]
POLICY=ROOT/'docs/d22/GOVERNANCE_POLICY.md'


def code_sha():
    files=['management/owner_runtime.py','management/owner_business.py','management/publication.py',
        'management/service.py','management/standing.py','management/standing_contracts.py',
        'lead_collection/owner_csv.py','lead_collection/business_ingress.py','lead_collection/acra_csv.py',
        'worker/owner_csv_provider.py','worker/service.py','worker/contracts.py','worker/runtime.py',
        'api/owner_routes.py']
    h=hashlib.sha256()
    for name in files:
        h.update(name.encode());h.update((ROOT/'src/verdantrock_leads'/name).read_bytes())
    h.update((ROOT/'scripts/d22_owner_host.py').read_bytes())
    h.update((ROOT/'scripts/d22_environment.py').read_bytes())
    h.update((ROOT/'scripts/d1_3_desktop.py').read_bytes())
    h.update((ROOT/'scripts/d4_workspaces.py').read_bytes())
    return h.hexdigest()


def compose_owner(directory,management=None):
    """No owner-host file => locked/unconfigured. Never create identity/authority."""
    directory=Path(directory).resolve()
    from verdantrock_leads.legacy_archive import is_d22_archive
    if is_d22_archive(directory):return None
    if not (directory/'owner-host.json').exists():return None
    from d22_owner_host import validate_workspace
    validate_workspace(directory)
    from verdantrock_leads.management.owner_runtime import load_host_binding,OwnerRuntime
    from verdantrock_leads.management.owner_business import OwnerBusiness
    from verdantrock_leads.management.service import ManagementService
    management=management or ManagementService(directory/'management.sqlite3',isolated_root=directory)
    business=OwnerBusiness(management,config_dir=ROOT/'config')
    runtime=OwnerRuntime(management,load_host_binding(directory),business,
        policy_document_sha256=hashlib.sha256(POLICY.read_bytes()).hexdigest(),code_sha256=code_sha(),
        local_identity_enabled=False)
    business.runtime=runtime
    return runtime
