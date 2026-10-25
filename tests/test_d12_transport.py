"""Local transport spies only; no HTTP is performed."""
import pytest
import requests
from test_task5_2_4_filtered_transport import Response as _Response
from verdantrock_leads.b2b_sources.acra.filtered_transport import FilteredDownloadClient,FilteredDownloadError


def client(session):
    return FilteredDownloadClient(reserve=lambda *a:'ticket',finish=lambda *a,**k:None,session=session,sleeper=lambda _:None,maximum_requests=6,maximum_polls=1)


def test_even_official_file_must_be_issued_by_this_poll():
    calls=[]
    class Offline:
        def request(self,*a,**k):calls.append(a);return _Response(200,b'test')
    with pytest.raises(FilteredDownloadError,match='download_not_delegated'):
        client(Offline()).download('https://data.gov.sg/unsolicited.csv')
    assert calls==[]


def test_delegated_download_never_uses_api_session_credentials(monkeypatch):
    from test_task5_2_5_batch import payload
    api=requests.Session();api.auth=('private','secret');api.headers['X-API-Key']='PRIVATE';api.cookies.set('private','cookie')
    sessions=[]
    def request(session,method,url,**kwargs):
        sessions.append(session)
        if url.endswith('/poll-download'):return _Response(201,b'{"code":0,"data":{"status":"SUCCESS","url":"https://data.gov.sg/test.csv"}}')
        assert session is not api
        assert session.auth is None and 'X-API-Key' not in session.headers and not session.cookies and not session.trust_env
        assert kwargs.get('allow_redirects') is False and kwargs.get('verify') is True
        return _Response(200,payload())
    monkeypatch.setattr(requests.Session,'request',request)
    transport=client(api);url=transport.poll();assert transport.download(url)==payload()
    assert len(sessions)==2
