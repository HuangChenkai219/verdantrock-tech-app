from verdantrock_leads.multi_source.http import Transport
from verdantrock_leads.multi_source.usage import UsageLedger
from verdantrock_leads.multi_source.config import Limits


def test_transport_records_only_numeric_resource_metadata(tmp_path):
    body=b'{"elements":[]}'
    class Response:
        status_code=200
        headers={}
        def iter_content(self,chunk_size):yield body
        def close(self):pass
    class Session:
        def request(self,*args,**kwargs):return Response()
    t=Transport(UsageLedger(tmp_path/'usage.sqlite3'),'osm','offline',Limits(monthly_budget_usd=0,retries=0),
        'test',session=Session(),sleeper=lambda _:None)
    assert t.request('POST','https://example.test',operation='search',sku='overpass',cost=0)=={'elements':[]}
    assert t.response_bytes_received==len(body)
    assert t.http_status_codes==[200]
