"""Validated limits independent of the CLI and website parser."""
from pathlib import Path
import yaml
from pydantic import BaseModel, ConfigDict, Field


class EnrichmentConfig(BaseModel):
    model_config=ConfigDict(extra='forbid',hide_input_in_errors=True)
    max_pages: int=Field(default=4,ge=1,le=6)
    max_response_bytes: int=Field(default=524288,ge=1024,le=1048576)
    max_requests: int=Field(default=5,ge=1,le=7)
    timeout_seconds: float=Field(default=12,ge=1,le=30)
    min_interval_seconds: float=Field(default=2,ge=0,le=10)
    max_pilot_companies: int=Field(default=5,ge=1,le=5)
    user_agent: str=Field(default='VerdantRockResearch/0.4',pattern=r'^[A-Za-z0-9/._-]{1,80}$')
    auto_apply: bool=False
    auto_confidence_threshold: float=Field(default=0.95,ge=0.95,le=1)


def load_enrichment_config(directory: Path) -> EnrichmentConfig:
    return EnrichmentConfig.model_validate(yaml.safe_load((Path(directory)/'enrichment.yaml').read_text(encoding='utf-8')))
