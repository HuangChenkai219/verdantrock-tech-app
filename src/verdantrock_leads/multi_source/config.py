"""Optional provider YAML leaves Task 1/2 configuration format unchanged."""
from pathlib import Path
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field, model_validator
import yaml


class Limits(BaseModel):
    model_config = ConfigDict(extra="forbid")
    max_requests_per_run: int = Field(default=3, ge=1, le=100)
    max_requests_per_day: int = Field(default=10, ge=1, le=1000)
    monthly_budget_usd: Decimal = Field(default=Decimal("1.00"), ge=0, le=1000)
    timeout_seconds: int = Field(default=30, ge=1, le=60)
    retries: int = Field(default=0, ge=0, le=2)
    min_interval_seconds: float = Field(default=2, ge=0, le=60)
    max_response_mb: int = Field(default=8, ge=1, le=64)


class ProviderSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    name: str
    adapter: str
    enabled: bool = False
    countries: list[str] = Field(default_factory=lambda: ["MY"])
    regions: list[str] = Field(default_factory=lambda: ["Kuala Lumpur"])
    priority: int = Field(default=10, ge=0, le=100)
    attribution: str
    license_url: str
    persistence: str
    capabilities: list[str] = Field(default_factory=lambda: ["search"])
    options: dict = Field(default_factory=dict)
    @model_validator(mode="after")
    def no_literal_credentials(self):
        def check(value):
            if isinstance(value, dict):
                for key, item in value.items():
                    if str(key).casefold() in {"api_key", "key", "token", "password", "secret"}:
                        raise ValueError("Credentials must use environment variables")
                    check(item)
            elif isinstance(value, list):
                for item in value: check(item)
        check(self.options)
        return self


class ProviderConfig(BaseModel):
    providers: dict[str, ProviderSpec]
    limits: dict[str, Limits]
    field_policies: dict[str, dict[str, list[str]]]
    keywords: dict[str, list[str]]
    @model_validator(mode="after")
    def references(self):
        if set(self.providers) - set(self.limits) or set(self.providers) - set(self.field_policies):
            raise ValueError("Each provider requires limits and field policy")
        for policy in self.field_policies.values():
            if set(policy) - {"central", "identifiers", "odbl", "log", "csv"}:
                raise ValueError("Unknown persistence destination")
        return self


def load_provider_config(directory: str | Path) -> ProviderConfig:
    """Fallback packaged defaults; optional extension files can be added to old configs."""
    root = Path(__file__).resolve().parents[3] / "config"
    def read(name: str):
        path = Path(directory) / f"{name}.yaml"
        if not path.exists():
            path = root / f"{name}.yaml"
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    return ProviderConfig(providers=read("providers"), limits=read("provider_limits"),
                          field_policies=read("provider_field_policies"), keywords=read("provider_keywords"))
