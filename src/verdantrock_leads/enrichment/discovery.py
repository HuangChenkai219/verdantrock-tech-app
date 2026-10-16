"""Website discovery adapters; no search engine scraping or Google content."""
from dataclasses import dataclass
from typing import Protocol
from ..cleaning import website_domain
from .http import validate_url


@dataclass(frozen=True)
class WebsiteCandidate:
    url: str
    provider: str
    identity_status: str='pending'


class WebsiteDiscovery(Protocol):
    def discover(self,company) -> list[WebsiteCandidate]: ...


class ExistingWebsiteDiscovery:
    def discover(self,company) -> list[WebsiteCandidate]:
        if not company.website:return []
        url=company.website
        if url.startswith('http://'):url='https://'+url[7:]
        elif '://' not in url:url='https://'+url
        try:return [WebsiteCandidate(validate_url(url),'overture')]
        except ValueError:return []


class ManualWebsiteDiscovery:
    def __init__(self,url: str):self.url=validate_url(url)
    def discover(self,company) -> list[WebsiteCandidate]:return [WebsiteCandidate(self.url,'manual')]
