"""Create a NEW D6 workspace; never adopt or mutate an existing one.

The explicit synthetic map/website permission is a technical fixture, not a
production source grant. No existing ACRA candidate is qualified or promoted.
"""
from datetime import datetime,timedelta,timezone
from pathlib import Path
import json
import sys
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts')]


def prepare():
    from d4_workspaces import create,workspace_path,validate_workspace,atomic_json
    from d6_environment import initialize,compose
    from verdantrock_leads.management.service import ManagementService
    from verdantrock_leads.lead_collection.bridges import session_at
    from verdantrock_leads.lead_collection.contracts import stable_id
    from verdantrock_leads.lead_collection.overture_bridge import OvertureMapPermission
    from verdantrock_leads.b2b_sources.models import RightsGrant
    from verdantrock_leads.models import Company,BusinessLocation,SourceRecord
    from verdantrock_leads.enrichment.models import WebsitePermission
    result=create('D6 offline integration · synthetic only',str(uuid4()))
    directory=workspace_path(result['id'] if 'id' in result else result['workspace_id'])
    manifest=json.loads((directory/'d13-manifest.json').read_text());manifest['d6_mode']='offline_compiled';atomic_json(directory/'d13-manifest.json',manifest)
    management=ManagementService(directory/'management.sqlite3',isolated_root=directory)
    sessions=json.loads((directory/'dev-sessions.json').read_text());actor=management.authenticate(sessions['tokens']['admin'])
    initialize(directory,management,actor)
    worker=compose(directory)
    for source in ('osm','overture'):
        worker.set_source_policy(source,approved=True,license_version=worker.provider_registry.adapter.permission_version)
    now=datetime.now(timezone.utc);version='d6-synthetic-v1';source_id='d6-field-fixture'
    with session_at(directory/'leads.sqlite3',write=True) as session:
        company=Company(company_name='SYNTHETIC D6 CONCRETE · NOT A REAL COMPANY',normalized_name='synthetic d6 concrete',country_code='SG',updated_at=now)
        session.add(company);session.flush()
        location=BusinessLocation(company_id=company.internal_id,address='SYNTHETIC ISOLATED ADDRESS',latitude=1.35,longitude=103.8)
        session.add(location);session.flush()
        session.add(SourceRecord(company_id=company.internal_id,location_id=location.id,source_provider='overture',source_record_id=source_id,
            source_version=version,source_license='CDLA-Permissive-2.0',source_url='https://synthetic.invalid/d6/source',
            source_metadata_json=json.dumps([{'property':'','license':'CDLA-Permissive-2.0','dataset':'D6 synthetic fixture'}]),
            dedupe_reason='no corroborated duplicate',extracted_at=now))
        website=WebsitePermission(company_id=company.internal_id,website_url='https://synthetic.invalid/',discovery_provider='manual',
            identity_status='human_confirmed',access_status='permitted',storage_status='permitted',actor=actor.employee_id,
            rights_basis='D6 synthetic first-party fixture; no real source, sales or external collection permission')
        session.add(website);session.flush();company_id=company.internal_id;website_id=website.id;basis=website.rights_basis
    grant=RightsGrant(provider_id='overture',product_id='places',dataset_id=version,
        contract_reference='D6 synthetic technical fixture only, no real source authorization',license_url='https://cdla.dev/permissive-2-0/',
        countries=['SG'],identity_kinds=['place'],fields=['company_name','address'],commercial_internal='permitted',b2b_prospecting='permitted',
        crm_storage='permitted',retention='permitted',csv_export='denied',reviewer='D6 isolated fixture setup',reviewed_at=now-timedelta(seconds=1),expires_at=now+timedelta(days=1))
    permission=OvertureMapPermission(source_version=version,grant=grant,map_api='permitted',map_display='permitted',geometry='permitted',synthetic=True)
    settings=json.loads((directory/'settings.json').read_text());settings.update(review_writes=True,overture_map_permission=permission.model_dump(mode='json'));atomic_json(directory/'settings.json',settings)
    field=dict(lead_id=stable_id('map_place','overture',source_id),company_id=company_id,website_id=website_id,rights_basis=basis,
        website='https://synthetic.invalid/contact',synthetic=True,production_authorized=False)
    atomic_json(directory/'d6-field-fixture.json',field)
    for role in ('researcher','admin','admin2','readonly','sales'):
        target=directory.parent/(directory.name+'_d6_'+role);target.mkdir()
        config=json.loads((directory/'desktop-connection.json').read_text());config.update(token=sessions['tokens'][role],expires_at=sessions['expires_at'])
        atomic_json(target/'desktop-connection.json',config)
    validate_workspace(directory)
    evidence=dict(workspace_id=directory.name[5:],directory=str(directory),synthetic=True,real_network_enabled=False,
        fields=field,source_policy='fixed synthetic adapters only; approvals still required')
    target=ROOT/'desktop/evidence/d6/workspace.json'
    with target.open('x',encoding='utf-8') as out:json.dump(evidence,out,ensure_ascii=False,indent=2)
    return evidence

def refresh_roles():
    """New fixture logins only; never extend or rewrite an expired session."""
    import secrets
    from d4_workspaces import workspace_path,read_json,atomic_json
    from verdantrock_leads.management.service import ManagementService
    from verdantrock_leads.management.identity import FixtureIdentityAdapter,VerifiedIdentity
    evidence=read_json(ROOT/'desktop/evidence/d6/workspace.json')
    directory=workspace_path(evidence['workspace_id'])
    manifest=read_json(directory/'d13-manifest.json')
    if manifest.get('d6_mode')!='offline_compiled' or manifest.get('directory')!=str(directory):raise ValueError('d6_workspace_required')
    management=ManagementService(directory/'management.sqlite3',isolated_root=directory)
    employees=read_json(directory/'d14b-employees.json');expiries=[]
    for role in ('researcher','admin','admin2','readonly','sales'):
        row=management.get(employees[role]);value=row['value']
        if (row['kind']!='employee' or value['role']!=('admin' if role=='admin2' else role) or not value['enabled']
                or value['subject']!=directory.name+'-'+role or value['issuer']!=FixtureIdentityAdapter.issuer
                or value['countries']!=['SG','MY']):raise ValueError('fixture_identity_mismatch')
        adapter=FixtureIdentityAdapter();challenge=management.challenge();code=secrets.token_urlsafe(48)
        adapter.register(code,VerifiedIdentity(adapter.issuer,value['subject']))
        session=management.login(challenge['state'],code,adapter)
        target=directory.parent/(directory.name+'_d6_'+role)/'desktop-connection.json'
        config=read_json(target);config.update(token=session['access_token'],expires_at=session['expires_at']);atomic_json(target,config)
        expiries.append(session['expires_at'])
    return dict(workspace_id=directory.name[5:],new_challenge_logins=5,old_credentials_unchanged=True,expires_at=min(expiries))

if __name__=='__main__':print(json.dumps(refresh_roles() if '--refresh-roles' in sys.argv else prepare(),ensure_ascii=False))
