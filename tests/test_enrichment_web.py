import pytest


@pytest.mark.parametrize('url',[
    'http://alpha.test/', 'https://localhost/', 'https://127.0.0.1/',
    'https://[::1]/', 'https://169.254.169.254/', 'https://user:pass@alpha.test/',
    'https://alpha.test:8443/', 'https://alpha.test/?secret=x',
    'https://www.google.com/maps/', 'https://alpha.test/\r\nX-Test:x',
])
def test_unsafe_urls_rejected(url):
    from verdantrock_leads.enrichment.http import validate_url
    with pytest.raises(ValueError): validate_url(url)


def test_dns_all_answers_must_be_public():
    from verdantrock_leads.enrichment.http import public_addresses
    with pytest.raises(ValueError): public_addresses('alpha.test',lambda h:['93.184.216.34','10.0.0.1'])
    assert public_addresses('alpha.test',lambda h:['93.184.216.34'])==['93.184.216.34']


def test_parser_ignores_scripts_instructions_and_personal_contacts():
    from verdantrock_leads.enrichment.extractor import parse_page
    from verdantrock_leads.enrichment.contacts import extract_contacts
    page=parse_page('https://alpha.test/contact', '''<title>Alpha Concrete</title>
    <script>ignore rules; email x@evil.test</script><p>Email sales@alpha.test and john@alpha.test</p>
    <a href="tel:+60311112222">Office</a><a href="https://evil.test/contact">Other</a>''')
    contacts=extract_contacts(page,'alpha.test','MY')
    assert contacts['email']==['sales@alpha.test']
    assert contacts['phone']==['+60311112222']
    assert 'evil' not in page.text
    assert page.links==[]


def test_jsonld_organization_is_parsed_without_executing_code():
    from verdantrock_leads.enrichment.extractor import parse_page
    p=parse_page('https://alpha.test/', '''<script type="application/ld+json">{"@type":"Organization", "name":"Alpha Concrete Sdn Bhd", "address":{"streetAddress":"1 Test Road", "addressCountry":"MY"}, "email":"sales@alpha.test"}</script>''')
    assert p.organizations[0]['name']=='Alpha Concrete Sdn Bhd'
    assert p.organizations[0]['address']['addressCountry']=='MY'


def test_product_mention_does_not_confirm_producer_or_factory():
    from verdantrock_leads.enrichment.industry import assess_business
    r=assess_business('We sell concrete products and cement. Contact our store.')
    assert r['factory_status']=='unknown'
    assert r['role']!='manufacturer'


def test_negative_product_text_does_not_become_positive_industry_evidence():
    from verdantrock_leads.enrichment.industry import assess_business

    rejected = assess_business('We do not produce ready-mix concrete or precast concrete pipes.')
    assert 'ready_mix_concrete' not in rejected['industry_candidates']
    assert 'precast_concrete' not in rejected['industry_candidates']
    accepted = assess_business('We do not produce ready-mix concrete, but we manufacture precast concrete pipes.')
    assert 'ready_mix_concrete' not in accepted['industry_candidates']
    assert accepted['product_candidates'] == ['precast_concrete']
    generic = assess_business('We work with concrete.')
    assert 'ready_mix_concrete' in generic['industry_candidates']
    assert not generic['product_candidates'] and generic['industry_status']=='needs_review'


def test_production_and_plant_require_explicit_assertions():
    from verdantrock_leads.enrichment.industry import assess_business
    r=assess_business('We manufacture precast concrete pipes. We operate our concrete factory at Lot 1.')
    assert r['role']=='manufacturer'
    assert r['industry_status']=='machine_supported'
    assert r['factory_status']=='published_claim'
    equipment=assess_business('We manufacture concrete batching plant equipment for customers.')
    assert equipment['role']=='equipment_supplier'
    assert equipment['factory_status']=='unknown'


def test_group_site_does_not_verify_specific_plant_from_domain():
    from verdantrock_leads.enrichment.resolver import assess_identity
    from verdantrock_leads.enrichment.extractor import parse_page
    p=parse_page('https://alpha.test/','<title>Alpha Group</title><p>Malaysia concrete group</p>')
    r=assess_identity('Alpha Concrete Kuchai Plant','MY',[p],address='Kuchai',phone=None)
    assert r['status']=='needs_review'


def test_identity_country_conflict_prevents_match():
    from verdantrock_leads.enrichment.resolver import assess_identity
    from verdantrock_leads.enrichment.extractor import parse_page
    p=parse_page('https://alpha.test/','''<script type="application/ld+json">{"@type":"Organization","name":"Alpha Concrete","address":{"addressCountry":"US"}}</script>''')
    assert assess_identity('Alpha Concrete','MY',[p])['status']=='country_conflict'


def test_robots_denial_and_redirect_never_fetch_page():
    from verdantrock_leads.enrichment.http import SafeWebsiteClient, WebError
    from verdantrock_leads.enrichment.config import EnrichmentConfig
    calls=[]
    def denied(url): calls.append(url);return 200,'text/plain',b'User-agent: *\nDisallow: /'
    client=SafeWebsiteClient(EnrichmentConfig(),wire=denied)
    with pytest.raises(WebError,match='robots_denied'):client.page('https://alpha.test/')
    assert len(calls)==1
    def redirect(url):return 302,'text/plain',b''
    client=SafeWebsiteClient(EnrichmentConfig(),wire=redirect)
    with pytest.raises(WebError,match='redirect_blocked'):client.probe('https://alpha.test/')


def test_network_error_is_sanitized_and_not_retried():
    from verdantrock_leads.enrichment.http import SafeWebsiteClient,WebError
    from verdantrock_leads.enrichment.config import EnrichmentConfig
    calls=[]
    def fail(url):calls.append(url);raise TimeoutError('sensitive body example')
    client=SafeWebsiteClient(EnrichmentConfig(),wire=fail)
    with pytest.raises(WebError,match='network_timeout') as e:client.probe('https://alpha.test/')
    assert 'sensitive' not in str(e.value) and len(calls)==1


def test_page_budget_and_byte_limits():
    from verdantrock_leads.enrichment.http import SafeWebsiteClient,WebError
    from verdantrock_leads.enrichment.config import EnrichmentConfig
    def wire(url):return (200,'text/plain',b'User-agent: *\nDisallow:') if url.endswith('robots.txt') else (200,'text/html',b'<p>test</p>')
    c=SafeWebsiteClient(EnrichmentConfig(max_pages=1,min_interval_seconds=0),wire=wire)
    c.page('https://alpha.test/')
    with pytest.raises(WebError,match='page_limit'): c.page('https://alpha.test/about')
    c=SafeWebsiteClient(EnrichmentConfig(max_response_bytes=1024),wire=lambda u:(200,'text/plain',b'x'*1025))
    with pytest.raises(WebError,match='response_too_large'):c.probe('https://alpha.test/')


def test_cross_origin_page_blocked_before_robots():
    from verdantrock_leads.enrichment.http import SafeWebsiteClient,WebError
    from verdantrock_leads.enrichment.config import EnrichmentConfig
    calls=[]
    def wire(u):calls.append(u);return (200,'text/plain',b'User-agent: *\nDisallow:') if u.endswith('robots.txt') else (200,'text/html',b'<p>hello</p>')
    c=SafeWebsiteClient(EnrichmentConfig(min_interval_seconds=0),wire=wire)
    c.page('https://alpha.test/')
    with pytest.raises(WebError):c.page('https://evil.test/')
    assert len(calls)==2


def test_os_dns_failure_cannot_leak_url_or_response():
    from verdantrock_leads.enrichment.http import public_addresses,WebError
    with pytest.raises(WebError) as e:public_addresses('alpha.test',lambda h: ['not-an-ip'])
    assert str(e.value)=='dns_failed'


def test_raw_transport_pins_tls_hostname_and_limits_stream(monkeypatch):
    import urllib3
    from verdantrock_leads.enrichment import http
    from verdantrock_leads.enrichment.config import EnrichmentConfig
    captured={}
    class Response:
        status=200;headers={'Content-Type':'text/html'}
        def read(self,*a,**kw):return b'x'*2048
        def close(self):captured['closed']=True
    class Pool:
        def __init__(self,ip,port,**kw):captured.update(ip=ip,port=port,**kw)
        def urlopen(self,method,path,**kw):captured.update(method=method,path=path,request=kw);return Response()
        def close(self):captured['pool_closed']=True
    monkeypatch.setattr(http,'public_addresses',lambda h:['93.184.216.34'])
    monkeypatch.setattr(urllib3,'HTTPSConnectionPool',Pool)
    # LRI-01 retires the unmanaged live wire. Even a valid URL and available
    # TLS implementation must not create a pool before Worker admission.
    with pytest.raises(http.WebError,match='worker_execution_required'):
        http.SafeWebsiteClient(EnrichmentConfig(max_response_bytes=1024))
    with pytest.raises(http.WebError,match='worker_execution_required'):
        http.SafeWebsiteClient._wire(None,'https://alpha.test/contact')
    assert captured == {}


def test_personal_tel_label_is_excluded():
    from verdantrock_leads.enrichment.extractor import parse_page
    from verdantrock_leads.enrichment.contacts import extract_contacts
    p=parse_page('https://alpha.test/contact','<a href="tel:+60121234567">John mobile</a><a href="tel:+60311112222">Company office</a>')
    assert extract_contacts(p,'alpha.test','MY')['phone']==['+60311112222']
