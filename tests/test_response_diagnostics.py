from hashlib import sha256

import pytest
from pydantic import ValidationError

from verdantrock_leads.response_diagnostics import ResponseFingerprint


def test_complete_range_fingerprints_only_the_admitted_body_and_strips_header_parameters():
    body = b'bounded range bytes'
    received = ResponseFingerprint.from_body(execution_id='execution-1', usage_id=8, format='geoparquet',
        parser_version='overture-places.v1', http_status=206,
        content_type='application/octet-stream; name=PRIVATE', body=body)
    assert received.body_bytes == len(body) and received.body_sha256 == sha256(body).hexdigest()
    assert received.content_type == 'application/octet-stream'
    assert 'PRIVATE' not in received.model_dump_json() and 'bounded range bytes' not in received.model_dump_json()


def test_partial_body_keeps_observed_size_only_and_rejects_a_complete_digest():
    kwargs = dict(execution_id='execution-1', usage_id=8, format='binary', parser_version='reader.v1',
                  http_status=206, content_type='untrusted/MARKER', body_state='incomplete')
    receipt = ResponseFingerprint.from_body(**kwargs, body=b'prefix')
    assert receipt.body_bytes == 6 and receipt.body_sha256 is None and receipt.content_type == 'other'
    with pytest.raises(ValidationError, match='incomplete_response_fingerprint_forbidden'):
        ResponseFingerprint.from_digest(**kwargs, byte_count=6, sha256='0'*64)
