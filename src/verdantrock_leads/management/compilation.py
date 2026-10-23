"""Read-only compiler of saved M3.1 authority. No task/configuration database.

Each result is a detached value snapshot. Its content hash pins saved revisions,
parents, geography, source policy and provider query inputs. Publication uses this
same compiler; a preview never grants collection or a source licence.
"""
from collections import defaultdict

from pydantic import Field

from ..api.auth import ApiError
from ..b2b_sources.models import SafeModel
from ..b2b_sources.acra.version_binding import FixedSelection
from ..lead_collection.contracts import CollectionScope, PlanLimits, fingerprint, stable_id
from ..lead_collection.router import CAPABILITIES
from ..lead_collection.provider_protocol import ProviderQuery
from ..search_planning.catalog import normal, load_catalog
from ..search_planning.planner import legacy_completed
from ..search_planning.rules import RuleStore
from .contracts import ConfigRef, CONFIG_MODELS


class CompileRequest(SafeModel):
    configurations: list[ConfigRef] = Field(min_length=6,max_length=40)
    selection: FixedSelection | None = None
    limits: PlanLimits = Field(default_factory=PlanLimits)


class ConfigurationCompiler:
    def __init__(self, management, router):
        self.management,self.router=management,router

    def compile(self, body: CompileRequest, actor, *, con=None):
        if actor.role not in {'admin','researcher'}:raise ApiError('forbidden',403)
        if con is None:
            with self.management.connect() as connection:
                return self.compile(body,actor,con=connection)
        rows=[];kinds=defaultdict(list);identities=set()
        for ref in body.configurations:
            identity=str(ref.id)
            if identity in identities:raise ApiError('duplicate_configuration_reference',422)
            identities.add(identity)
            row=self.management.get(identity,con=con)
            if row['revision']!=ref.revision:raise ApiError('configuration_changed',409)
            kind=row['kind'].removeprefix('configuration:')
            if row['kind']!='configuration:'+kind or kind not in CONFIG_MODELS:raise ApiError('invalid_input',422)
            value=CONFIG_MODELS[kind].model_validate(row['value']).model_dump(mode='json')
            if not value['enabled']:raise ApiError('configuration_disabled',403)
            rows.append(dict(id=row['id'],revision=row['revision'],kind=row['kind'],value=value));kinds[kind].append(rows[-1])
        required={'country','region','industry','search_rule','provider','execution_policy'}
        if not required<=kinds.keys():raise ApiError('configuration_incomplete',422)
        for kind in required-{'region','provider'}:
            if len(kinds[kind])!=1:raise ApiError('duplicate_configuration_kind',422)
        country,industry,rule,policy=(kinds[k][0]['value'] for k in ('country','industry','search_rule','execution_policy'))
        code=country['code'];industry_key=industry['key']
        if code not in actor.countries:raise ApiError('scope_forbidden',403)
        for row in rows:
            value=row['value']
            if value.get('country_code',code)!=code:raise ApiError('configuration_scope',422)
        regions={r['value']['key']:r for r in kinds['region']}
        if len(regions)!=len(kinds['region']):raise ApiError('duplicate_configuration_natural_key',422)
        region_row=regions.get(rule['region']);region=region_row['value'] if region_row else None
        if not region or rule['industry']!=industry_key or policy['region']!=rule['region'] or policy['industry']!=industry_key:
            raise ApiError('configuration_scope',422)
        if policy['daily_runs']!=1:raise ApiError('unsupported_daily_frequency',422)
        parents=[];cursor=region_row;seen=set();rank={'province':0,'state':0,'city':1,'district':2}
        region_ids={r['id']:r for r in kinds['region']}
        while cursor:
            if cursor['id'] in seen:raise ApiError('invalid_parent',422)
            seen.add(cursor['id']);parent_id=cursor['value'].get('parent_id')
            if not parent_id:break
            parent=region_ids.get(parent_id)
            if not parent:raise ApiError('parent_configuration_reference_required',422)
            if rank[parent['value']['level']]>=rank[cursor['value']['level']]:raise ApiError('invalid_parent',422)
            child_box=cursor['value'].get('bbox');parent_box=parent['value'].get('bbox')
            if not child_box or not parent_box or not (parent_box[0]<=child_box[0]<child_box[2]<=parent_box[2] and parent_box[1]<=child_box[1]<child_box[3]<=parent_box[3]):
                raise ApiError('invalid_parent_bbox',422)
            parents.append(dict(id=parent['id'],revision=parent['revision'],key=parent['value']['key']));cursor=parent
        if seen!=set(region_ids):raise ApiError('unrelated_region_configuration',422)
        providers={r['value']['provider']:r['value'] for r in kinds['provider']}
        if len(providers)!=len(kinds['provider']):raise ApiError('duplicate_configuration_natural_key',422)
        if len(set(rule['providers']))!=len(rule['providers']) or not set(providers)<=set(rule['providers']):
            raise ApiError('provider_not_admitted',403)
        for provider in providers.values():
            if provider.get('region') not in {None,region['key']} or provider.get('industry') not in {None,industry_key}:
                raise ApiError('configuration_scope',422)
        keywords=[];languages=set()
        for row in kinds['keyword']:
            value=row['value']
            if value['industry']!=industry_key:raise ApiError('configuration_scope',422)
            if value['language'] in languages:raise ApiError('duplicate_keyword_language',422)
            languages.add(value['language'])
            def terms(values):
                cleaned=sorted(set(normal(x) for x in values))
                if any(not x for x in cleaned):raise ApiError('invalid_keyword',422)
                return cleaned
            keywords.append(dict(language=value['language'],terms=terms(value['terms']),exclusions=terms(value['exclusions'])))
        keywords.sort(key=lambda x:x['language']);rows.sort(key=lambda x:(x['kind'],x['id']))
        config_hash=fingerprint({r['id']:dict(revision=r['revision'],value=r['value']) for r in rows})
        acra_config=None
        if 'sg_acra' in providers:
            from ..b2b_sources.acra.config import load_acra
            acra_config=load_acra(self.router.directory)
        source_hash=fingerprint(dict(routing=self.router.config.model_dump(mode='json'),sources=self.router.providers.model_dump(mode='json'),
            registry=acra_config.model_dump(mode='json') if acra_config else None))
        trusted=self.router.config.regions.get(region['key'])
        geography_valid=bool(trusted and trusted.country_code==code and tuple(region.get('bbox') or ())==tuple(trusted.bbox) and industry_key in trusted.industries)
        scope=CollectionScope(country_code=code,region=region['key'],industries=[industry_key],providers=sorted(providers),
            purposes=sorted({p for v in providers.values() for p in v['purposes']}))
        router_snapshot=None;geography_hash=None;historical=[]
        if geography_valid:
            router_snapshot=self.router.plan(scope,limits=body.limits).model_dump(mode='json')
            catalog=load_catalog(self.router.directory);area=catalog.area(trusted.parent_area_id)
            geography_hash=fingerprint(area.model_dump(mode='json'))
            historical=legacy_completed(self.router.database,code,area.name)
        # Compare actual legacy authority references rather than closing a
        # migration gap merely because replacement files exist.
        catalog=load_catalog(self.router.directory)
        legacy_rules=RuleStore(self.router.database,catalog,self.router.providers).list()
        comparison=[]
        for old in legacy_rules:
            old_country=catalog.country(old.country_id).code
            if old_country!=code:continue
            comparison.append(dict(legacy_rule_id=old.id,legacy_rule_version=old.rule_version,
                country_code=old_country,area_id=old.area_id,industry=old.industry_id,provider=old.provider_id,
                current_rule_id=kinds['search_rule'][0]['id'],
                parent_area_matches=bool(trusted and old.area_id==trusted.parent_area_id),
                industry_provider_matches=old.industry_id==industry_key and old.provider_id in providers,
                scope_matches=False,task_equivalence_verified=False,
                scope_comparison='legacy_area_rule_requires_explicit_tile_comparison',
                automatically_migrated=False,execution_history_authority='legacy_read_only'))
        tasks=[]
        for name,provider in providers.items():
            route=self.router.config.providers.get(name);caps=set(CAPABILITIES.get(name,set()))
            blocked=[]
            if body.limits.max_requests>policy['requests_per_run']:blocked.append('configuration_request_limit')
            if body.limits.max_cost_usd*1000000>policy['budget_microusd']:blocked.append('configuration_cost_limit')
            if not geography_valid:blocked.append('geography_evidence_required')
            if not set(provider['purposes'])<=caps:blocked.append('capability_unavailable')
            if not route or not route.enabled:blocked.append('provider_disabled')
            if not route or not set(provider['purposes'])<=set(route.capabilities):blocked.append('source_capability_not_admitted')
            if not route or route.terms_review!='permitted':blocked.append('terms_review_required')
            previous=next((t for t in (router_snapshot or {}).get('tasks',[]) if t['provider']==name),None)
            if previous:blocked.extend(previous['blocked_reasons'])
            source=self.router.providers.providers.get(name)
            version=source.options.get('release') if source else None
            source_policy=dict(license=source.license_url if source else None,persistence=source.persistence if source else None,
                field_policy=self.router.providers.field_policies.get(name,{}),business_rights='independent_review_required')
            if name=='sg_acra':
                source_policy=dict(license=acra_config.license_name,license_url=acra_config.license_url,
                    rights=acra_config.rights.model_dump(mode='json'),ssic_rule_version=acra_config.ssic.rule_version)
                if any(getattr(acra_config.rights,k)!='permitted' for k in ('commercial_internal','b2b_prospecting','crm_storage','retention')):
                    blocked.append('registry_rights_denied')
                if body.selection is None:blocked.append('acra_selection_required')
                strategy='exact_ssic_registry_filter'
            else:
                strategy='multilingual_terms_with_exclusions_and_bbox'
                if not keywords:blocked.append('reviewed_keywords_required')
                if name=='overture' and not version:blocked.append('overture_release_required')
                blocked.append('prepared_only_no_execution_authority')
            query=dict(provider=name,country_code=code,region=region['key'],bbox=region.get('bbox'),industry=industry_key,
                industry_priority=industry['priority'],provider_priority=provider['priority'],purposes=sorted(provider['purposes']),
                queries=keywords if name!='sg_acra' else [],source_version=version,configuration_hash=config_hash,
                query_id=stable_id('compiled-provider-query',config_hash,source_hash,name),
                budget=body.limits.model_dump(mode='json'))
            # ACRA's protocol remains exact SSIC. Do not feed saved business
            # words into the registry download as a made-up text search.
            if name!='sg_acra' and keywords and region.get('bbox'):
                query=ProviderQuery.model_validate(query).model_dump(mode='json')
            tasks.append(dict(task_id=query['query_id'],provider=name,priority=[industry['priority'],provider['priority']],
                query_strategy=strategy,query=query,acra_selection=body.selection.model_dump(mode='json') if name=='sg_acra' and body.selection else None,
                capabilities=sorted(caps),route_capabilities=sorted(route.capabilities) if route else [],
                terms_review=route.terms_review if route else 'unknown',source_version=version,
                source_policy=source_policy,source_policy_hash=fingerprint(source_policy),
                blocked_reasons=sorted(set(blocked)),keyword_effect='registry_filter_only' if name=='sg_acra' else 'provider_input_filter'))
        tasks.sort(key=lambda t:(t['priority'],t['provider']))
        snapshot=dict(schema_version='configuration-compile.v1',configuration_hash=config_hash,source_configuration_hash=source_hash,
            geography_hash=geography_hash,configurations=rows,parent_references=parents,scope=scope.model_dump(mode='json'),
            policy=policy,limits=body.limits.model_dump(mode='json'),tasks=tasks,router_snapshot=router_snapshot,
            allowed_providers=sorted(rule['providers']),selected_providers=sorted(providers),
            legacy_dependencies=historical,network_requests=0,real_network_enabled=False,published=False,worker_started=False,
            legacy_migration=dict(configuration_authority='M3.1 /v1/configurations',compile_authority='/v1/experience/compile',
                publication_authority='/v1/publications',execution_authority='lead-worker.v1',
                legacy_write_commands='disabled_at_cli_boundary',legacy_preview='read_only_not_executable',
                automatic_migration=False,comparisons=comparison),
            blocked_reasons=sorted({reason for task in tasks for reason in task['blocked_reasons']}))
        digest=fingerprint(snapshot)
        return dict(snapshot,compile_hash=digest,compile_id=stable_id('configuration-compile',digest))
