"""Fail-closed public HTTPS with pinned DNS, robots and bounded in-memory responses.

Redirects are deliberately rejected, including same-origin redirects. A reviewer
can supply the final public URL after checking it independently.
"""
import ipaddress
import queue
import re
import socket
import threading
import time
from email.message import Message
from typing import Callable
from urllib.parse import urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser
import certifi
import urllib3
from .config import EnrichmentConfig


class WebError(ValueError):
    """Only fixed local diagnostic codes, never response bodies or exceptions."""


def validate_url(url: str) -> str:
    if not isinstance(url,str) or len(url)>1000 or re.search(r'[\s\\\x00-\x1f\x7f]',url):raise WebError('unsafe_url')
    try:
        p=urlsplit(url);host=(p.hostname or '').encode('idna').decode('ascii').lower()
        if p.scheme!='https' or not host or p.username or p.password or p.port not in (None,443) or p.query or p.fragment:
            raise WebError('unsafe_url')
        if host=='localhost' or '.' not in host or host.endswith(('.local','.internal','.localhost')):
            raise WebError('unsafe_url')
        if any(host==d or host.endswith('.'+d) for d in ('google.com','googleapis.com','googleusercontent.com','gstatic.com')):
            raise WebError('restricted_google_origin')
        try:
            if not ipaddress.ip_address(host).is_global:raise WebError('private_address')
        except ValueError as e:
            if isinstance(e,WebError):raise
        if not re.fullmatch(r'[a-z0-9.-]+',host):raise WebError('unsafe_url')
        return urlunsplit(('https',host,p.path or '/', '', ''))
    except (ValueError,UnicodeError):raise WebError('unsafe_url') from None


def _resolve(host: str) -> list[str]:
    """Bound DNS waiting; a stalled OS resolver never blocks the caller indefinitely."""
    output=queue.Queue()
    def lookup():
        try:output.put([row[4][0] for row in socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)])
        except OSError:output.put(None)
    threading.Thread(target=lookup,daemon=True).start()
    try:result=output.get(timeout=3)
    except queue.Empty:raise WebError('dns_timeout') from None
    if not result:raise WebError('dns_failed')
    return result


def public_addresses(host: str,resolver=_resolve) -> list[str]:
    try:
        addresses=list(dict.fromkeys(resolver(host)))
        if not addresses or any(not ipaddress.ip_address(a).is_global for a in addresses):raise WebError('private_dns_address')
    except WebError:raise
    except Exception:raise WebError('dns_failed') from None
    return addresses


class SafeWebsiteClient:
    def __init__(self,config: EnrichmentConfig,*,wire: Callable | None=None):
        if wire is None:raise WebError('worker_execution_required')
        self.config=config;self.wire=wire or self._wire;self.requests=0;self.pages=0;self.bytes=0
        self.last=0.0;self.robots={};self.visited=set();self.origin=None;self.robot_delays={}

    def _wire(self,url):
        raise WebError('worker_execution_required')

    @staticmethod
    def _pinned_https(url, config):
        """Socket boundary used by the authorized Worker transport after reservation."""
        p=urlsplit(validate_url(url));host=p.hostname;address=public_addresses(host)[0]
        # Connect to the validated IP, retain original TLS SNI/certificate/Host.
        pool=urllib3.HTTPSConnectionPool(address,443,server_hostname=host,assert_hostname=host,
            cert_reqs='CERT_REQUIRED',ca_certs=certifi.where(),maxsize=1)
        response=None;started=time.monotonic()
        try:
            response=pool.urlopen('GET',p.path,headers={'Host':host,'User-Agent':config.user_agent,
                'Accept':'text/html,text/plain;q=0.9','Accept-Encoding':'identity'},
                timeout=urllib3.Timeout(total=config.timeout_seconds,connect=3,read=5),
                retries=False,redirect=False,preload_content=False)
            content_length=response.headers.get('Content-Length')
            if content_length and int(content_length)>config.max_response_bytes:raise WebError('response_too_large')
            if response.headers.get('Content-Encoding','identity').lower()!='identity':raise WebError('encoded_response_blocked')
            chunks=[];size=0
            while True:
                if time.monotonic()-started>config.timeout_seconds:raise WebError('network_timeout')
                data=response.read(8192,decode_content=False)
                if not data:break
                size+=len(data)
                if size>config.max_response_bytes:raise WebError('response_too_large')
                chunks.append(data)
            return response.status,response.headers.get('Content-Type',''),b''.join(chunks)
        finally:
            if response:response.close()
            pool.close()

    def _get(self,url):
        url=validate_url(url)
        if self.requests>=self.config.max_requests:raise WebError('request_limit')
        if self.origin and urlsplit(url).hostname!=self.origin:raise WebError('cross_origin_blocked')
        if url in self.visited:raise WebError('already_visited')
        wait=max(self.config.min_interval_seconds,self.robot_delays.get(urlsplit(url).hostname,0))-(time.monotonic()-self.last)
        if wait>0:time.sleep(wait)
        self.requests+=1;self.visited.add(url);self.last=time.monotonic()
        try:status,mime,body=self.wire(url)
        except WebError:raise
        except (TimeoutError,urllib3.exceptions.TimeoutError):raise WebError('network_timeout') from None
        except Exception as error:
            from ..worker.contracts import WorkerError
            if isinstance(error, WorkerError):
                raise  # The Worker must settle control/authority outcomes using their original code.
            raise WebError('network_failed') from None
        if len(body)>self.config.max_response_bytes:raise WebError('response_too_large')
        self.bytes+=len(body)
        if 300<=status<400:raise WebError('redirect_blocked')
        if status in (401,403,429):raise WebError('access_control_blocked')
        if status>=500:raise WebError('server_failed')
        return status,mime,body

    def probe(self,website: str) -> dict:
        """Only robots metadata; this is not permission to extract or store site facts."""
        url=validate_url(website);host=urlsplit(url).hostname
        if self.origin and self.origin!=host:raise WebError('cross_origin_blocked')
        self.origin=host
        if host in self.robots:return {'robots_allowed':self.robots[host].can_fetch(self.config.user_agent,url)}
        status,mime,body=self._get(f'https://{host}/robots.txt')
        parser=RobotFileParser()
        if status==404:parser.parse(['User-agent: *','Disallow:'])
        elif status==200:
            if 'text/' not in mime:raise WebError('robots_invalid')
            text=body.decode('utf-8',errors='replace')
            if '<html' in text.lower():raise WebError('robots_invalid')
            parser.parse(text.splitlines())
        else:raise WebError('robots_unavailable')
        delay=parser.crawl_delay(self.config.user_agent) or parser.crawl_delay('*') or 0
        rate=parser.request_rate(self.config.user_agent)
        if rate:delay=max(delay,rate.seconds/rate.requests)
        if delay>10:raise WebError('robots_rate_requires_manual')
        self.robot_delays[host]=delay;self.robots[host]=parser
        return {'robots_allowed':parser.can_fetch(self.config.user_agent,url),'robots_http_status':status}

    def page(self,url: str) -> str:
        _, body = self._html_response(url)
        return body.decode('utf-8', errors='replace')

    def page_content(self, url: str) -> tuple[bytes, str | None]:
        """Return authorized HTML bytes and declared charset without another request."""
        mime, body = self._html_response(url)
        content_type = Message()
        content_type['Content-Type'] = mime
        return body, content_type.get_content_charset()

    def _html_response(self, url: str) -> tuple[str, bytes]:
        url=validate_url(url)
        if self.pages>=self.config.max_pages:raise WebError('page_limit')
        if urlsplit(url).hostname not in self.robots:self.probe(url)
        if not self.robots[urlsplit(url).hostname].can_fetch(self.config.user_agent,url):raise WebError('robots_denied')
        status,mime,body=self._get(url)
        if status!=200:raise WebError('page_not_available')
        if 'text/html' not in mime:raise WebError('non_html_page')
        self.pages+=1
        return mime, body
