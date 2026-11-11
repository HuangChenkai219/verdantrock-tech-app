"""Budget reservations and evidence in the owning Worker UsageLedger transaction."""
from contextlib import nullcontext
from datetime import datetime, timezone
from itertools import chain
import json
import re

from ..lead_collection.contracts import fingerprint
from ..multi_source.types import ProviderError
from ..multi_source.usage import insert_usage
from .usage_governance_schema import INACTIVE, MODE_KEY
from .usage_policy import (
    BudgetBinding, DIMENSIONS, FILTERS, Limit, STATES, identifier, parse, sha256_text, utc, uuid_text,
)

PENDING = frozenset({'RESERVED','SEND_INTENT','HANDED_OFF','UNKNOWN'})
FACTS = """SELECT r.*,u.provider,u.run_id,u.operation,u.sku,u.created_at,u.scheduled_at,
           u.cost_microusd AS estimate_microusd
           FROM provider_usage u JOIN usage_request_context r ON r.usage_id=u.id"""
CHARGED = """CASE WHEN r.state='SETTLED' THEN r.billed_microusd
             ELSE MAX(u.cost_microusd,COALESCE(r.confirmed_microusd,0)) END"""


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(',',':'))


def _microusd(amount):
    if type(amount) is not int or not 0 <= amount <= 1_000_000_000:
        raise ProviderError('invalid_price')
    return amount


def _charged(row):
    if row['state']=='SETTLED':
        return row['billed_microusd']
    return max(row['estimate_microusd'], row['confirmed_microusd'] or 0)


class GovernedUsage:
    """Server-only synthetic accounting. It has no Provider transport or callable HTTP action."""
    def __init__(self, store, *, clock=None, evidence_verifier=None):
        self.store=store
        self.clock=clock or (lambda:datetime.now(timezone.utc))
        self.evidence_verifier=evidence_verifier
        with store.connect() as con:
            mode=con.execute('SELECT value FROM worker_meta WHERE key=?',(MODE_KEY,)).fetchone()
            if mode is None or mode[0]==INACTIVE:
                raise ProviderError('usage_governance_unconfigured')
            self.company=mode[0]

    def set_limit(self, dimension, bucket, **limits):
        self._filter(dimension,bucket,config=True)
        ceiling=parse(Limit,limits)
        if dimension=='company' and (bucket!=self.company or
                all(getattr(ceiling,field) is None for field in ('requests_daily','requests_monthly','requests_total'))):
            raise ProviderError('invalid_budget_input')
        with self.store.connect(True) as con:
            con.execute("""INSERT INTO usage_budget_limits VALUES(?,?,?)
                ON CONFLICT(dimension,bucket) DO UPDATE SET limits_json=excluded.limits_json""",
                (dimension,bucket,_json(ceiling.model_dump(exclude_none=True))))

    def approve_price(self, provider, sku, version, upper_microusd, *, review_sha256):
        identity=tuple(map(identifier,(provider,sku,version)))
        amount=_microusd(upper_microusd)
        sha256_text(review_sha256)
        with self.store.connect(True) as con:
            old=con.execute("""SELECT upper_microusd,review_sha256 FROM usage_budget_prices
                WHERE provider=? AND sku=? AND version=?""",identity).fetchone()
            if old is None:
                con.execute('INSERT INTO usage_budget_prices VALUES(?,?,?,?,?)',(*identity,amount,review_sha256))
            elif tuple(old)!=(amount,review_sha256):
                raise ProviderError('budget_definition_conflict')

    def record_region(self, country, region, *, parent=None):
        if not isinstance(country,str) or not re.fullmatch(r'[A-Z]{2}',country):
            raise ProviderError('invalid_budget_input')
        identifier(region)
        if parent is not None:
            identifier(parent)
        with self.store.connect(True) as con:
            old=con.execute('SELECT parent FROM usage_budget_regions WHERE country=? AND region=?',
                            (country,region)).fetchone()
            if old is not None:
                if old[0]!=parent:
                    raise ProviderError('budget_definition_conflict')
                return
            if parent is not None:
                self._regions(con,country,parent)
            con.execute('INSERT INTO usage_budget_regions VALUES(?,?,?)',(country,region,parent))

    @staticmethod
    def _regions(con,country,region):
        result=[]
        while region is not None:
            row=con.execute('SELECT parent FROM usage_budget_regions WHERE country=? AND region=?',
                            (country,region)).fetchone()
            if row is None or len(result)>=20:
                raise ProviderError('budget_scope_denied')
            result.append(('region',f'{country}:{region}'))
            region=row[0]
        return result

    def buckets(self, bound):
        binding=parse(BudgetBinding,bound)
        with self.store.connect() as con:
            return self._buckets(con,binding)

    def _buckets(self, con, b):
        return [
            ('company',b.company), ('provider',b.provider), ('account',b.account),
            ('dataset',f'{b.provider}/{b.product}/{b.dataset}'), ('country',b.country),
            *self._regions(con,b.country,b.region), ('employee',str(b.employee)),
            ('grant',str(b.grant.id)), ('task',b.task), ('run',b.run),
            ('plan',b.plan) if b.trigger=='automatic' else ('manual',b.task),
        ]

    @staticmethod
    def _filter(dimension, bucket, *, config=False):
        if (not isinstance(dimension,str) or dimension not in (DIMENSIONS if config else FILTERS)
                or not isinstance(bucket,str) or not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.:/-]{0,239}',bucket)):
            raise ProviderError('invalid_budget_input')
        if dimension=='usage' and (not re.fullmatch(r'[1-9][0-9]{0,17}',bucket)):
            raise ProviderError('invalid_budget_input')
        if dimension=='operation':
            uuid_text(bucket)
        if dimension=='grant_revision':
            grant, sep, revision=bucket.partition(':')
            if not sep or not re.fullmatch(r'(0|[1-9][0-9]{0,8})',revision):
                raise ProviderError('invalid_budget_input')
            uuid_text(grant)

    @staticmethod
    def _bucket_totals(con, dimension, bucket, now):
        return con.execute(f"""SELECT
            COUNT(*) AS requests_total, COALESCE(SUM({CHARGED}),0) AS cost_total_microusd,
            COUNT(CASE WHEN substr(u.created_at,1,10)=:day THEN 1 END) AS requests_daily,
            COALESCE(SUM(CASE WHEN substr(u.created_at,1,10)=:day THEN {CHARGED} END),0) AS cost_daily_microusd,
            COUNT(CASE WHEN substr(u.created_at,1,7)=:month THEN 1 END) AS requests_monthly,
            COALESCE(SUM(CASE WHEN substr(u.created_at,1,7)=:month THEN {CHARGED} END),0) AS cost_monthly_microusd,
            COUNT(CASE WHEN r.state IN ('RESERVED','SEND_INTENT','HANDED_OFF','UNKNOWN') THEN 1 END) AS concurrency,
            MAX(u.scheduled_at) AS latest_slot
            FROM usage_request_buckets b JOIN usage_request_context r ON r.usage_id=b.usage_id
            JOIN provider_usage u ON u.id=r.usage_id
            WHERE b.dimension=:dimension AND b.bucket=:bucket AND r.state!='RELEASED'""",
            dict(day=now.date().isoformat(),month=now.strftime('%Y-%m'),dimension=dimension,bucket=bucket)).fetchone()

    @staticmethod
    def _check_limit(totals, ceiling, amount, *, increment=1):
        for key, limit in ceiling.items():
            cost=key.startswith('cost_')
            if totals[key]+(amount if cost else increment)>limit:
                reason='cost_budget' if cost else 'concurrency_budget' if key=='concurrency' else 'request_budget'
                raise ProviderError(reason)

    @staticmethod
    def _grant_limit(budget, dimension):
        if dimension=='grant':
            return dict(requests_daily=budget.requests_per_day,requests_monthly=budget.requests_per_month,
                requests_total=budget.requests_total,cost_daily_microusd=budget.cost_per_day_microusd,
                cost_monthly_microusd=budget.cost_per_month_microusd,cost_total_microusd=budget.cost_total_microusd,
                concurrency=budget.concurrency)
        return dict(requests_total=budget.requests_per_run,cost_total_microusd=budget.cost_per_run_microusd)

    def reserve(self, bound, *, operation_id, operation, sku, request_sha256, connection=None):
        """One BEGIN IMMEDIATE for all current policy checks and the original usage fact."""
        b=parse(BudgetBinding,bound)
        uuid_text(operation_id); identifier(operation); identifier(sku); sha256_text(request_sha256)
        binding=b.model_dump(mode='json')
        digest=fingerprint(dict(binding=binding,operation=operation,sku=sku,request_sha256=request_sha256))
        request_key=fingerprint(dict(company=b.company,provider=b.provider,product=b.product,
            dataset=b.dataset,request_sha256=request_sha256))
        with self.store.connect(True) if connection is None else nullcontext(connection) as con:
            old=con.execute('SELECT * FROM usage_request_context WHERE operation_id=?',(operation_id,)).fetchone()
            if old:
                if old['operation_sha256']!=digest:
                    raise ProviderError('operation_conflict')
                return self._request(con,old['usage_id'])
            now=utc(self.clock)
            b.validate_scope(self.company,now,operation)
            previous=con.execute('SELECT state FROM usage_request_context WHERE request_key=?',(request_key,)).fetchone()
            if previous:
                raise ProviderError('unresolved_request' if previous[0] in PENDING else 'request_already_recorded')
            price=con.execute("""SELECT upper_microusd,review_sha256 FROM usage_budget_prices
                WHERE provider=? AND sku=? AND version=?""",(b.provider,sku,b.grant.price_version)).fetchone()
            if price is None:
                raise ProviderError('price_unapproved')
            amount,price_review_sha256=price
            previous_run=con.execute(FACTS+' WHERE u.run_id=? ORDER BY u.id LIMIT 1',(b.run,)).fetchone()
            if previous_run and previous_run['binding_json']!=_json(binding):
                raise ProviderError('budget_scope_denied')
            if con.execute("""SELECT 1 FROM provider_usage u JOIN usage_request_context r ON r.usage_id=u.id
                           WHERE u.run_id=? AND r.state='UNKNOWN' LIMIT 1""",(b.run,)).fetchone():
                raise ProviderError('unresolved_request')
            memberships=[]
            scheduled=now.timestamp()
            for dimension,bucket in self._buckets(con,b):
                config=con.execute('SELECT limits_json FROM usage_budget_limits WHERE dimension=? AND bucket=?',
                                   (dimension,bucket)).fetchone()
                if config is None:
                    raise ProviderError('budget_policy_missing')
                ceiling=json.loads(config[0])
                totals=self._bucket_totals(con,dimension,bucket,now)
                self._check_limit(totals,ceiling,amount)
                if dimension in {'grant','run'}:
                    approval=self._grant_limit(b.grant.budget,dimension)
                    self._check_limit(totals,approval,amount)
                    ceiling={key:min(ceiling.get(key,value),value) for key,value in approval.items()} | {
                        key:value for key,value in ceiling.items() if key not in approval}
                    if dimension=='grant' and totals['latest_slot'] is not None:
                        scheduled=max(scheduled,totals['latest_slot']+b.grant.budget.minimum_interval_seconds)
                memberships.append((dimension,bucket,_json(ceiling)))
            if scheduled>=b.grant.valid_until.timestamp():
                raise ProviderError('rate_limit_busy')
            con.create_function('d263_reservation_writer',0,lambda:1)
            usage_id=insert_usage(con,b.provider,b.run,now.isoformat(),operation,sku,amount,scheduled)
            con.execute("""INSERT INTO usage_request_context
                (usage_id,operation_id,operation_sha256,request_key,country,grant_revision,binding_json,price_review_sha256,state)
                VALUES(?,?,?,?,?,?,?,?,'RESERVED')""",
                (usage_id,operation_id,digest,request_key,b.country,b.grant.revision,_json(binding),price_review_sha256))
            con.executemany('INSERT INTO usage_request_buckets VALUES(?,?,?,?)',
                            [(usage_id,*entry) for entry in memberships])
            self._event(con,usage_id,'RESERVED',now,dict(request_sha256=request_sha256))
            return self._request(con,usage_id)

    @staticmethod
    def _event(con,usage_id,state,now,evidence):
        con.execute('INSERT INTO usage_request_events VALUES(?,?,?,?)',(usage_id,state,now.isoformat(),_json(evidence)))

    def transition(self, usage_id, state, *, operation_id, evidence_sha256, evidence_source,
                   decision_id=None, amount_microusd=None, outcome=None, connection=None):
        uuid_text(operation_id); sha256_text(evidence_sha256)
        if (type(usage_id) is not int or usage_id<=0 or not isinstance(state,str) or state not in STATES
                or evidence_source not in ('synthetic_transport','synthetic_reconciler')
                or outcome not in (None,'success','provider_failure')):
            raise ProviderError('invalid_budget_input')
        if decision_id is not None:
            uuid_text(decision_id)
        if amount_microusd is not None:
            _microusd(amount_microusd)
        evidence=dict(sha256=evidence_sha256,source=evidence_source,decision_id=decision_id,
                      amount_microusd=amount_microusd,outcome=outcome)
        with self.store.connect(True) if connection is None else nullcontext(connection) as con:
            row=con.execute(FACTS+' WHERE u.id=?',(usage_id,)).fetchone()
            if row is None or row['operation_id']!=operation_id:
                raise ProviderError('usage_not_found')
            old=con.execute('SELECT evidence_json FROM usage_request_events WHERE usage_id=? AND state=?',
                            (usage_id,state)).fetchone()
            if old:
                if old[0]!=_json(evidence):
                    raise ProviderError('operation_conflict')
                return self._request(con,usage_id)
            if state not in STATES[row['state']]:
                raise ProviderError('usage_transition_denied')
            now=utc(self.clock)
            self._validate_transition(con,row,state,now,evidence)
            if state in {'HANDED_OFF','CONFIRMED','RELEASED','SETTLED'} and (
                    self.evidence_verifier is None or
                    self.evidence_verifier(usage_id,operation_id,state,evidence) is not True):
                raise ProviderError('release_evidence_required' if state=='RELEASED' else 'usage_evidence_required')
            con.execute("""UPDATE usage_request_context SET state=?,handed_off=?,outcome=?,
                confirmed_microusd=?,billed_microusd=? WHERE usage_id=?""",(
                    state, int(bool(row['handed_off']) or state in {'HANDED_OFF','CONFIRMED'}),
                    outcome if state=='CONFIRMED' else row['outcome'],
                    amount_microusd if state=='CONFIRMED' else row['confirmed_microusd'],
                    amount_microusd if state=='SETTLED' else row['billed_microusd'],usage_id))
            self._event(con,usage_id,state,now,evidence)
            return self._request(con,usage_id)

    def revalidate_reservation(self, con, usage_id, bound, *, operation_id, operation, sku, request_sha256):
        """Recheck the original held slot in a caller-owned Worker write transaction."""
        b=parse(BudgetBinding,bound)
        now=utc(self.clock)
        b.validate_scope(self.company,now,operation)
        row=con.execute(FACTS+' WHERE u.id=?',(usage_id,)).fetchone()
        digest=fingerprint(dict(binding=b.model_dump(mode='json'),operation=operation,sku=sku,
                                request_sha256=request_sha256))
        if row is None or row['operation_id']!=operation_id or row['operation_sha256']!=digest:
            raise ProviderError('operation_conflict')
        if row['state'] not in {'RESERVED','SEND_INTENT'}:
            raise ProviderError('unresolved_request')
        price=con.execute("""SELECT upper_microusd,review_sha256 FROM usage_budget_prices
            WHERE provider=? AND sku=? AND version=?""",(b.provider,sku,b.grant.price_version)).fetchone()
        if price is None or tuple(price)!=(row['estimate_microusd'],row['price_review_sha256']):
            raise ProviderError('price_unapproved')
        when=datetime.fromisoformat(row['created_at'])
        for dimension,bucket in self._buckets(con,b):
            policy=con.execute('SELECT limits_json FROM usage_budget_limits WHERE dimension=? AND bucket=?',
                               (dimension,bucket)).fetchone()
            if policy is None:
                raise ProviderError('budget_policy_missing')
            totals=self._bucket_totals(con,dimension,bucket,when)
            self._check_limit(totals,json.loads(policy[0]),0,increment=0)
            if dimension in {'grant','run'}:
                self._check_limit(totals,self._grant_limit(b.grant.budget,dimension),0,increment=0)
        return self._request(con,usage_id)

    @staticmethod
    def _validate_transition(con,row,state,now,evidence):
        source=evidence['source']
        if state=='RELEASED' and (row['handed_off'] or source!='synthetic_reconciler' or not evidence['decision_id']):
            raise ProviderError('release_evidence_required')
        if state in {'SEND_INTENT','HANDED_OFF'}:
            binding=parse(BudgetBinding,json.loads(row['binding_json']))
            if source!='synthetic_transport' or now.timestamp()<row['scheduled_at']:
                raise ProviderError('usage_evidence_required')
            binding.validate_scope(binding.company,now,row['operation'])
        if state=='CONFIRMED':
            if evidence['outcome'] not in {'success','provider_failure'}:
                raise ProviderError('usage_evidence_required')
            if row['state']=='UNKNOWN' and (source!='synthetic_reconciler' or not con.execute(
                    """SELECT 1 FROM usage_request_events WHERE usage_id=? AND state='SEND_INTENT'""",
                    (row['usage_id'],)).fetchone()):
                raise ProviderError('usage_evidence_required')
        elif evidence['outcome'] is not None:
            raise ProviderError('invalid_budget_input')
        if state=='SETTLED' and (source!='synthetic_reconciler' or evidence['amount_microusd'] is None):
            raise ProviderError('usage_evidence_required')
        if state not in {'CONFIRMED','SETTLED'} and evidence['amount_microusd'] is not None:
            raise ProviderError('invalid_budget_input')

    def request(self, usage_id):
        if type(usage_id) is not int or usage_id<=0:
            raise ProviderError('invalid_budget_input')
        with self.store.connect() as con:
            return self._request(con,usage_id)

    @staticmethod
    def _request(con,usage_id):
        row=con.execute(FACTS+' WHERE u.id=?',(usage_id,)).fetchone()
        if row is None:
            raise ProviderError('usage_not_found')
        value={key:row[key] for key in ('usage_id','operation_id','state','estimate_microusd','outcome','price_review_sha256',
                                        'confirmed_microusd','billed_microusd','scheduled_at')}
        value['handed_off']=bool(row['handed_off'])
        return value

    def summary(self, dimension, bucket, *, countries=None):
        self._filter(dimension,bucket)
        sql,args,limit_scope=self._summary_scope(dimension,bucket)
        if countries is not None:
            countries=sorted(set(countries))
            if dimension=='country' and bucket not in countries:
                raise ProviderError('budget_scope_denied')
            sql+=' AND r.country IN ('+','.join('?' for _ in countries)+')'
            args+=countries
        with self.store.connect() as con:
            cursor=con.execute(sql,args)
            first=cursor.fetchone()
            if dimension in {'usage','operation'} and first is None:
                raise ProviderError('usage_not_found')
            limit=con.execute('SELECT limits_json FROM usage_budget_limits WHERE dimension=? AND bucket=?',
                              limit_scope).fetchone() if limit_scope and (first or countries is None) else None
            rows=chain((first,),cursor) if first is not None else ()
            result=self._metrics(rows,utc(self.clock))
            result.update(dimension=dimension,bucket=bucket,limits=json.loads(limit[0]) if limit else None,
                          country_filtered=countries is not None)
            if dimension in {'usage','operation'}:
                usage_id=first['usage_id']
                result['request']=self._request(con,usage_id)
                binding=json.loads(first['binding_json'])
                if countries is not None:
                    grant=binding['grant']
                    grant['regions']={country:regions for country,regions in grant['regions'].items()
                                      if country in countries}
                    grant.pop('subjects')
                    grant['publications']=[dict(id=binding['publication_id'],revision=binding['publication_revision'])]
                result['binding']=binding
                result['events']=[dict(state=r['state'],observed_at=r['observed_at'],evidence=json.loads(r['evidence_json']))
                    for r in con.execute('SELECT * FROM usage_request_events WHERE usage_id=? ORDER BY rowid',(usage_id,))]
                result['reservation_limits']=[dict(dimension=r['dimension'],bucket=r['bucket'],limits=json.loads(r['limits_json']))
                    for r in con.execute('SELECT * FROM usage_request_buckets WHERE usage_id=? ORDER BY dimension,bucket',(usage_id,))]
            return result

    @staticmethod
    def _summary_scope(dimension,bucket):
        if dimension=='usage':
            return FACTS+' WHERE u.id=?',[int(bucket)],None
        if dimension=='operation':
            return FACTS+' WHERE r.operation_id=?',[bucket],None
        joined=FACTS+' JOIN usage_request_buckets b ON b.usage_id=u.id WHERE b.dimension=? AND b.bucket=?'
        if dimension=='grant_revision':
            grant,revision=bucket.split(':')
            return joined+' AND r.grant_revision=?',['grant',grant,revision],('grant',grant)
        return joined,[dimension,bucket],(dimension,bucket)

    @staticmethod
    def _metrics(rows, now):
        result=dict(synthetic=True,real_network_enabled=False,requests_charged=0,reserved=0,
            reserved_microusd=0,charged_microusd=0,estimated_microusd=0,sent=0,confirmed=0,settled=0,
            unknown=0,released=0,confirmed_microusd=None,actual_microusd=None,unsettled_microusd=0,
            real_sent=0,real_actual_microusd=None,net_new=0)
        prefixes=dict(daily=now.date().isoformat(),monthly=now.strftime('%Y-%m'),total='')
        periods={period:dict(requests=0,charged_microusd=0) for period in prefixes}
        for row in rows:
            state,estimate=row['state'],row['estimate_microusd']
            result['estimated_microusd']+=estimate
            result['sent']+=row['handed_off']
            if state=='RELEASED':
                result['released']+=1
                continue
            charge=_charged(row)
            result['requests_charged']+=1
            result['charged_microusd']+=charge
            result['reserved']+=state in PENDING
            result['unknown']+=state=='UNKNOWN'
            if state in {'CONFIRMED','SETTLED'}:
                result['confirmed']+=1
                if row['confirmed_microusd'] is not None:
                    result['confirmed_microusd']=(result['confirmed_microusd'] or 0)+row['confirmed_microusd']
            if state=='SETTLED':
                result['settled']+=1
                result['actual_microusd']=(result['actual_microusd'] or 0)+row['billed_microusd']
            else:
                result['reserved_microusd']+=estimate
                result['unsettled_microusd']+=charge
            for period,prefix in prefixes.items():
                if row['created_at'].startswith(prefix):
                    periods[period]['requests']+=1
                    periods[period]['charged_microusd']+=charge
        return dict(result,periods_utc=periods)
