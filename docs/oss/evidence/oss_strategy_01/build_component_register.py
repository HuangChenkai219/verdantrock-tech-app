"""Create planning metadata from explicitly reviewed historical evidence.

No network, imports of candidates, dependency installation, or business writes.
Historical versions below are not claims about the latest upstream releases.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
OUT = Path(__file__).resolve().parent
HISTORY = 'docs/acceptance/oss/OSS-01.1_ACCEPTANCE_REPORT.md'
# repo | historical version | licence | technical fit | adoption | reuse | value | risk/condition | Windows | Python
DATA = '''gosom/google-maps-scraper|1.18.2|MIT|B|D|source study only|business result export and extraction patterns|Google Maps data/website terms are not granted by MIT or internal use; duplicate control plane|Go deployment not tested here|separate process; no Python binding verified
omkarcloud/google-maps-scraper|UNKNOWN|MIT repository only|C|D|no adoption|potential business search UI|runtime source not established; downloaded product cannot be presumed open source|NOT RUN|NOT RUN
pluggedspace/ProspectFinder|UNKNOWN|Apache-2.0|C|D|no adoption|lead workflow ideas|maturity and stable integration evidence insufficient|NOT RUN|NOT RUN
jqaisystems/outreachiq|UNKNOWN|MIT|B|D|no platform takeover|API-driven business search|commercial Google API rights/fees and duplicate application logic|NOT RUN|backend compatibility NOT RUN
malharlakdawala/blitzapi-opensource|UNKNOWN|MIT repository; commercial API separate|B|D|no adoption|B2B workflow ideas|Blitz data/API rights are separate; no internal need established|NOT RUN|NOT RUN
crawlab-team/crawlab|0.6.3|BSD-3-Clause|C|D|no scheduler takeover|distributed scraping UI|historical maintenance concern and second worker authority/deployment overhead|server stack; NOT RUN|service integration only; NOT RUN
scrapy/scrapy|2.20.0|BSD-3-Clause|B|B|local parsing API or small source reuse first|HTML extraction, item pipelines and parser error handling|Python3.14/dependency regression pending; built-in retries/network must remain behind project fence|upstream Windows support; current project NOT RUN|historical >=3.11; cp314 integration NOT RUN
apify/crawlee|3.18.2|Apache-2.0|B|C|alternative isolated parser/browser component|request queue and browser parsing primitives|Node runtime and competing queue/retry authority; only needed primitives considered|NOT RUN|Node service boundary; not native Python
apify/crawlee-python|1.11.2|Apache-2.0|B|B|alternative parsing component|Python scraping primitives|no second request queue; dependency and Python3.14 checks before use|NOT RUN|historical >=3.10; project NOT RUN
microsoft/playwright|1.65.1|Apache-2.0|A|B|browser primitive only if static parsing insufficient|rendered page extraction|browser payload/resource cost and site rights; no CAPTCHA/access-control evasion|upstream Windows support; project NOT RUN|Python binding version must be separately pinned; NOT RUN
unclecode/crawl4ai|0.9.5|Apache text plus attribution conditions in historical report|B|C|defer pending actual need|structured extraction|extra attribution scope, browser/LLM dependencies and security review|NOT RUN|Python3.14 NOT RUN
firecrawl/firecrawl|2.11.0 historical API snapshot|AGPL; individual parts require scope check|B|C|defer service integration|self-hosted extraction API|AGPL modified network interaction obligations; heavy services and historical advisory applicability unresolved|server deployment; NOT RUN|HTTP boundary; project NOT RUN
omkarcloud/botasaurus|4.0.97 setup snapshot|MIT|B|C|defer browser helper reuse|browser automation helpers|maintenance concentration, dependencies, anti-access-restriction use not authorised|NOT RUN|Python3.14 NOT RUN
scrapinghub/portia|UNKNOWN archived|BSD-3-Clause|D|D|no adoption|historical visual scraping|archived, obsolete stack and maintenance cost|NOT RUN|obsolete stack; NOT RUN
OvertureMaps/overturemaps-py|2.1.1|MIT code; data licences separate|B|B|pin minimal local Reader/Writer source or API|generic stream reading/writing and schema handling|strict bbox differs; CLI fonts/STAC/network/retries not automatically needed or authorised|historical cp314 offline tests only|2.1.1 local Reader/Writer evidence; whole project NOT RUN
duckdb/duckdb|2.0.0 historical research; tested candidate 1.5.6|MIT plus bundled dependency conditions|B|C|optional SQL query engine|large Parquet filtering/aggregation; not a budget ledger|1.5.6 GeoParquet conversion flag/WKB/CRS conditions; native closure and full app integration incomplete|historical 1.5.6 Windows cp314 evidence only|1.5.6 candidate tested; not production dependency
apache/arrow|26.0.1 candidate; 23.0.1 production|Apache-2.0 plus third-party licences|A|C|retain existing Dataset API; evaluate fixed candidate separately|Parquet decode, projection and bounded batches already partly reused|23.0.1 known CVE; 26.0.1 conflicts with production <24; actual native security/closure and strict build proof conditions remain|23.0.1 production metadata; candidate offline Windows cp314 evidence|Python3.14.5; limited original function evidence, not complete application regression
osmcode/pyosmium|4.3.2 historical research|BSD-2-Clause plus native dependency conditions|A|C|retain optional PBF parser component|OSM PBF parsing|actual installed optional version and cp314 binary compatibility not established; ODbL data separate|native wheel availability/project use NOT RUN|production optional osmium>=4.3,<5; installed version UNKNOWN
osmcode/osmium-tool|1.19.0|GPL-3.0 version scope to verify|A|C|optional preprocessing executable only if justified|PBF filtering and file operations|Windows deployment, actual GPL mode and toolchain cost; no need to replace existing Pyosmium by default|NOT RUN|external executable; N/A Python ABI
alltheplaces/alltheplaces|UNKNOWN|MIT spiders; published data CC0 claim scoped historically|B|C|selected legal source parsers only|store-locator extraction patterns|historical Python<3.12 conflict; site rights/proxies and construction-industry coverage unproven|NOT RUN|historical >=3.11,<3.12 conflicts with current3.14
dedupeio/dedupe|3.0.3 project snapshot|MIT|B|C|alternative entity candidate matching|supervised entity linkage|native dependencies/maintenance and cp314 unknown; never replace UEN or review authority|NOT RUN|Python3.14/native wheels NOT RUN
moj-analytical-services/splink|5.0.0|MIT; optional GPL components separate|B|B|probabilistic candidate generation with review|cross-source entity matching|labelled representative data, false merges, DuckDB backend and optional dependency choices require tests|NOT RUN|Python3.14 NOT RUN
OpenRefine/OpenRefine|3.10.1|BSD-3-Clause|A|B|optional manual offline cleaning tool|human review and clustering|Java service/resources and data export/import mapping; not authoritative identity writer|upstream Windows distribution; project NOT RUN|external Java tool; N/A Python ABI
openvenues/libpostal|1.1|MIT code; models/training data separate|B|C|defer until address evidence justifies|international address parsing|large models, Windows build difficulty and model rights|NOT RUN; native build risk|binding/version UNKNOWN
daviddrysdale/python-phonenumbers|9.0.43 release-preparation snapshot|Apache-2.0|A|B|field parsing/normalisation component|phone formatting/validation|formal release/commit pin and representative country cases required; number validity not company identity|pure Python expectation; project NOT RUN|Python3.14 NOT RUN
arthurdejong/python-stdnum|2.2|LGPL-2.1-or-later|A|C|selected identifier validation only|standard number parsing/check digits|actual LGPL mode/files and country semantics must be checked; not proof of registered company|NOT RUN|Python3.14 NOT RUN
agronholm/apscheduler|3.11.3|MIT|A|B|time calculation helper only if duplicate logic demonstrated|trigger calculation|no replacement of original scheduler/slots/receipts; not worth adding if no measured benefit|NOT RUN|Python3.14 NOT RUN
PrefectHQ/prefect|3.9.3|Apache-2.0|A|D|no Worker takeover|workflow operations in other deployments|second control plane, state authority and server overhead exceed current need|server stack; NOT RUN|current app integration NOT RUN
dagster-io/dagster|1.13.30|Apache-2.0|A|D|no Worker takeover|asset orchestration in other deployments|second scheduling/state plane and operational cost; current need absent|server stack; NOT RUN|current app integration NOT RUN
dlt-hub/dlt|1.32.0|Apache-2.0|B|B|selected reading/schema mapping primitives|standard data ingestion transforms|do not activate automatic destination writes/retries outside BusinessIngress/fence|NOT RUN|Python3.14 NOT RUN
ckan/ckanapi|4.11|MIT|A|B|connector only for verified official CKAN source|standard CKAN pagination/metadata|no confirmed source requirement; real API/source rights need independent approval|NOT RUN|Python3.14 NOT RUN
dgunning/edgartools|6.2.0|MIT|B|B|SEC-specific optional connector|US filing metadata|SEC coverage differs from all-company registry; fair-access rules, cache and outbound gate|NOT RUN|Python3.14 NOT RUN
airbytehq/airbyte|2.0.0 historical API snapshot|Elastic-2.0 root; some individual components MIT|B|D|no platform takeover; specific file review if future need|connector catalogue|source-available scope not uniformly OSS; service cost, automatic writes and licence scope|heavy service; NOT RUN|connector-specific; NOT RUN'''

rows = []
for line in DATA.splitlines():
    repo, version, licence, technical, adoption, reuse, value, risk, windows, python = line.split('|')
    rows.append(dict(project=repo, github='https://github.com/'+repo,
        version=version, commit='UNKNOWN', version_evidence='historical OSS-01.1 research; not refreshed latest release',
        technical_grade=technical, adoption_grade=adoption, reuse_mode=reuse,
        technical_value=value, security_and_conditions=risk, windows_compatibility=windows,
        python_compatibility=python, integration_difficulty='LOW' if repo in ['apache/arrow','daviddrysdale/python-phonenumbers','ckan/ckanapi'] else 'MEDIUM_OR_HIGH_PENDING_EXACT_SCOPE',
        license_review=dict(identity=licence, scope='project-level historical screening; exact copied files and actual dependencies require binding',
            internal_obligations='Retain actual licence/copyright/required NOTICE and change provenance; evaluate covered work, copy transfer and network interaction for the pinned version; source/data/API rights remain separate'),
        integration_authorized=False, evidence=[HISTORY]))

extras = [
 ('shapely/shapely','2.2.0 production metadata','BSD-3-Clause; GEOS LGPL separately','A','A','retain existing geometry component','existing geometry processing; no custom geometry engine','actual GEOS licence/linking obligations and security remain scoped to deployed binary'),
 ('rapidfuzz/RapidFuzz','3.14.6 production metadata','MIT','A','A','retain existing similarity component','existing fuzzy string matching; not company identity','false-merge controls, UEN and human review remain authoritative'),
 ('maplibre/maplibre-gl-js','6.18.0 historical OSS-01.0 snapshot','BSD-3-Clause','A','B','future map rendering component','rendering; not data acquisition','WebView2/WebGL/resources and tile/data rights require scoped tests'),
 ('pwaller/pyfiglet','1.0.4 isolated candidate metadata','MIT code; individual font rights separate','A','D','do not add CLI banner dependency without need','ASCII banners have no material data-reading value','571 font paths: latest rights projection 9 PASS/55 CONDITIONAL/507 UNKNOWN; none presumed excluded from a future package'),
]
for repo, version, licence, tech, adopt, reuse, value, risk in extras:
    rows.append(dict(project=repo, github='https://github.com/'+repo,version=version,commit='UNKNOWN',
        version_evidence='local package METADATA or historical report as labelled', technical_grade=tech,
        adoption_grade=adopt,reuse_mode=reuse,technical_value=value,security_and_conditions=risk,
        windows_compatibility='existing local metadata only; no new runtime test',
        python_compatibility='production metadata Requires-Python >=3.11' if repo in ['shapely/shapely','rapidfuzz/RapidFuzz'] else 'NOT RUN / non-Python renderer as applicable',
        integration_difficulty='LOW_EXISTING' if repo in ['shapely/shapely','rapidfuzz/RapidFuzz'] else 'MEDIUM_PENDING_SCOPE',
        license_review=dict(identity=licence,scope='separate code and assets/native dependencies',internal_obligations='preserve exact licence/copyright and changes; check actual copy/link/network scenario'),
        integration_authorized=False,evidence=['docs/acceptance/oss/OSS-01.0_ACCEPTANCE_REPORT.md',
           'docs/acceptance/oss/OSS-01.2-R3-04-01_ACCEPTANCE_REPORT.md'] if repo=='pwaller/pyfiglet' else ['docs/acceptance/oss/OSS-01.0_ACCEPTANCE_REPORT.md','pyproject.toml']))

arrow = next(x for x in rows if x['project']=='apache/arrow')
arrow['commit']='9e5d6978e9acf372cc989aaaf94e863fe8582c90'
arrow['commit_scope']='candidate 26.0.1 only; production 23.0.1 commit not established here'
arrow['version_evidence']='R2 fixed wheel and R3-01 source/workflow provenance'
arrow['evidence'] += ['docs/acceptance/oss/OSS-01.2-R3-01_ACCEPTANCE_REPORT.md',
                      'docs/acceptance/oss/OSS-01.2-R3-02_ACCEPTANCE_REPORT.md']
for repo in ['duckdb/duckdb','OvertureMaps/overturemaps-py']:
    row=next(x for x in rows if x['project']==repo)
    row['version_evidence']='fixed versions in R2 offline candidate lock; historical latest research is not selected runtime'
    row['evidence'] += ['docs/oss/evidence/oss_01_2_r2/fixed-requirements.lock',
                       'docs/acceptance/oss/OSS-01.2-R2_COMPATIBILITY_DECISION.md']

for row in rows:
    licence=row['license_review']['identity']
    obligations=['Record the pinned files, original licence/copyright, source and changes; independently check data/API/asset rights.']
    if 'AGPL' in licence:
        obligations.append('For a modified covered version, evaluate section 13 for remote users, including employees; provide Corresponding Source access when applicable. Do not assume all independent business code is covered.')
    elif 'LGPL' in licence:
        obligations.append('Identify exact LGPL version, library boundaries and modifications. For applicable copy transfer/linking modes, verify corresponding library source, notices and user replacement/relink rights; internal use is not a blanket exception.')
    elif 'GPL' in licence:
        obligations.append('Distinguish private same-organisation use from conveying covered copies outside it; if conveying, comply with exact GPL version and covered-source obligations. Internal-only use does not require public release merely because code is modified.')
    if 'Apache' in licence:
        obligations.append('Retain licence and applicable notices; identify modified files. Apply section 4 NOTICE/copyright conditions when distributing copies; no trademark permission implied.')
    if 'MIT' in licence:
        obligations.append('Keep the applicable copyright and full permission/disclaimer text with copied covered code or substantial portions; package-level MIT does not grant independent data/font rights.')
    if 'BSD' in licence:
        obligations.append('Retain the applicable copyright, conditions and disclaimer; satisfy non-endorsement terms where present when using supplied names/claims.')
    if 'Elastic' in licence:
        obligations.append('Review the actual file-specific Elastic-2.0 restrictions and notices; do not relabel all repository files as MIT or uniformly open source.')
    row['license_review']['internal_obligations']=obligations
    row['upstream_latest_version']='NOT REFRESHED in this planning task; see labelled historical snapshot'
    row['new_runtime_tests']='NOT RUN'

register=dict(schema_version='1.0',task='OSS-STRATEGY-01',date='2026-11-17',
    purpose='Forward internal-use planning; not a production dependency lock, complete SBOM, or adoption authorisation',
    coverage='33 historical OSS-01.1 candidates plus four relevant existing/adjacent components; not a renewed whole-project CRM/ELN selection',
    grade_definitions={'A':'mature/direct fit','B':'adaptation required','C':'unresolved security, compatibility or licence condition','D':'unsuitable for current scope'},
    historical_A_to_E_not_relabelled=True,components=rows)
target=ROOT/'docs/oss/component-evaluation.json'
target.write_text(json.dumps(register,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
counts={grade:sum(x['adoption_grade']==grade for x in rows) for grade in 'ABCD'}
(OUT/'component-summary.json').write_text(json.dumps(dict(count=len(rows),adoption_grades=counts,
    confirmed_source_commits=sum(x['commit']!='UNKNOWN' for x in rows),no_installation_or_integration=True),indent=2)+'\n',encoding='utf-8')
print(json.dumps(dict(components=len(rows),adoption_grades=counts)))
