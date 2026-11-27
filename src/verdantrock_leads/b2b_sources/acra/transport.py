"""No implicit network, retries, redirects or persisted request/response content."""
import json
import time
import threading
import requests
from .adapter import ACRAError
from .config import ACRAConfig
from .errors import MAX_ERROR_BYTES, diagnose_body, diagnose_payload
from .network_errors import classify_network_error

ERROR_READ_SECONDS = 3.0


def read_error_body(response, *, byte_limit: int, deadline: float, diagnostic_sink=None) -> tuple[bytes | None,int,str | None]:
    """Bound consumer wall time even if a stream blocks or dribbles.

    One daemon reader consumes the existing response only (never another HTTP
    request). The caller closes it on timeout. Abandoned content is never parsed,
    persisted, or delivered to callbacks. Socket cleanup may finish afterwards.
    """
    state={'body':None,'size':0,'state':'read_error'}
    lock=threading.Lock();done=threading.Event();stop=threading.Event()

    def read():
        content=bytearray()
        try:
            # Single decoded-byte reads bound the overflow probe to one byte in
            # the normal Requests stream. Keep actual accounting if a transport
            # unexpectedly delivers a larger chunk; never hide excess bytes.
            for chunk in response.iter_content(chunk_size=1):
                with lock:
                    if stop.is_set():return
                    if time.monotonic()>=deadline:
                        state['state']='read_timeout';return
                    if not isinstance(chunk,bytes):return
                    # No over-limit content is added to our in-memory buffer.
                    state['size']+=len(chunk)
                    if state['size']>byte_limit:
                        state['state']='too_large';return
                    content.extend(chunk)
            with lock:
                if not stop.is_set():
                    if time.monotonic()>=deadline:state['state']='read_timeout'
                    else:state.update(body=bytes(content),state=None)
        except Exception as error:
            # Never stringify stream exceptions: they may include URLs or keys.
            with lock:
                if not stop.is_set():
                    state['network_diagnostic'] = classify_network_error(error, http_status=response.status_code)
        finally:
            done.set()

    remaining=deadline-time.monotonic()
    if remaining<=0:return None,0,'read_timeout'
    threading.Thread(target=read,name='acra-bounded-error-read',daemon=True).start()
    if not done.wait(max(0,deadline-time.monotonic())):
        stop.set()
        with lock:state.update(body=None,state='read_timeout')
    with lock:
        diagnostic = state.get('network_diagnostic') if done.is_set() else None
        result = state['body'],state['size'],state['state']
    if diagnostic_sink is not None and diagnostic is not None:
        diagnostic_sink(diagnostic)
    return result


class BoundedClient:
    def __init__(self,config: ACRAConfig,*,reserve,finish,session=None,credential=None,sleeper=time.sleep):
        from ...multi_source.types import legacy_network_client
        if legacy_network_client(session):
            raise ACRAError('worker_execution_required')
        self.config=config;self.reserve=reserve;self.finish=finish
        self.session=session;self.credential=credential;self.sleeper=sleeper
        self.requests=0;self.received_bytes=0;self.started=time.monotonic();self.last_attempt=None
        self.http_statuses=[]

    def get(self,operation: str,dataset_id: str | None=None,*,params=None) -> dict:
        if not self.reserve or not self.finish:raise ACRAError('authorization_required')
        if self.requests>=self.config.limits.maximum_requests:raise ACRAError('request_limit')
        if time.monotonic()-self.started>=self.config.limits.max_duration_seconds:raise ACRAError('time_limit')
        if operation=='discovery':
            url='https://api-production.data.gov.sg/v2/public/api/collections/2/metadata';params={'withDatasetMetadata':'true'}
        elif operation in {'metadata','search'} and dataset_id in {d.dataset_id for d in self.config.datasets}:
            url=f'https://api-production.data.gov.sg/v2/public/api/datasets/{dataset_id}/metadata' if operation=='metadata' else 'https://data.gov.sg/api/action/datastore_search'
        else:raise ACRAError('dataset_scope')
        wait=max(0,self.config.limits.min_interval_seconds-(time.monotonic()-self.last_attempt)) if self.last_attempt else 0
        self.sleeper(wait)
        remaining=self.config.limits.max_duration_seconds-(time.monotonic()-self.started)
        if remaining<=0:raise ACRAError('time_limit')
        ticket=self.reserve(operation,dataset_id,params or {})
        self.requests+=1;self.last_attempt=time.monotonic();response=None;status=None;size=0;code='network_error'
        try:
            headers={'User-Agent':'Verdantrock-Leads ACRA bounded pilot'}
            if self.credential:headers['x-api-key']=self.credential
            response=self.session.request('GET',url,params=params,headers=headers,timeout=min(self.config.limits.timeout_seconds,remaining),
                stream=True,allow_redirects=False)
            status=int(response.status_code);self.http_statuses.append(status)
            if status!=200:
                deadline=min(time.monotonic()+ERROR_READ_SECONDS,self.started+self.config.limits.max_duration_seconds)
                body,size,body_state=read_error_body(response,byte_limit=min(MAX_ERROR_BYTES,self.config.limits.max_response_bytes),deadline=deadline)
                self.received_bytes+=size
                diagnostic=diagnose_body(status,body,body_state=body_state)
                raise ACRAError('api_quota' if status==429 else 'api_access_denied' if status in {401,403} else 'api_http_error',diagnostics=diagnostic)
            content=bytearray()
            for chunk in response.iter_content(chunk_size=65536):
                size+=len(chunk);self.received_bytes+=len(chunk)
                if size>self.config.limits.max_response_bytes:raise ACRAError('response_limit')
                if time.monotonic()-self.started>self.config.limits.max_duration_seconds:raise ACRAError('time_limit')
                content.extend(chunk)
            try:payload=json.loads(content)
            except (ValueError,UnicodeError):raise ACRAError('response_format') from None
            if not isinstance(payload,dict) or payload.get('success') is False or payload.get('errorMsg') or 'error' in payload:
                raise ACRAError('response_format',diagnostics=diagnose_payload(status,payload))
            code='ok';return payload
        except ACRAError as e:code=e.code;raise
        except Exception as error:
            code='network_error'
            raise ACRAError('network_error',diagnostics=classify_network_error(error,http_status=status)) from None
        finally:
            if response is not None:response.close()
            self.finish(ticket,code,status,size)
