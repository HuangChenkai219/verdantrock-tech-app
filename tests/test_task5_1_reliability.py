import socket
import pytest
import requests
from urllib3.exceptions import NameResolutionError


@pytest.mark.parametrize('status,category,retryable',[(429,'rate_limited',False),(500,'server_error',True),
    (502,'upstream_error',True),(503,'service_unavailable',True),(504,'upstream_timeout',True),(403,'access_denied',False)])
def test_http_failure_classification_not_zero_entities(status,category,retryable):
    from verdantrock_leads.multi_source.reliability import describe_failure
    result=describe_failure(f'api_http_{status}')
    assert result['category']==category and result['retryable_by_policy']==retryable
    assert result['data_available'] is False and result['full_coverage'] is False
    assert result['company_count'] is None


@pytest.mark.parametrize('exception,code',[(requests.Timeout('private-url-key'),'network_timeout'),
    (requests.ConnectionError(socket.gaierror(11001,'sensitive-details')),'network_dns_error'),
    (requests.ConnectionError('no-reliable-details'),'network_connection_error'),
    (requests.exceptions.ChunkedEncodingError('sensitive-response'),'network_connection_interrupted')])
def test_network_errors_classified_by_type_not_messages(exception,code):
    from verdantrock_leads.multi_source.reliability import network_code
    assert network_code(exception)==code


def test_transport_no_retry_and_authorized_bounded_backoff(tmp_path):
    from verdantrock_leads.multi_source.http import Transport
    from verdantrock_leads.multi_source.config import Limits
    from verdantrock_leads.multi_source.usage import UsageLedger
    from verdantrock_leads.multi_source.types import ProviderError
    class Response:
        status_code=504;headers={}
        def close(self):pass
    class Session:
        calls=0
        def request(self,*args,**kw):self.calls+=1;return Response()
    for retries,limit,expected in [(0,1,1),(1,2,2),(1,1,1)]:
        session=Session();waits=[];path=tmp_path/f'usage{retries}_{limit}.sqlite3'
        transport=Transport(UsageLedger(path),'osm','independent-test',
            Limits(retries=retries,max_requests_per_run=limit,monthly_budget_usd=0,min_interval_seconds=0),'fixture',session=session,sleeper=waits.append)
        with pytest.raises(ProviderError):transport.request('POST','https://example.org/interpreter',operation='search',sku='overpass',cost=0)
        assert session.calls==expected
        if expected==2:assert any(x>=2 for x in waits)


def test_429_never_rotates_or_retries(tmp_path):
    from verdantrock_leads.multi_source.http import Transport
    from verdantrock_leads.multi_source.config import Limits
    from verdantrock_leads.multi_source.usage import UsageLedger
    from verdantrock_leads.multi_source.types import ProviderError
    class Response:
        status_code=429;headers={'Retry-After':'10'}
        def close(self):pass
    class Session:
        calls=0
        def request(self,*args,**kw):self.calls+=1;return Response()
    session=Session();t=Transport(UsageLedger(tmp_path/'usage.sqlite3'),'osm','fixture',Limits(retries=2,max_requests_per_run=3),'fixture',session=session,sleeper=lambda _:None)
    with pytest.raises(ProviderError):t.request('POST','https://example.org',operation='search',sku='overpass',cost=0)
    assert session.calls==1


def test_recovery_preview_is_new_unapproved_and_preserves_scope():
    from verdantrock_leads.multi_source.reliability import recovery_proposal
    failed={'task_id':'historical','provider_id':'osm','status':'stopped','ended_at':'2026-10-12T09:03:57Z',
        'error_code':'api_http_504','configuration_json':'{"task_id":"historical","geographic_scope":{"bbox":[103.7,1.3,103.8,1.4]}}'}
    a=recovery_proposal(failed,'online');b=recovery_proposal(failed,'local')
    assert a['task_id']!='historical' and a['task_id']!=b['task_id']
    assert a['status']=='awaiting_new_authorization' and a['maximum_requests']==1
    assert a['geographic_scope']['bbox']==[103.7,1.3,103.8,1.4]
    assert b['status']=='awaiting_local_manifest' and b['maximum_requests']==0


def test_endpoint_choice_explicit_and_no_failover():
    from verdantrock_leads.multi_source.reliability import Endpoint,OnlinePolicy,choose_endpoint
    endpoints=[Endpoint(id='a',url='https://overpass.private.coffee/api/interpreter',terms_url='https://wiki.openstreetmap.org/wiki/Overpass_API',use_review='approved'),
        Endpoint(id='b',url='https://overpass-api.de/api/interpreter',terms_url='https://wiki.openstreetmap.org/wiki/Overpass_API',use_review='pending')]
    assert choose_endpoint(OnlinePolicy(endpoints=endpoints,selected_endpoint='a'))==endpoints[0].url
    with pytest.raises(ValueError):choose_endpoint(OnlinePolicy(endpoints=endpoints,selected_endpoint='b'))


def test_retry_after_http_date_above_wait_bound_stops(tmp_path):
    from datetime import datetime,timezone,timedelta
    from email.utils import format_datetime
    from verdantrock_leads.multi_source.http import Transport
    from verdantrock_leads.multi_source.config import Limits
    from verdantrock_leads.multi_source.usage import UsageLedger
    from verdantrock_leads.multi_source.types import ProviderError
    class Response:
        status_code=503;headers={'Retry-After':format_datetime(datetime.now(timezone.utc)+timedelta(minutes=5),usegmt=True)}
        def close(self):pass
    class Session:
        calls=0
        def request(self,*a,**kw):self.calls+=1;return Response()
    session=Session();transport=Transport(UsageLedger(tmp_path/'fixture.sqlite3'),'osm','fixture',
        Limits(retries=1,max_requests_per_run=2),'fixture',session=session,sleeper=lambda _:None)
    with pytest.raises(ProviderError):transport.request('POST','https://example.org',operation='search',sku='overpass',cost=0)
    assert session.calls==1
