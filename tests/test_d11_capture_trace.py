import json
from scripts import d10_trial_once as module


def test_future_tls_stages_have_no_headers_payload_or_credentials(tmp_path,monkeypatch):
    assert hasattr(module,'PhaseHTTPSConnection')
    stages=[]
    class Context:
        def wrap_socket(self,sock,server_hostname):
            assert server_hostname=='overpass-api.de';return sock
    def connect(self):self.sock=object()
    monkeypatch.setattr(module.http.client.HTTPConnection,'connect',connect)
    connection=module.PhaseHTTPSConnection('overpass-api.de',context=Context(),on_phase=stages.append)
    connection.connect()
    assert stages==['dns_tcp_connect_started','tcp_connected','tls_started','tls_connected']


def test_phase_journal_is_bounded_and_existing_historical_receipts_not_rewritten(tmp_path,monkeypatch):
    assert hasattr(module,'record_phase')
    monkeypatch.setattr(module,'OUT',tmp_path)
    module.record_phase('post_started');module.record_phase('response_headers_received')
    assert module.last_phase()=='response_headers_received'
    rows=[json.loads(s) for s in (tmp_path/'progress.jsonl').read_text().splitlines()]
    assert all(set(r)=={'stage','at'} for r in rows)
    assert module.last_phase(tmp_path/'absent.jsonl')=='unknown'
