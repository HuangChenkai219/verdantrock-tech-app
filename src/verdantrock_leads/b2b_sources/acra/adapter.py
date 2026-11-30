"""Official APIs, metadata-resolved field keys, safe DTO projection and paging."""
from datetime import date, datetime, timezone
import json
import re
from ..models import FieldFact, RightsGrant
from ...cleaning import normalize_name
from .config import ACRAConfig, Dataset
from .models import ACRAEnterprise, DatasetSchema
from .errors import safe_diagnostics

# These are documented display labels, NOT guessed datastore column identifiers.
LABELS={'uen':'Uen','company_name':'Entity Name','entity_type':'Entity Type Description',
    'registration_status':'Entity Status Description','incorporation_date':'Registration Incorporation Date',
    'primary_ssic_code':'Primary Ssic Code','primary_ssic_description':'Primary Ssic Description',
    'secondary_ssic_code':'Secondary Ssic Code','secondary_ssic_description':'Secondary Ssic Description'}
REQUIRED={'uen','company_name','entity_type','registration_status','primary_ssic_code','secondary_ssic_code'}
ERRORS={'worker_execution_required','authorization_required','request_limit','time_limit','response_limit','network_error','api_quota',
    'api_access_denied','api_http_error','response_format','schema_changed','filter_unverified','dataset_scope','record_limit',
    'identity_ambiguous','identity_unverified','datastore_rejected'}


class ACRAError(Exception):
    def __init__(self,code: str,*,diagnostics: dict | None=None):
        self.code=code if code in ERRORS else 'response_format'
        self._diagnostics=safe_diagnostics(diagnostics) if diagnostics is not None else None
        super().__init__(self.code)

    @property
    def diagnostics(self) -> dict | None:
        """Fresh allowlisted projection at every output boundary."""
        return safe_diagnostics(self._diagnostics) if self._diagnostics is not None else None


def _label(value: str) -> str:
    return re.sub(r'[^a-z0-9]','',value.casefold())


def normalize_entity_name(value: str) -> str:
    """Registry-specific Unicode and Singapore suffix handling; preserve raw name."""
    import unicodedata
    parts=normalize_name(unicodedata.normalize('NFKC',value)).split()
    while parts and parts[-1] in {'pte','private','llp','plc'}:parts.pop()
    return ' '.join(parts)


def _time(value) -> datetime | None:
    if value in (None,''):return None
    try:
        result=datetime.fromisoformat(str(value).replace('Z','+00:00'))
        return result if result.tzinfo else result.replace(tzinfo=timezone.utc)
    except (TypeError,ValueError):raise ACRAError('schema_changed') from None


def parse_metadata(payload: dict,expected: str) -> DatasetSchema:
    """Resolve metadata column IDs; datastore compatibility requires a search response.

    metaMapping.name and map keys are not documented as interchangeable across
    APIs. Do not guess replacements or silently fall back to original column names.
    """
    try:
        data=payload['data']
        if data['datasetId']!=expected or not str(data['name']).startswith('ACRA Information on Corporate Entities'):
            raise ACRAError('dataset_scope')
        meta=data['columnMetadata'];labels={}
        for key,value in meta.get('map',{}).items():
            if isinstance(value,str):labels[key]=value
        for key,value in meta.get('metaMapping',{}).items():
            if isinstance(value,dict) and isinstance(value.get('columnTitle'),str):labels[key]=value['columnTitle']
        columns={}
        for target,label in LABELS.items():
            keys=[key for key,title in labels.items() if _label(title)==_label(label)]
            if len(keys)>1:raise ACRAError('schema_changed')
            if keys:
                if not re.fullmatch(r'[a-zA-Z0-9_]{1,120}',keys[0]):raise ACRAError('schema_changed')
                columns[target]=keys[0]
        if REQUIRED-set(columns):raise ACRAError('schema_changed')
        return DatasetSchema(dataset_id=expected,name=data['name'],release_at=_time(data.get('lastUpdatedAt')),columns=columns)
    except (KeyError,TypeError,AttributeError,ValueError):raise ACRAError('schema_changed') from None


def parse_discovery(payload: dict) -> list[Dataset]:
    try:
        data=payload['data'];collection=data['collectionMetadata']
        if str(collection['collectionId'])!='2':raise ACRAError('dataset_scope')
        ids=collection['childDatasets'];datasets=[]
        for d in data['datasetMetadata']:
            if d['datasetId'] not in ids:raise ACRAError('dataset_scope')
            match=re.fullmatch(r"ACRA Information on Corporate Entities \('([A-Z]|Others)'\)",d['name'])
            if not match:raise ACRAError('schema_changed')
            updated=_time(d.get('lastUpdatedAt'))
            datasets.append(Dataset(dataset_id=d['datasetId'],shard=match[1],
                page_url=f"https://data.gov.sg/datasets/{d['datasetId']}/view",documented_updated_on=updated.date() if updated else None))
        if not datasets or len(datasets)>27 or len({d.dataset_id for d in datasets})!=len(datasets):raise ACRAError('schema_changed')
        return datasets
    except (KeyError,ValueError,TypeError):raise ACRAError('schema_changed') from None


def missing_registry_text(value: str) -> bool:
    return value.strip().casefold() in {'','na','n.a.','n/a','null','none','-'}


def _text(value,max_length=1000) -> str | None:
    if value is None:return None
    if not isinstance(value,str):raise ValueError('Invalid field type')
    if missing_registry_text(value):return None
    if len(value)>max_length or any(ord(c)<32 for c in value):raise ValueError('Invalid field')
    return value


def valid_uen(value: str) -> bool:
    """Structural format only, not a checksum or a claim of registration existence."""
    return bool(re.fullmatch(r'(?:\d{8}[A-Z]|\d{9}[A-Z]|[ST]\d{2}[A-Z]{2}\d{4}[A-Z])',value))


def rights_for(config: ACRAConfig,dataset_id: str) -> RightsGrant:
    if dataset_id not in {d.dataset_id for d in config.datasets}:raise ACRAError('dataset_scope')
    return RightsGrant(provider_id=config.provider_id,product_id=config.product_id,dataset_id=dataset_id,
        contract_reference='Singapore Open Data Licence 1.0; non-personal corporate fields only',
        license_url=config.license_url,countries=['SG'],identity_kinds=['legal_entity'],**config.rights.model_dump())


class ACRAAdapter:
    def __init__(self,config: ACRAConfig,client=None,*,synthetic: bool=False):
        self.config,self.client,self.synthetic=config,client,synthetic
        self.received_records=0

    def discover(self) -> list[Dataset]:
        if not self.client:raise ACRAError('authorization_required')
        return parse_discovery(self.client.get('discovery'))

    def metadata(self,dataset_id: str) -> DatasetSchema:
        if not self.client:raise ACRAError('authorization_required')
        if dataset_id not in {d.dataset_id for d in self.config.datasets}:raise ACRAError('dataset_scope')
        return parse_metadata(self.client.get('metadata',dataset_id),dataset_id)

    def search_parameters(self,schema: DatasetSchema,*,side: str,code: str,limit: int,offset: int,
                          sort_enabled: bool=True) -> dict:
        if side not in {'primary','secondary'} or not isinstance(code,str) or not re.fullmatch(r'\d{5}',code):raise ValueError('One verified SSIC code required')
        if code not in self.config.ssic.versions.get(self.config.ssic_version,{}) or not 1<=limit<=self.config.limits.maximum_records or offset<0:raise ValueError('Invalid bounded query')
        if schema.dataset_id not in {d.dataset_id for d in self.config.datasets}:raise ACRAError('dataset_scope')
        if type(sort_enabled) is not bool:raise ValueError('sort_enabled must be boolean')
        params=dict(resource_id=schema.dataset_id,limit=limit,offset=offset,fields=','.join(schema.columns.values()),
            filters=json.dumps({schema.columns[side+'_ssic_code']:code},separators=(',',':')))
        if sort_enabled:params['sort']=schema.columns['uen']+' asc'
        return params

    def parse_page(self,payload: dict,schema: DatasetSchema,*,side: str,code: str,limit: int,offset: int,observed_at: datetime) -> tuple[list[ACRAEnterprise],dict]:
        return self._parse_datastore_page(payload,schema,{side+'_ssic_code':code},limit=limit,offset=offset,
                                          observed_at=observed_at)

    def identity_parameters(self,schema: DatasetSchema,*,uen: str|None=None,legal_name: str|None=None,
                            industry=None) -> dict:
        """Compile one exact identity lookup. The caller must independently authorize the send."""
        conditions=self._identity_filters(schema,uen=uen,legal_name=legal_name,industry=industry)
        return dict(resource_id=schema.dataset_id,limit=2,offset=0,fields=','.join(schema.columns.values()),
                    filters=json.dumps({schema.columns[key]:value for key,value in conditions.items()},
                                        ensure_ascii=False,separators=(',',':')))

    def parse_identity_page(self,payload: dict,schema: DatasetSchema,*,observed_at: datetime,
                            uen: str|None=None,legal_name: str|None=None,industry=None) -> tuple[list[ACRAEnterprise],dict]:
        conditions=self._identity_filters(schema,uen=uen,legal_name=legal_name,industry=industry)
        records,stats=self._parse_datastore_page(payload,schema,conditions,limit=2,offset=0,
                                                 observed_at=observed_at,exact_projection=True)
        if stats['returned']>1 or stats['has_more']:
            raise ACRAError('identity_ambiguous')
        if len(records)!=stats['returned'] or (legal_name is not None and stats['server_total'] is None):
            raise ACRAError('identity_unverified')
        return records,stats

    def _identity_filters(self,schema: DatasetSchema,*,uen: str|None,legal_name: str|None,
                          industry=None) -> dict[str,str]:
        if schema.dataset_id not in {item.dataset_id for item in self.config.datasets}:
            raise ACRAError('dataset_scope')
        if set(schema.columns)!=set(LABELS) or len(set(schema.columns.values()))!=len(LABELS):
            raise ACRAError('schema_changed')
        if (uen is None)==(legal_name is None):
            raise ValueError('One exact identity required')
        if uen is not None:
            if not isinstance(uen,str) or not valid_uen(uen):
                raise ValueError('Invalid UEN format')
            identity={'uen':uen}
        else:
            if (not _text(legal_name,500) or legal_name!=legal_name.strip() or not legal_name.isprintable()):
                raise ValueError('Invalid exact legal name')
            identity={'company_name':legal_name}
        filters={**identity,'entity_type':'Local Company','registration_status':'Live Company'}
        if industry is not None:
            from .collection_plan import IndustryQuery

            if not isinstance(industry,IndustryQuery) or industry.code not in self.config.ssic.versions.get(self.config.ssic_version,{}):
                raise ValueError('One verified SSIC code required')
            filters[industry.side+'_ssic_code']=industry.code
        return filters

    def _parse_datastore_page(self,payload,schema,conditions,*,limit,offset,observed_at,exact_projection=False):
        try:
            result=payload['result'];rows=result['records'];fields=[f['id'] for f in result['fields']]
            if payload.get('success') is not True or result['resource_id']!=schema.dataset_id or not isinstance(rows,list):raise ACRAError('response_format')
            projected=set(schema.columns.values())
            if projected-set(fields) or (exact_projection and (set(fields)!=projected or len(fields)!=len(projected))):
                raise ACRAError('schema_changed')
            if len(rows)>limit:raise ACRAError('record_limit')
            total=result.get('total')
            if total is not None and (type(total) is not int or total<offset+len(rows)):raise ACRAError('response_format')
            records=[];stats=dict(returned=len(rows),invalid=0,personal_scope_excluded=0,inactive_excluded=0,
                has_more=(offset+len(rows)<total) if total is not None else None,next_offset=offset+len(rows),server_total=total)
            for raw in rows:
                if exact_projection and (not isinstance(raw,dict) or set(raw)!=projected):
                    raise ACRAError('schema_changed')
                if not isinstance(raw,dict):stats['invalid']+=1;continue
                values={name:raw.get(key) for name,key in schema.columns.items()}
                if any(values.get(field)!=value for field,value in conditions.items()):
                    raise ACRAError('filter_unverified')
                try:
                    values={name:_text(v,500 if name=='company_name' else 1000) for name,v in values.items()}
                    uen=values['uen'];name=values['company_name'];entity=values['entity_type']
                    if not uen or not valid_uen(uen) or not name:raise ValueError('Invalid identity')
                    if not entity or entity.casefold() not in {s.casefold() for s in self.config.corporate_entity_types}:
                        stats['personal_scope_excluded']+=1;continue
                    status=values['registration_status']
                    if not status or status.casefold() not in {s.casefold() for s in self.config.active_statuses}:
                        stats['inactive_excluded']+=1;continue
                    for field in ('primary_ssic_code','secondary_ssic_code'):
                        if values.get(field) and not re.fullmatch(r'\d{5}',values[field]):raise ValueError('Invalid SSIC')
                    incorporation=date.fromisoformat(values['incorporation_date']) if values.get('incorporation_date') else None
                    url=f'https://data.gov.sg/datasets/{schema.dataset_id}/view'
                    attrs={k:values[k] for k in ('primary_ssic_code','primary_ssic_description','secondary_ssic_code','secondary_ssic_description') if k in values}
                    records.append(ACRAEnterprise(provider_id=self.config.provider_id,product_id=self.config.product_id,
                        dataset_id=schema.dataset_id,source_record_id=uen,source_version=schema.release_at.isoformat() if schema.release_at else None,
                        country_code='SG',identity_kind='legal_entity',registration_number=uen,registration_jurisdiction='SG-ACRA',
                        raw_company_name=name,normalized_company_name=normalize_entity_name(name),entity_type=entity,registration_status=status,
                        incorporation_date=incorporation,data_release_at=schema.release_at,last_observed_at=observed_at,
                        ssic_version=self.config.ssic_version,source_license=self.config.license_name,source_license_url=self.config.license_url,
                        facts={'company_name':FieldFact(value=name,source_url=url,observed_at=observed_at,updated_at=schema.release_at,
                            evidence_kind='registry',source_field=schema.columns['company_name'])},synthetic=self.synthetic,**attrs))
                except (ValueError,TypeError):stats['invalid']+=1
            return records,stats
        except (KeyError,TypeError,AttributeError):raise ACRAError('response_format') from None

    def filtered_search(self,schema: DatasetSchema,*,side: str,code: str,limit: int,offset: int=0) -> tuple[list[ACRAEnterprise],dict]:
        if not self.client:raise ACRAError('authorization_required')
        params=self.search_parameters(schema,side=side,code=code,limit=limit,offset=offset)
        payload=self.client.get('search',schema.dataset_id,params=params)
        # Count received rows before validation; invalid/filter-conflicting content is never staged.
        result=payload.get('result')
        if isinstance(result,dict) and isinstance(result.get('records'),list):
            self.received_records+=len(result['records'])
        return self.parse_page(payload,schema,side=side,code=code,limit=limit,offset=offset,observed_at=datetime.now(timezone.utc))

    def search(self,*,country_code: str,max_records: int) -> list[ACRAEnterprise]:
        if country_code!='SG' or not 1<=max_records<=self.config.limits.maximum_records:raise ValueError('Bounded SG query required')
        schema=self.metadata(self.config.dataset(self.config.pilot.shard).dataset_id)
        records,_=self.filtered_search(schema,side='primary',code=self.config.pilot.code,limit=max_records)
        return records
