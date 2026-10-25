"""Explicit D18 offline composition in the existing persistent dev authority.

No HTTP client, approval issuer or alternate Worker is introduced here.
"""
from pathlib import Path
import json

ROOT=Path(__file__).resolve().parents[1]


def compose(directory):
    directory=Path(directory).resolve()
    marker=json.loads((directory/'d13-manifest.json').read_text(encoding='utf-8'))
    if (marker.get('d18_mode')!='collection_control_offline' or marker.get('directory')!=str(directory)
            or marker.get('real_network_enabled') is not False or marker.get('control_writes') is not True):
        raise ValueError('d18_offline_workspace_required')
    from d4_workspaces import safe_path
    safe_path(directory)
    from d14c_environment import compose as original_offline_composition
    from verdantrock_leads.management.service import ManagementService
    from verdantrock_leads.worker.autonomy import CollectionControlService
    worker=original_offline_composition(directory)
    management=ManagementService(directory/'management.sqlite3',isolated_root=directory)
    CollectionControlService(worker,management,config_dir=ROOT/'config',fixture_step_delay_seconds=2)
    return worker


def seed_configuration(management,actor):
    """Small explicit configuration sample, never an authoritative geo directory."""
    from verdantrock_leads.management.contracts import ConfigurationWrite
    existing=[]
    for kind in ('country','industry','region','keyword'):
        for offset in range(0,1000,100):
            page=management.list('configuration:'+kind,limit=100,offset=offset)
            existing.extend(page['items'])
            if page['next_offset'] is None:break
        else:raise ValueError('configuration_directory_incomplete')
    def add(kind,value):
        return management.configuration(actor,'d18-config-'+kind+'-'+str(len(existing)),[ConfigurationWrite(kind=kind,value=value)])
    if not any(r['kind']=='configuration:country' and r['value']['code']=='MY' for r in existing):
        row=add('country',dict(code='MY',name='Malaysia · D18隔离配置'));existing.append(row)
    ids=[]
    for code,name in [('SG','新加坡'),('MY','马来西亚')]:
        parent=add('region',dict(country_code=code,key='d18_'+code.lower()+'_parent',name=name+' · 隔离地区配置（非权威目录）',level='state' if code=='MY' else 'district'));existing.append(parent);ids.append(parent['id'])
        city=add('region',dict(country_code=code,key='d18_'+code.lower()+'_city',name=name+' · 隔离下级城市配置',level='city',parent_id=parent['id']));existing.append(city);ids.append(city['id'])
        for language,terms,exclusions in [('en',['ready mix concrete'],['consulting']),('zh-CN',['预拌混凝土'],['咨询'])]:
            row=add('keyword',dict(country_code=code,industry='ready_mix_concrete_manufacturer',language=language,terms=terms,exclusions=exclusions));existing.append(row);ids.append(row['id'])
    return ids
