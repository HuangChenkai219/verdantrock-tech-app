"""Explicit selection lists reuse the existing one-code ACRA planner."""
from __future__ import annotations

from typing import Any,Literal
from pydantic import Field

from ..models import SafeModel
from .batch import BatchStore,BatchConfig,plan_batch,hash_task_scope


class BatchSelection(SafeModel):
    shard: str = Field(pattern=r'^(?:[A-Z]|Others)$')
    side: Literal['primary','secondary']
    code: str = Field(pattern=r'^\d{5}$')


def parse_selection(value: str | dict | BatchSelection) -> BatchSelection:
    try:
        if isinstance(value,str):
            shard,side,code=value.split(':')
            value=dict(shard=shard,side=side,code=code)
        return BatchSelection.model_validate(value)
    except (ValueError,TypeError):raise ValueError('invalid_selection') from None


def plan_selected(store: BatchStore,config: BatchConfig,*,selections: list,
                  max_tasks: int,request_budget: int,include_discovery: bool=False,
                  ssic_version: str | None=None) -> dict[str,Any]:
    """No Cartesian expansion or writes; disabled selections still need a budget.

    Historical catalog and schemas inform a preview. Every selected task must
    still check its own current metadata before initiating a real download.
    """
    chosen=[parse_selection(s) for s in selections]
    keys=[(s.shard,s.side,s.code) for s in chosen]
    if not chosen or len(keys)!=len(set(keys)):raise ValueError('duplicate_or_empty_selection')
    if not 1<=len(chosen)<=min(max_tasks,config.max_tasks):raise ValueError('task_limit')
    if not 1<=request_budget<=config.max_requests:raise ValueError('request_budget')
    tasks=[]
    for choice in chosen:
        one=plan_batch(store,config,shards=[choice.shard],codes=[choice.code],sides=[choice.side],
            max_tasks=1,request_budget=request_budget,ssic_version=ssic_version)
        task=one['tasks'][0]
        if task['status']=='disabled':task['execution_blockers'].append('dataset_disabled')
        if task['status']=='catalog_absent':task['execution_blockers'].append('dataset_not_in_latest_catalog')
        task['request_allocation']=dict(metadata=1,initiate=1,poll=config.max_polls_per_task,
            metadata_recheck=1,download_file=1,total=4+config.max_polls_per_task)
        tasks.append(task)
    pending=[t for t in tasks if t['status'] not in {'skip_unchanged','completed','partial'}]
    required=int(include_discovery)+sum(t['request_allocation']['total'] for t in pending)
    json_responses=int(include_discovery)+sum(3+t['maximum_polls'] for t in pending)
    file_bytes=sum(t['max_download_bytes'] for t in pending)
    return dict(network_requests=0,mode='dry_run',tasks=tasks,
        scope_hash=hash_task_scope(tasks,include_discovery=include_discovery),maximum_requests=request_budget,
        estimated_requests=required,within_budget=required<=request_budget,estimated_cost_usd='0',
        include_discovery=include_discovery,catalog_reused=not include_discovery,
        automatic_download=False,actual_authorization_created=False,batch_execution_ready=False,
        resources=dict(maximum_polls=sum(t['maximum_polls'] for t in pending),
            maximum_download_bytes=file_bytes,maximum_processed_records=sum(t['max_records'] for t in pending),
            maximum_json_response_bytes=json_responses*65536,
            maximum_response_body_bytes=file_bytes+json_responses*65536),
        all_country_shards_selected=False)
