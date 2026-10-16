"""Conservative public business contacts; syntax checks never imply reachability."""
import re
from urllib.parse import urlsplit
from .extractor import Page

BUSINESS_PREFIXES={'info','sales','contact','enquiry','enquiries','inquiry','inquiries','office','admin','general','support','marketing','commercial','hello','export','business'}


def valid_email(value: str,host: str) -> bool:
    if len(value)>254 or not re.fullmatch(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,63}',value):return False
    local,domain=value.lower().split('@')
    return local.split('+')[0] in BUSINESS_PREFIXES and domain==host.removeprefix('www.').lower()


def normalize_phone(value: str,country: str) -> str | None:
    if re.search(r'[A-Za-z]',value) or len(value)>60:return None
    compact=re.sub(r'[\s().-]','',value)
    if compact.startswith('00'):compact='+'+compact[2:]
    if country=='MY' and compact.startswith('0'):compact='+60'+compact[1:]
    if not re.fullmatch(r'\+[1-9]\d{7,14}',compact):return None
    if country=='MY' and not re.fullmatch(r'\+60\d{8,10}',compact):return None
    return compact


def extract_contacts(page: Page,host: str,country: str) -> dict:
    text=page.text
    raw_emails=re.findall(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,63}',text)
    raw_phones=[]
    for link in page.contact_links:
        if link.startswith('mailto:'):raw_emails.append(link[7:].split('?')[0])
        if link.startswith('tel:'):raw_phones.append(link[4:])
    for o in page.organizations:
        for obj in [o,*([o['contactPoint']] if isinstance(o.get('contactPoint'),dict) else o.get('contactPoint',[]) if isinstance(o.get('contactPoint'),list) else [])]:
            if not isinstance(obj,dict):continue
            if isinstance(obj.get('email'),str):raw_emails.append(obj['email'].removeprefix('mailto:'))
            if isinstance(obj.get('telephone'),str):raw_phones.append(obj['telephone'])
    for line in text.splitlines():
        if re.search(r'\b(?:tel|telephone|phone|office|sales|电话|电话总机)\b',line,re.I):
            raw_phones.extend(re.findall(r'(?:\+|00|0)\d[\d ()-]{6,25}\d',line))
    return {'email':sorted({e.lower() for e in raw_emails if valid_email(e,host)})[:5],
            'phone':sorted({p for r in raw_phones if (p:=normalize_phone(r,country))})[:5],
            'validation':'syntax_and_official_domain_only','delivery_verified':False,'domain_dns_verified':False}
