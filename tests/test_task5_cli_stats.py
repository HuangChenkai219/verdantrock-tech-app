import json
import sqlite3
from pathlib import Path
import pytest
from test_task5_planner import setup,rule


def write_config(tmp_path,config,catalog,providers):
    import yaml
    dest=tmp_path/'config';dest.mkdir()
    for source in Path('config').glob('*.yaml'): (dest/source.name).write_bytes(source.read_bytes())
    (dest/'app.yaml').write_text(yaml.safe_dump(config.app.model_dump()),encoding='utf-8')
    (dest/'global_catalog.yaml').write_text(yaml.safe_dump(catalog.model_dump(mode='json'),allow_unicode=True),encoding='utf-8')
    (dest/'providers.yaml').write_text(yaml.safe_dump({k:v.model_dump(mode='json') for k,v in providers.providers.items()}),encoding='utf-8')
    return dest


def test_cli_countries_and_dry_run_leave_database_unchanged(tmp_path,capsys):
    from verdantrock_leads.cli import main
    c,config,p=setup(tmp_path);root=write_config(tmp_path,config,c,p)
    before=(tmp_path/'formal.sqlite3').read_bytes()
    assert main(['--config-dir',str(root),'global','countries'])==0
    assert len(json.loads(capsys.readouterr().out))==14
    assert main(['--config-dir',str(root),'global','dry-run','--country','SG','--city','Singapore','--industry','ready_mix_concrete_manufacturer','--provider','osm'])==0
    preview=json.loads(capsys.readouterr().out)
    assert preview['ready_count']==1
    assert (tmp_path/'formal.sqlite3').read_bytes()==before


def test_cli_rule_create_duplicate_report_and_dependency_delete(tmp_path,capsys):
    from verdantrock_leads.cli import main
    c,config,p=setup(tmp_path);root=write_config(tmp_path,config,c,p)
    r=rule(c); file=tmp_path/'rule.json';file.write_text(r.model_dump_json())
    assert main(['--config-dir',str(root),'global','rules','add','--input',str(file)])==0
    capsys.readouterr()
    # Repeated identical rule is idempotent, a changed quota is a conflict.
    r.max_records=80;file.write_text(r.model_dump_json())
    assert main(['--config-dir',str(root),'global','rules','add','--input',str(file)])==2
    assert 'conflict' in capsys.readouterr().out
    assert main(['--config-dir',str(root),'global','country','delete','--code','SG'])==2
    assert 'dependencies' in capsys.readouterr().out


def test_regional_stats_distinguish_facilities_and_company_entities(tmp_path):
    from verdantrock_leads.search_planning.statistics import regional_statistics
    c,config,p=setup(tmp_path)
    result=regional_statistics(config,p,'SG','Singapore')
    assert result['company_entities']==0
    assert result['confirmed_valid_customers']==0
    assert result['osm_facilities']['entity_count'] is None
    assert result['precision'] is None and result['recall'] is None


def test_cli_rejects_bad_config_without_echoing_content(tmp_path,capsys):
    from verdantrock_leads.cli import main
    c,config,p=setup(tmp_path);root=write_config(tmp_path,config,c,p)
    f=tmp_path/'secret_like_input.json';f.write_text(json.dumps({'password':'do-not-echo-secret'}))
    assert main(['--config-dir',str(root),'global','country','set','--input',str(f)])==2
    assert 'do-not-echo-secret' not in capsys.readouterr().out


def test_seed_import_does_not_duplicate_alias_city(tmp_path):
    from verdantrock_leads.search_planning.catalog import CatalogStore
    c,config,p=setup(tmp_path);store=CatalogStore(tmp_path/'catalog.yaml');store.save(c)
    item=c.area('Johor Bahru','MY').model_dump(mode='json');item['name']='新山'
    assert store.import_areas([item])==0
    assert len(store.load().areas)==len(c.areas)
