"""Owner-issued standing execution rights and Worker-derived ACRA batches."""
from datetime import datetime, timedelta, timezone
import json
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from ..api.auth import ApiError
from ..b2b_sources.acra.collection_plan import IndustryQuery, exact_queries
from ..b2b_sources.acra.rights_revisions import RightsError
from ..b2b_sources.models import SafeModel
from ..lead_collection.contracts import fingerprint
from .collection_live import (
    PLAN_KIND, REQUESTS_PER_CHILD, STANDING_QUEUE, _protect_decisions, _verified_decision, collection_terms, draft_batch, policy,
    standing_datasets,
)
from .contracts import WorkerError

GRANT_KIND = 'acra_standing_execution_revision'
GRANT_ACTION = 'acra_standing_execution_review'
CONFIG_KIND = 'acra_standing_schedule_revision'
CONFIG_ACTION = 'acra_standing_schedule_configuration'
DERIVE_ACTION = 'acra_standing_worker_dispatch'
QUEUE_MARGIN_DAYS = 2


class StandingScope(SafeModel):
    shards: list[str] = Field(min_length=1, max_length=27)
    manual: bool = True
    automatic: bool = True
    max_records: int = Field(default=20, ge=1, le=20)
    daily_requests: int = Field(default=30, ge=12, le=30, strict=True)
    max_daily_slots: int = Field(default=1, ge=1, le=4, strict=True)
    max_cost_microusd: Literal[0] = 0
    metadata_retries: Literal[1] = 1
    validity_days: int = Field(default=30, ge=1, le=90, strict=True)
    queries: dict[str,list[IndustryQuery]] = Field(default_factory=dict, exclude_if=lambda value:not value)

    @model_validator(mode='after')
    def exact_scope(self):
        supported={row.shard for row in standing_datasets()}
        if not (self.manual or self.automatic) or len(set(self.shards))!=len(self.shards) or set(self.shards)-supported:
            raise ValueError('authorization_scope')
        if set(self.queries)-set(self.shards) or any(not choices or len(choices)>20
                or len({query.key for query in choices})!=len(choices) for choices in self.queries.values()):
            raise ValueError('authorization_scope')
        return self

    def allows(self, shard, query):
        return shard in self.shards and any(item.key==query.key for item in self.queries.get(shard,[IndustryQuery()]))


def _latest(con, registry, kind, action):
    row=con.execute('SELECT natural_key FROM objects WHERE kind=? ORDER BY rowid DESC LIMIT 1',(kind,)).fetchone()
    return _verified_decision(con,registry.management,kind,row[0],action) if row else (None,None)


def _write(registry, actor, operation, kind, action, payload, verify_owner, prepare):
    def work(con,_):
        registry._verified(con,actor,verify_owner)
        value=prepare(con)
        # _command fingerprints its input, so persist the same immutable intent.
        if value!=payload:
            raise ApiError('operation_conflict',409)
        _protect_decisions(con)
        row=registry.management._insert(con,kind,actor.employee_id,value,operation)
        return {'id':row['id'],**value}
    return registry.management._command(actor,operation,None,action,None,payload,work,admin=True)


def review(registry, actor, operation, scope, *, verify_owner, revoked=False):
    now=registry.clock()
    selected={row.shard:row for row in standing_datasets()}
    if not revoked and (scope is None or policy(registry)!=scope.daily_requests):
        raise WorkerError('request_budget')
    rights={}
    until=now+timedelta(days=scope.validity_days) if scope else now
    if scope and not revoked:
        for shard in scope.shards:
            item=registry.for_dataset(selected[shard]).require()
            if item.terms!=collection_terms() or any(not item.permits(query)
                    for query in scope.queries.get(shard,[IndustryQuery()])):
                raise WorkerError('source_rights')
            until=min(until,item.rights.grant.expires_at,item.terms.source_content_until or until)
            rights[selected[shard].dataset_id]=item.revision_id
    payload=dict(revision=operation,binding=registry.binding,rights=rights,revoked=revoked,
                 issued_at=now.isoformat(),valid_until=until.isoformat(),
                 scope=scope.model_dump(mode='json') if scope else None)
    return _write(registry,actor,operation,GRANT_KIND,GRANT_ACTION,payload,verify_owner,lambda con:payload)


def standing(registry, *, con=None, active=True):
    if con is None:
        with registry.management.connect() as db:
            return standing(registry,con=db,active=active)
    value,owner=_latest(con,registry,GRANT_KIND,GRANT_ACTION)
    if not value and active:
        raise WorkerError('authorization_missing')
    if active:
        try:
            employee=registry.management.get(owner,con=con)
        except ApiError:
            raise WorkerError('authorization_revoked') from None
        if (value['revoked'] or value['binding']!=registry.binding or employee['kind']!='employee'
                or not employee['value']['enabled'] or employee['value']['role']!='admin'
                or 'SG' not in employee['value']['countries']):
            raise WorkerError('authorization_revoked')
        if not datetime.fromisoformat(value['issued_at'])<=registry.clock()<datetime.fromisoformat(value['valid_until']):
            raise WorkerError('authorization_expired')
        if policy(registry,con=con)!=value['scope']['daily_requests']:
            raise WorkerError('request_budget')
    return value,owner


def configure(registry,actor,operation,settings,*,verify_owner):
    grant,_=standing(registry,active=settings.enabled)
    if settings.enabled:
        scope=StandingScope.model_validate(grant['scope'])
        if (not scope.automatic or len(getattr(settings,'schedule_times',(settings.local_time,)))>scope.max_daily_slots
                or any(not scope.allows(shard,item) for shard in settings.shards for item in settings.industry_queries)):
            raise WorkerError('authorization_scope')
    payload=dict(settings=settings.model_dump(mode='json'),revision=operation,
                 activated_at=registry.clock().isoformat(),grant_revision=grant['revision'] if grant else None)
    return _write(registry,actor,operation,CONFIG_KIND,CONFIG_ACTION,payload,verify_owner,lambda con:payload)


def configuration(registry,*,con=None):
    if con is None:
        with registry.management.connect() as db:
            return configuration(registry,con=db)
    return _latest(con,registry,CONFIG_KIND,CONFIG_ACTION)[0]


def verify_delegation(registry,con,draft,child=None):
    grant,owner=standing(registry,con=con)
    decisions=draft['delegation']
    if grant['revision']!=decisions['revision'] or decisions['trigger'] not in {'manual','schedule'}:
        raise WorkerError('authorization_revoked')
    if not grant['scope']['manual' if decisions['trigger']=='manual' else 'automatic']:
        raise WorkerError('authorization_scope')
    if child:
        selected=child['selection']
        scope=StandingScope.model_validate(grant['scope'])
        query=IndustryQuery(code=selected['code'],side=selected['side'])
        if (selected['maximum_records']>grant['scope']['max_records']
                or not scope.allows(selected['dataset']['shard'],query)
                or grant['rights'].get(selected['dataset']['dataset_id'])!=child['rights_revision']):
            raise WorkerError('source_rights')
    return owner


def derive_batch(registry,seal,batch_id:UUID,shards,*,records,used,mode:Literal['manual','schedule'],
                 schedule_revision=None,query=None,queries=None):
    grant,owner=standing(registry)
    scope=StandingScope.model_validate(grant['scope'])
    selection=exact_queries(query,queries)
    if (not grant['scope']['manual' if mode=='manual' else 'automatic']
            or not 1<=records<=grant['scope']['max_records']):
        raise WorkerError('authorization_scope')
    selected={row.shard:row for row in standing_datasets()}
    admitted={item.key:[] for item in selection}
    excluded={}
    for shard in dict.fromkeys(shards):
        row=selected.get(shard)
        revision=grant['rights'].get(row.dataset_id) if row else None
        authorized=[item for item in selection if scope.allows(shard,item)]
        if not revision or not authorized:
            excluded[shard]='authorization_scope'
            continue
        try:
            rights=registry.for_dataset(row).require(revision)
        except RightsError:
            excluded[shard]='source_rights'
            continue
        for item in selection:
            entry=shard if len(selection)==1 else '/'.join((shard,*item.key))
            if item not in authorized:
                excluded[entry]='authorization_scope'
            elif not rights.permits(item):
                excluded[entry]='source_rights'
            else:
                admitted[item.key].append(row)
    groups=[(item,admitted[item.key]) for item in selection if admitted[item.key]]
    if not groups:
        return None,excluded
    draft=draft_batch(registry,seal,maximum_records=records,
                      requests_already_reserved=used,standing_batch_id=batch_id,trigger=mode,query_groups=groups)
    children_per_day=scope.daily_requests//REQUESTS_PER_CHILD
    minimum_days=(len(draft['children'])+children_per_day-1)//children_per_day
    budget_window=timedelta(days=minimum_days+QUEUE_MARGIN_DAYS)
    draft['valid_until']=min(datetime.fromisoformat(draft['issued_at'])+budget_window,
                             datetime.fromisoformat(grant['valid_until'])).isoformat()
    draft['delegation']=dict(revision=grant['revision'],trigger=mode,schedule_revision=schedule_revision,
                             queue=STANDING_QUEUE)
    draft['excluded']=excluded
    identity=str(batch_id)
    authority=registry.binding['worker_authority']
    with registry.management.connect(True) as con:
        prior=con.execute('SELECT 1 FROM objects WHERE kind=? AND natural_key=?',(PLAN_KIND,identity)).fetchone()
        if prior:
            return None,{'batch':'duplicate_occurrence'}
        if verify_delegation(registry,con,draft)!=owner:
            raise WorkerError('authorization_scope')
        for child in draft['children']:
            verify_delegation(registry,con,draft,child)
        if mode=='schedule':
            from .acra_automation_schedule import AcraAutomationSchedule

            config=configuration(registry,con=con)
            if not config or config['revision']!=schedule_revision or config['grant_revision']!=grant['revision']:
                raise WorkerError('plan_paused')
            settings=AcraAutomationSchedule.model_validate(config['settings'])
            if (not settings.enabled or selection!=settings.industry_queries
                    or any(child['selection']['dataset']['shard'] not in settings.shards for child in draft['children'])):
                raise WorkerError('plan_paused')
        _protect_decisions(con)
        row=registry.management._insert(con,PLAN_KIND,authority,draft,identity)
        result={'id':row['id'],**draft}
        digest=fingerprint(dict(action=DERIVE_ACTION,payload=draft,target=None,revision=None))
        con.execute('INSERT INTO commands VALUES(?,?,?,?)',(authority,identity,digest,json.dumps(result)))
        registry.management._audit(con,authority,row['id'],DERIVE_ACTION,detail={'standing_revision':grant['revision'],'trigger':mode})
    return draft,excluded
