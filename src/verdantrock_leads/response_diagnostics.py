"""Content-free receive checkpoints shared by projected source parsers."""

from hashlib import sha256
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


ResponseFormat = Literal['json', 'csv', 'geoparquet', 'pbf', 'binary']
BodyState = Literal['complete', 'too_large', 'unsupported_encoding', 'incomplete', 'not_captured']
MEDIA_TYPES = frozenset({
    'application/json', 'application/geo+json', 'text/csv', 'application/csv', 'text/plain',
    'application/octet-stream', 'application/vnd.apache.parquet', 'application/x-parquet',
    'application/x-protobuf', 'application/vnd.openstreetmap.data+pbf', 'text/html',
})


class ResponseFingerprint(BaseModel):
    """A bounded audit record for exactly one received body, including an individual range."""

    model_config = ConfigDict(frozen=True, extra='forbid', strict=True)

    contract_version: Literal['source_response_fingerprint.v1'] = 'source_response_fingerprint.v1'
    execution_id: str = Field(pattern=r'^[a-zA-Z0-9_.:-]{1,100}$')
    usage_id: int | str
    format: ResponseFormat
    parser_version: str = Field(pattern=r'^[a-z0-9_.-]{1,64}$')
    http_status: int = Field(ge=100, le=599)
    content_type: str | None
    body_state: BodyState
    body_bytes: int | None = Field(ge=0)
    body_sha256: str | None = Field(pattern=r'^[0-9a-f]{64}$')

    @model_validator(mode='after')
    def validate_receipt(self):
        if (isinstance(self.usage_id, str) and not re.fullmatch(r'[a-zA-Z0-9_.:-]{1,100}', self.usage_id)
                or isinstance(self.usage_id, int) and self.usage_id < 1):
            raise ValueError('invalid_response_usage')
        if self.content_type is not None and self.content_type not in MEDIA_TYPES | {'other'}:
            raise ValueError('invalid_response_media')
        if self.body_state == 'complete':
            if self.body_bytes is None or self.body_sha256 is None:
                raise ValueError('complete_response_fingerprint_required')
        elif self.body_sha256 is not None:
            raise ValueError('incomplete_response_fingerprint_forbidden')
        return self

    @classmethod
    def from_digest(cls, *, execution_id, usage_id, format, parser_version, http_status,
                    content_type, byte_count, sha256, body_state='complete'):
        # Header parameters may include filenames or other provider strings.
        media = content_type.partition(';')[0].strip().lower() if content_type else None
        return cls(execution_id=execution_id, usage_id=usage_id, format=format,
                   parser_version=parser_version, http_status=http_status,
                   content_type=media if media is None or media in MEDIA_TYPES else 'other',
                   body_state=body_state, body_bytes=byte_count, body_sha256=sha256)

    @classmethod
    def from_body(cls, *, execution_id, usage_id, format, parser_version, http_status, content_type,
                  body, body_state='complete'):
        return cls.from_digest(execution_id=execution_id, usage_id=usage_id, format=format,
                               parser_version=parser_version, http_status=http_status,
                               content_type=content_type, byte_count=len(body) if body is not None else None,
                               sha256=sha256(body).hexdigest() if body is not None and body_state=='complete' else None,
                               body_state=body_state)


class ResponseRejection(BaseModel):
    """Stable stage and code only; parser-specific structural evidence is separate."""

    model_config = ConfigDict(frozen=True, extra='forbid', strict=True)

    contract_version: Literal['source_response_rejection.v1'] = 'source_response_rejection.v1'
    stage: Literal['transport', 'metadata', 'schema', 'projection', 'content', 'local_commit']
    code: str = Field(pattern=r'^[a-z][a-z0-9_]{0,63}$')
