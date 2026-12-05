"""Reproduce the official-document research catalog; no supplier API calls."""
from pathlib import Path
import yaml

def build():
    providers=[]
    def add(id,name,website,docs,countries,types,features,rights,commercial,retention,price,trial,freshness,questions,evidence,values,recommend=False):
        keys=['manufacturers','facilities','industry_filter','websites','public_business_phone','generic_business_email','bulk_query']
        scores={k:dict(value=v,rationale=reason,evidence_url=url) for k,(v,reason,url) in zip(
            ['industry','identity','rights','countries','api','cost'],values)}
        providers.append(dict(id=id,name=name,website=website,api_docs=docs,countries=countries,data_types=types,
            **dict(zip(keys,features)),commercial_internal=commercial,b2b_prospecting=rights[0],crm_storage=rights[1],csv_export=rights[2],
            retention=retention,pricing=price,trial=trial,freshness=freshness,license_status='research_only_disabled',
            questions=questions,evidence_urls=evidence,scores=scores,enabled=False,recommend_investigation=recommend,checked_at='2026-10-12'))
    sg='https://data.gov.sg/collections/2/view';sgl='https://data.gov.sg/open-data-licence';sga='https://guide.data.gov.sg/developer-guide/dataset-apis/search-and-filter-within-dataset'
    add('sg_acra','ACRA corporate entities / data.gov.sg','https://data.gov.sg/',sga,'SG only','Legal entity, UEN, registration status, registered office, SSIC',
        ['SSIC activity may include manufacturers; actual production requires independent evidence','No physical factory guarantee',
         'SSIC and activity descriptions; map local classification first','Not in verified 53-column entity dataset','Not in verified dataset','Not in verified dataset','Monthly CSV; bounded datastore search API'],
        ['permitted','permitted','permitted'],'permitted','Eligible nonpersonal licensed fields: perpetual licence, attribution/date required; personal data and unlicensed third-party rights excluded',
        'Open data free','Public API testing possible without key; production key recommended','Monthly collection; verified dataset September 2026',
        ['Confirm each field is covered; exclude personal data','Validate concrete/precast SSIC mapping and registry-to-facility links','No contact acquisition permission inferred'],
        [sg,sgl,sga,'https://data.gov.sg/datasets/d_300ddc8da4e8f7bdc1bfc62d0d99e2e7/view'],
        [(2,'Activity classification useful; registration does not prove production',sg),(4,'Official UEN/name/status/address, no contacts',sg),
         (4,'Perpetual commercial reuse for licensed nonpersonal information only',sgl),(3,'SG strong; MY absent',sg),
         (5,'Official REST search/filter API',sga),(5,'Free open data',sgl)],True)
    bca = 'https://data.gov.sg/datasets/d_dcda79be4aded5f9e769b8e23ff69b47/view'
    crs = ('https://www1.bca.gov.sg/growth-and-transformation/procurement/'
           'registration-of-built-environment-firms/contractors-registration-system-crs/')
    add('sg_bca_contractors', 'BCA Listing of Registered Contractors / data.gov.sg', bca, sga, 'SG only',
        'Proposed projection: uen_no, workhead, grade, expiry_date; directory evidence keyed to independently verified legal entity',
        ['Selected workheads indicate registration scope; verify current activities independently',
         'Published address does not establish a factory, workplace, or currently operating site',
         'BCA workhead and grade indicate contractor registration; separate from SSIC',
         'No official company website field in this dataset',
         'tel_no is outside the proposed projection',
         'No email field in this dataset',
         'Official Datastore Search supports field projection; prefer exact UEN and bounded pagination after admission'],
        ['unknown', 'unknown', 'unknown'], 'permitted',
        'Singapore Open Data Licence 1.0 applies to eligible nonpersonal data; attribution requires dataset, access date, source and licence link',
        'Free open data; no local request budget approved', 'Research only; first real request requires a scoped Worker and Owner approval',
        'Catalog lists July 2025 to January 2026; update published 12 January 2026',
        ['Review exact UEN, workhead, grade and expiry fields, eligibility, purpose and retention before creating a grant',
         'Exclude tel_no, additional_info, address components and company_name from the initial projection',
         'Reconcile UEN by independent registry evidence; an expiry date alone does not prove current status',
         'Keep BCA industry-directory evidence separate from company website evidence; CRM use and export require separate approval'],
        [bca, crs, sgl, sga, 'https://data.gov.sg/privacy-and-terms'],
        [(3, 'Official workheads are useful scoped construction signals', crs),
         (4, 'Official directory provides UEN; independent identity check still required', bca),
         (4, 'Commercial reuse permitted for licensed nonpersonal data with required attribution', sgl),
         (3, 'Official Singapore directory; other countries outside scope', bca),
         (5, 'Official REST search API documents field projection and filtering', sga),
         (5, 'Source dataset is offered under the royalty-free Open Data Licence', bca)])
    providers[-1]['checked_at'] = '2026-12-05'
    k='https://us.kompass.com/l/terms-of-use';kp='https://www.solutions.kompass.com/our-products-services/sales-marketing-solutions/easybusiness/';ka='https://www.solutions.kompass.com/our-products-services/sales-marketing-solutions/crms-apps/'
    add('kompass','Kompass EasyBusiness / contracted data API','https://www.kompass.com/',ka,'Global product; exact MY/SG subscribed coverage unknown','B2B companies, activities, products, professional contacts',
        ['Yes, manufacturing directory','Some industrial company data; facility granularity contract dependent','Detailed activity/product classification',
         'Product claims company websites','Business phones advertised; quality unverified','Emails advertised; generic inbox vs named-person unknown',
         'Licensed export credits and CRM options; automated site robots prohibited'],
        ['contract_required','contract_required','contract_required'],'contract_required','Export and internal use bounded by subscription; post-termination CRM retention unknown; enriched mobiles have bulk-export restriction',
        'Subscription/export credits, quote','Site advertises 14-day trial; current eligibility and dataset scope require confirmation','Regular updates advertised; per-record SLA unknown',
        ['Written B2B prospecting + API + internal CRM + CSV rights for MY/SG','Retention after cancellation, deletion and derived evidence rights',
         'Generic business email filter and manufacturer/factory distinction','Trial/export costs and overage disabled'],[k,kp,ka],
        [(4,'Manufacturing/product filters align with demand',kp),(4,'Company and professional contact product',kp),
         (None,'CRM/export offered; exact contract and retention unverified',k),(None,'MY/SG coverage not independently measured',kp),
         (3,'Official custom CRM/API offering, detailed schema gated',ka),(None,'Quote and credits unknown',kp)],True)
    oc='https://opencorporates.com/legal-information/self-service-api-terms-of-service/';oa='https://api.opencorporates.com/documentation/API-Reference';op='https://opencorporates.com/pricing/'
    add('opencorporates','OpenCorporates paid corporate API','https://opencorporates.com/',oa,'Many jurisdictions; MY/SG current fields and freshness must be checked','Legal company, registration number, jurisdiction, address, industry codes, links and provenance',
        ['Industry codes may include manufacturers','Registry address is not factory evidence','Industry code filter where covered','Not a guaranteed field',
         'Not guaranteed','Not guaranteed','API quotas by plan; max 5 queries/sec in terms'],
        ['contract_required','contract_required','contract_required'],'contract_required','Fixed-term internal licence; restricted_for_marketing records prohibited for marketing; post-term retention needs written confirmation',
        'Essentials GBP225/month or GBP2250/year; 500 calls/month and 200/day (public page)','Free API intended for qualifying open/public-benefit reuse; not assumed valid for proprietary corporate CRM',
        'Registry/jurisdiction dependent timestamps',
        ['MY/SG coverage and industry code completeness','Exclude restricted_for_marketing records','Explicit prospecting, CRM export/retention/derived data grant; disable surge charges'],
        [oc,oa,op,'https://opencorporates.com/legal/licence/'],
        [(2,'Registry codes weak physical manufacturing evidence',oa),(4,'Registration identity/provenance rich',oa),
         (None,'Subscription and marketing restriction govern use',oc),(None,'MY/SG coverage unknown',oa),
         (5,'Official documented REST API',oa),(1,'GBP225 entry subscription exceeds existing experimental budget',op)])
    f='https://foursquare.com/legal/terms/apilicenseagreement/';fa='https://docs.foursquare.com/fsq-developers-places/reference/place-search';fp='https://docs.foursquare.com/developer/reference/upcoming-changes'
    add('foursquare_api','Foursquare ordinary Places API PAYG','https://foursquare.com/',fa,'Global POI; target manufacturing coverage unverified','Place/POI, categories, location; no legal entity identity guarantee',
        ['May contain manufacturers; unverified','POI is not verified facility','Category/query search, no guaranteed concrete precision','website response field','tel response field','No generic email field verified','Per-query limit 50, batch services separate'],
        ['denied','denied','unknown'],'contract_required','Ordinary API clause 2.5.4 prohibits contacting businesses as prospective customers; no B2B CRM authorization inferred',
        'Official June 2026 rate change: 500 free Pro calls; next tier USD15/1000; field/product eligibility to check',
        'Free calls do not override purpose restrictions','API current POI; per-field freshness/accuracy unverified',
        ['Confirm contract applicable to new API product; ordinary prospecting denied','Alternative enterprise authorization must explicitly allow lead generation'],[f,fa,fp],
        [(1,'POI fields weak production evidence',fa),(2,'Place fields lack registry identity',fa),(0,'Explicit ordinary prospecting prohibition',f),
         (None,'MY/SG target coverage untested',fa),(5,'Official REST parameters documented',fa),(4,'Public low-volume rates; product caveats',fp)])
    fe='https://foursquare.com/legal/terms/eula/'
    add('foursquare_enterprise','Foursquare enterprise Places data authorization','https://foursquare.com/',None,'Contract dependent','Enterprise licensed POI dataset',
        ['Unknown exact target coverage','Unknown facility granularity','Contract dependent','Contract dependent','Contract dependent','Unknown','Contract dependent API or data delivery'],
        ['contract_required','contract_required','contract_required'],'contract_required','Enterprise EULA requires express subscription lead-generation grant; continued use after term prohibited unless authorized',
        'Contact sales','Unknown','Contract dependent',
        ['Written lead-generation authorization, retention, CRM and CSV','MY/SG industrial facility sample, generic contacts and source provenance'],[fe],
        [(None,'No authorized target sample',None),(None,'Product fields contract dependent',None),(None,'Express authorization required',fe),
         (None,'Contract scope unknown',None),(None,'Exact delivery API unknown',None),(None,'Quote unknown',None)])
    dh='https://www.dnb.com/content/dnb-marketing-website/language-masters/en_gb/home/products/hoovers-essentials.html';dt='https://hoovers-everywhere.dnb.com/Terms.html'
    add('dnb','D&B Hoovers / Direct+ (separate product contracts)','https://www.dnb.com/','https://developer.dnb.com/','Global product advertised; MY/SG coverage and entitlements unknown','B2B company/contact, company identifiers; Direct+ distinct from Hoovers',
        ['Industry filtering advertised','Factory identity not guaranteed','Industry filters advertised; exact taxonomy unknown','Company data product; scope needs sample',
         'Direct business phones advertised','Emails advertised; role inbox vs personal unknown','CRM integrations/API product separate subscriptions'],
        ['contract_required','contract_required','contract_required'],'contract_required','Do not conflate products: Hoovers Everywhere terms require copies/extracts destroyed on termination; Direct+ or Essentials retention unknown',
        'Subscription/credits, quote; no reliable current price extracted','Product/region dependent; not activated','Commercial updates advertised; individual fields unknown',
        ['Specify product: Direct+ vs Essentials vs Everywhere','B2B + CRM + CSV + post-term retention written grant',
         'MY/SG manufacturing sample, generic contacts; no personal enrichment unless separately authorized'],[dh,dt,'https://developer.dnb.com/'],
        [(3,'B2B industry search product',dh),(4,'Company/contact information advertised, not verified',dh),
         (None,'Product-specific contracts and deletion restrictions',dt),(None,'MY/SG measured coverage unavailable',dh),
         (None,'Developer page requires JS; exact endpoint/schema unverified',None),(None,'Quote unknown',None)])
    ch='https://www.gov.uk/guidance/companies-house-data-products';cha='https://developer.company-information.service.gov.uk/';chl='https://developer.company-information.service.gov.uk/developer-guidelines/'
    add('uk_companies_house','UK Companies House company data / API','https://www.gov.uk/government/organisations/companies-house',cha,'UK only; not current MY/SG pilot','Company number, registered office, SIC, status, accounts metadata',
        ['SIC registered activity only','No factory proof','SIC can filter, physical manufacturing unconfirmed','Not guaranteed in company profile','Not provided in reviewed basic product','Not provided in reviewed basic product','Free monthly CSV snapshot; API key, 600 requests/5min'],
        ['unknown','unknown','unknown'],'unknown','Crown/open data context; verify dataset-specific reuse notice before granting field permissions; personal data exclusion remains',
        'Basic product and API free','Free developer registration','API live registry; bulk monthly',
        ['Verify applicable exact dataset licence, attribution and personal-field exclusions','UK outside current pilot and configured seed countries'],[ch,cha,chl],
        [(2,'SIC classification indirect',ch),(4,'Official registry identity, no contacts',ch),(None,'Exact dataset licence not verified this pass',None),
         (0,'No MY/SG domestic coverage',ch),(5,'Documented official REST API',cha),(5,'Free basic company product',ch)])
    ci='https://www.cidb.gov.my/eng/ibs/';cd='https://smart.cidb.gov.my/en-GB/orange-e-book';ct='https://www.cidb.gov.my/eng/'
    add('my_cidb','Malaysia CIDB IBS / Orange e-Book official industrial directory','https://www.cidb.gov.my/',None,'MY only','Certified IBS manufacturer and supplier/distributor/agent categories; precast product groups',
        ['Explicit certified manufacturer category','IBS production certification useful; verify specific plant/location','Precast Concrete and Blockwork groups; not all six target industries',
         'Unknown as structured field','Public directory displays business phones; bulk rights unknown','Displayed emails can be named-person; generic inbox unverified','No public licensed bulk/API specification verified'],
        ['unknown','unknown','unknown'],'unknown','Official publication is not an open-data licence; permission for systematic reuse/CRM/export and update/retention unknown',
        'Public viewing; licensed data access price unknown','Public directory; no API trial verified','IBS page references October 2022 lists; current directory per-record updates unknown',
        ['Ask CIDB for licensed small structured manufacturer extract and CRM/CSV rights','Current certification expiry, manufacturer vs supplier flag and plant address',
         'Company-owned role contacts only; retention and updates'],[ci,cd,ct],
        [(4,'Official precast manufacturer certification aligns with target',ci),(3,'Manufacturer/supplier distinction; no legal/factory crosswalk',ci),
         (None,'No verified commercial CRM reuse grant',None),(3,'MY coverage; no SG',ci),
         (0,'No licensed public API verified',cd),(None,'Price of permitted reuse unknown',None)],True)
    return dict(weights=dict(industry=.30,identity=.20,rights=.20,countries=.15,api=.10,cost=.05),providers=providers)

if __name__=='__main__':
    Path('config/b2b_providers.yaml').write_text(yaml.safe_dump(build(),allow_unicode=True,sort_keys=False),encoding='utf-8')
