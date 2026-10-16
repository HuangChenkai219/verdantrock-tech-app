"""Versioned search configuration, distinct from industry classification rules."""
from __future__ import annotations
import calendar
from datetime import datetime,timezone,timedelta
import hashlib
import json
from pathlib import Path
import sqlite3
from typing import Literal
from uuid import uuid4
from pydantic import Field,model_validator
from .catalog import Catalog,Validated,normal,stable_id
from ..multi_source.config import ProviderConfig


def utc_now() -> datetime: return datetime.now(timezone.utc)
def parse_time(value: str | None) -> datetime | None:
    if not value:return None
    d=datetime.fromisoformat(value)
    if d.tzinfo is None: d=d.replace(tzinfo=timezone.utc)
    return d.astimezone(timezone.utc)


def next_due(frequency: str,started: datetime) -> datetime | None:
    if frequency=='manual':return None
    if frequency=='daily':return started+timedelta(days=1)
    if frequency=='weekly':return started+timedelta(days=7)
    month=started.month%12+1;year=started.year+(started.month==12)
    return started.replace(year=year,month=month,day=min(started.day,calendar.monthrange(year,month)[1]))


class SearchRule(Validated):
    id: str = ''
    country_id: str
    area_id: str
    industry_id: str
    keyword_group_id: str
    provider_id: str
    priority: int = Field(default=10,ge=0,le=100)
    enabled: bool = True
    search_frequency: Literal['daily','weekly','monthly','manual'] = 'manual'
    max_records: int = Field(default=100,ge=1,le=5000)
    max_requests: int = Field(default=1,ge=1,le=3)
    estimated_cost_limit: float = Field(default=0.032,ge=0,le=1)
    keywords: list[str] = Field(default_factory=list,max_length=20)
    last_run_at: str | None = None
    next_eligible_at: str | None = None
    rule_version: int = Field(default=1,ge=1)
    source_version: str | None = Field(default=None,pattern=r'^20[0-9]{2}-[0-9]{2}-[0-9]{2}\.[0-9]+$')

    @model_validator(mode='after')
    def generated_identity(self):
        if not self.id:object.__setattr__(self,'id',stable_id('rule',self.signature()))
        return self

    def signature(self) -> str:
        payload=[self.country_id,self.area_id,self.industry_id,self.keyword_group_id,self.provider_id,
                 sorted(set(normal(x) for x in self.keywords))]
        return hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()


def validate_rule(rule: SearchRule,catalog: Catalog,providers: ProviderConfig) -> None:
    country=catalog.country(rule.country_id); area=catalog.area(rule.area_id); industry=catalog.industry(rule.industry_id)
    if area.country_code!=country.code: raise ValueError('Rule country/area mismatch')
    if rule.keyword_group_id!=industry.keyword_group_id:raise ValueError('Invalid keyword group reference')
    if industry.countries and country.code not in industry.countries:raise ValueError('Industry country unavailable')
    if rule.provider_id not in providers.providers or rule.provider_id not in {'osm','overture','google_places'}:
        raise ValueError('Unsupported provider')
    if rule.keywords:
        reviewed={normal(x.text) for x in catalog.words(rule.industry_id,country.code,area.id)}
        if len(rule.keywords)>catalog.settings.max_keywords_per_rule or any(normal(x) not in reviewed for x in rule.keywords):
            raise ValueError('Keywords require catalog review and bounded selection')
    for value in (rule.last_run_at,rule.next_eligible_at):parse_time(value)


def readonly(path: Path):
    return sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro',uri=True,timeout=30)


class RuleStore:
    def __init__(self,path: Path,catalog: Catalog,providers: ProviderConfig):
        self.path=Path(path);self.catalog=catalog;self.providers=providers
    def require_migration(self) -> None:
        if not self.path.is_file():raise ValueError('Run init-db before editing or executing planning rules')
        with readonly(self.path) as con:
            if not con.execute("SELECT 1 FROM sqlite_master WHERE name='planning_executions'").fetchone():
                raise ValueError('Run init-db to apply planning migration')
    def list(self,include_disabled: bool=True) -> list[SearchRule]:
        if not self.path.exists():return []
        with readonly(self.path) as con:
            if not con.execute("SELECT 1 FROM sqlite_master WHERE name='planning_rules'").fetchone():return []
            rows=con.execute('SELECT configuration_json,last_run_at,next_eligible_at FROM planning_rules WHERE deleted=0 ORDER BY id').fetchall()
        result=[]
        for raw,last,next_at in rows:
            data=json.loads(raw);data.update(last_run_at=last,next_eligible_at=next_at)
            r=SearchRule(**data)
            if include_disabled or r.enabled:result.append(r)
        return result

    def get(self,identity: str) -> SearchRule:
        found=[r for r in self.list() if r.id==identity]
        if len(found)!=1:raise ValueError('Unknown rule')
        return found[0]

    def save(self,rule: SearchRule) -> str:
        self.require_migration()
        validate_rule(rule,self.catalog,self.providers)
        raw=rule.model_dump_json();now=utc_now().isoformat()
        with sqlite3.connect(self.path) as con:
            con.execute('BEGIN IMMEDIATE')
            old=con.execute('SELECT id,configuration_json,deleted FROM planning_rules WHERE signature=?',(rule.signature(),)).fetchone()
            if old:
                if old[0]==rule.id and old[1]==raw and not old[2]:return rule.id
                raise ValueError('duplicate rule or configuration conflict; modify existing rule')
            con.execute('INSERT INTO planning_rules(id,signature,country_id,area_id,industry_id,provider_id,configuration_json,enabled,rule_version,last_run_at,next_eligible_at,created_at,updated_at,deleted) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,0)',
                (rule.id,rule.signature(),rule.country_id,rule.area_id,rule.industry_id,rule.provider_id,raw,rule.enabled,rule.rule_version,rule.last_run_at,rule.next_eligible_at,now,now))
            con.execute('INSERT INTO planning_rule_history VALUES (?,?,?,?,?)',(str(uuid4()),rule.id,rule.rule_version,raw,now))
        return rule.id

    def update(self,identity: str,changes: dict) -> SearchRule:
        self.require_migration()
        if set(changes)&{'id','last_run_at','next_eligible_at','rule_version'}:raise ValueError('System-managed rule metadata')
        old=self.get(identity);data=old.model_dump();data.update(changes);data['rule_version']=old.rule_version+1
        new=SearchRule(**data);validate_rule(new,self.catalog,self.providers);now=utc_now().isoformat()
        with sqlite3.connect(self.path) as con:
            con.execute('BEGIN IMMEDIATE')
            current=con.execute('SELECT rule_version FROM planning_rules WHERE id=? AND deleted=0',(identity,)).fetchone()
            if not current or current[0]!=old.rule_version:raise ValueError('Rule concurrently changed')
            duplicate=con.execute('SELECT id FROM planning_rules WHERE signature=? AND id<>?',(new.signature(),identity)).fetchone()
            if duplicate:raise ValueError('duplicate rule conflict')
            con.execute('UPDATE planning_rules SET signature=?,country_id=?,area_id=?,industry_id=?,provider_id=?,configuration_json=?,enabled=?,rule_version=?,updated_at=? WHERE id=?',
                (new.signature(),new.country_id,new.area_id,new.industry_id,new.provider_id,new.model_dump_json(),new.enabled,new.rule_version,now,identity))
            con.execute('INSERT INTO planning_rule_history VALUES (?,?,?,?,?)',(str(uuid4()),identity,new.rule_version,new.model_dump_json(),now))
        return new

    def copy(self,identity: str,changes: dict) -> str:
        data=self.get(identity).model_dump();data.update(changes);data.update(id=str(uuid4()),rule_version=1,last_run_at=None,next_eligible_at=None)
        return self.save(SearchRule(**data))

    def delete(self,identity: str) -> None:
        self.require_migration()
        self.get(identity)
        with sqlite3.connect(self.path) as con:
            con.execute('BEGIN IMMEDIATE')
            rows=con.execute('SELECT configuration_json FROM planning_executions').fetchall()
            if any(identity in json.loads(x[0]).get('rule_ids',[]) for x in rows):raise ValueError('Rule execution history exists; disable instead')
            # Tombstone even never-run rules; IDs/config history remain recoverable.
            con.execute('UPDATE planning_rules SET deleted=1,enabled=0,updated_at=? WHERE id=?',(utc_now().isoformat(),identity))

    def dependencies(self,kind: str,identity: str) -> bool:
        if not self.path.exists():return False
        with readonly(self.path) as con:
            tables={r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if 'planning_rules' not in tables:return False
            column={'country':'country_id','area':'area_id','industry':'industry_id'}[kind]
            if con.execute(f'SELECT 1 FROM planning_rules WHERE {column}=? LIMIT 1',(identity,)).fetchone():return True
            for raw, in con.execute('SELECT configuration_json FROM planning_executions'):
                task=json.loads(raw)
                if kind=='area' and task['geographic_scope']['area_id']==identity:return True
                if kind=='country' and task['geographic_scope']['country_id']==identity:return True
                if kind=='industry' and identity in task['industry_scope']:return True
        return False


def generate_rules(catalog: Catalog,providers: ProviderConfig,countries: list[str],areas: list[str],industries: list[str],sources: list[str],*,limit: int=30,**options) -> list[SearchRule]:
    if len(countries)*len(areas)*len(industries)*len(sources)>limit:raise ValueError('Rule generation limit')
    selected={catalog.country(x).code for x in countries};result=[]
    for area_id in dict.fromkeys(areas):
        area=catalog.area(area_id)
        if area.country_code not in selected:raise ValueError('Rule selection country/area mismatch')
        for industry_id in dict.fromkeys(industries):
            industry=catalog.industry(industry_id)
            for provider in dict.fromkeys(sources):
                r=SearchRule(country_id=catalog.country(area.country_code).id,area_id=area.id,industry_id=industry.id,
                    keyword_group_id=industry.keyword_group_id,provider_id=provider,**options)
                validate_rule(r,catalog,providers);result.append(r)
    return result
