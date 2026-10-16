"""Semantic HTML and Organization JSON-LD only; scripts are never executed."""
from dataclasses import dataclass, field
from html.parser import HTMLParser
import json
import re
from urllib.parse import urljoin,urlsplit
from .http import validate_url


@dataclass
class Page:
    url: str
    title: str=''
    text: str=''
    links: list[str]=field(default_factory=list)
    organizations: list[dict]=field(default_factory=list)
    contact_links: list[str]=field(default_factory=list)


class _Parser(HTMLParser):
    def __init__(self,url):
        super().__init__(convert_charrefs=True);self.page=Page(url);self.parts=[];self.titles=[]
        self.hidden=0;self.in_title=False;self.jsonld=False;self.script=[]
        self.contact_anchor=None;self.contact_label=[]
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag=='script':self.jsonld=attrs.get('type','').lower()=='application/ld+json';self.script=[]
        if tag in ('script','style','noscript','iframe','svg','form'):self.hidden+=1
        if tag=='title':self.in_title=True
        if tag=='a' and not self.hidden:
            href=attrs.get('href','')
            if href.startswith('mailto:'):self.page.contact_links.append(href[:300]);return
            if href.startswith('tel:'):
                self.contact_anchor=href[:300];self.contact_label=[attrs.get('title',''),attrs.get('aria-label','')];return
            try:
                link=validate_url(urljoin(self.page.url,href))
                if urlsplit(link).hostname==urlsplit(self.page.url).hostname and re.search(r'about|product|service|contact|factor|facilit|company',urlsplit(link).path,re.I):
                    if link not in self.page.links and len(self.page.links)<20:self.page.links.append(link)
            except ValueError:pass
    def handle_endtag(self,tag):
        if tag=='a' and self.contact_anchor:
            label=' '.join(self.contact_label)
            if re.search(r'\b(?:office|company|sales|tel|telephone|phone|contact|general|switchboard|pejabat|syarikat|jualan)\b|总机|销售|公司电话',label,re.I) and not re.search(r'\b(?:personal|private|mobile|manager|director|mr|mrs|ms)\b|私人|个人|经理',label,re.I):
                self.page.contact_links.append(self.contact_anchor)
            self.contact_anchor=None;self.contact_label=[]
        if tag=='script' and self.jsonld:
            raw=''.join(self.script)
            if len(raw)<=50000:
                try:
                    value=json.loads(raw)
                    values=value if isinstance(value,list) else value.get('@graph',[value]) if isinstance(value,dict) else []
                    for obj in values[:20]:
                        if isinstance(obj,dict) and obj.get('@type') in ('Organization','Corporation','LocalBusiness','ContactPoint'):
                            self.page.organizations.append({k:v for k,v in obj.items() if k in ('name','legalName','url','address','telephone','email','description','contactPoint')})
                except (ValueError,RecursionError):pass
            self.jsonld=False;self.script=[]
        if tag in ('script','style','noscript','iframe','svg','form'):self.hidden=max(0,self.hidden-1)
        if tag=='title':self.in_title=False
        if tag in ('p','div','li','h1','h2','h3','br','tr'):self.parts.append('\n')
    def handle_data(self,data):
        if self.contact_anchor:self.contact_label.append(data)
        if self.jsonld:self.script.append(data)
        if not self.hidden:
            self.parts.append(data)
            if self.in_title:self.titles.append(data)


def parse_page(url: str,html: str) -> Page:
    parser=_Parser(validate_url(url));parser.feed(html[:1048576])
    parser.page.title=re.sub(r'\s+',' ',' '.join(parser.titles)).strip()[:500]
    parser.page.text=re.sub(r'[ \t]+',' ',' '.join(parser.parts)).strip()[:100000]
    return parser.page
