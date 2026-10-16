"""Evidence-based supplier selection, separate from enterprise lead scores."""
from pathlib import Path
import yaml
from pydantic import Field, model_validator
from .models import SafeModel, Right

CRITERIA = {'industry','identity','rights','countries','api','cost'}


class ScoreEvidence(SafeModel):
    value: float | None = Field(default=None, ge=0, le=5)
    rationale: str
    evidence_url: str | None = None
    @model_validator(mode='after')
    def supported(self):
        if self.value is not None and not self.evidence_url:
            raise ValueError('Scored criterion requires official evidence')
        return self


class Supplier(SafeModel):
    id: str = Field(pattern=r'^[a-z0-9_-]{1,80}$')
    name: str
    website: str
    api_docs: str | None = None
    countries: str
    data_types: str
    manufacturers: str
    facilities: str
    industry_filter: str
    websites: str
    public_business_phone: str
    generic_business_email: str
    bulk_query: str
    commercial_internal: Right
    b2b_prospecting: Right
    crm_storage: Right
    csv_export: Right
    retention: str
    pricing: str
    trial: str
    freshness: str
    license_status: str
    questions: list[str]
    evidence_urls: list[str] = Field(min_length=1)
    scores: dict[str,ScoreEvidence]
    checked_at: str = '2026-10-12'
    enabled: bool = False
    recommend_investigation: bool = False
    @model_validator(mode='after')
    def valid_scores(self):
        if set(self.scores) != CRITERIA: raise ValueError('All supplier criteria must be present')
        if self.enabled: raise ValueError('Research catalog cannot enable providers')
        return self


class Catalog(SafeModel):
    weights: dict[str,float]
    providers: list[Supplier]
    @model_validator(mode='after')
    def valid(self):
        if set(self.weights) != CRITERIA or abs(sum(self.weights.values())-1)>1e-8 or any(x<=0 for x in self.weights.values()):
            raise ValueError('Invalid selection weights')
        if len({x.id for x in self.providers})!=len(self.providers) or sum(x.recommend_investigation for x in self.providers)>3:
            raise ValueError('Unique suppliers and at most three recommendations required')
        return self


def load_catalog(directory: str | Path) -> Catalog:
    path=Path(directory)/'b2b_providers.yaml'
    return Catalog.model_validate(yaml.safe_load(path.read_text(encoding='utf-8')))


def score(supplier: Supplier, weights: dict[str,float]) -> dict:
    known=sum(weights[k]*v.value/5*100 for k,v in supplier.scores.items() if v.value is not None)
    unknown=[k for k,v in supplier.scores.items() if v.value is None]
    upper=known+sum(weights[k]*100 for k in unknown)
    return dict(provider=supplier.id,lower_bound=round(known,1),upper_bound=round(upper,1),
        unknown_criteria=unknown,evidence_weight_percent=round((1-sum(weights[k] for k in unknown))*100,1),
        immediately_integrable=False,reason='Research only: no authorized live adapter/contract/credentials',
        rights_gate=all(x=='permitted' for x in (supplier.commercial_internal,supplier.b2b_prospecting,supplier.crm_storage)),
        score_kind='supplier_selection_not_enterprise_value_or_measured_accuracy')
