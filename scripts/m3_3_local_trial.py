"""Offline actual API + Worker rehearsal using the official-shape WeCom gateway.

This command cannot use production credentials or an external HTTP transport.
"""
import json
from m3_2_local_trial import trial

if __name__=='__main__':
    try:trial(wecom_protocol=True)
    except Exception:
        print(json.dumps(dict(error_code='isolated_identity_trial_failed',external_http_requests=0)))
        raise SystemExit(2)
