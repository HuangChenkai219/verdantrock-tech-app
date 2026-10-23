"""DI-053: country-scoped local sample descriptions, never Provider ratings.

Only existing destination-authorized projections and sanitized diagnostics enter
this read model. No population denominator, unseen new records, source reliability,
real quota or invoice cost is inferred from a retained convenience sample.
"""
from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import Depends, Query, Request
from sqlalchemy.exc import SQLAlchemyError

from ..b2b_sources.models import SafeModel
from ..lead_collection.bridges import session_at
from ..lead_collection.contracts import LeadQuery
from ..lead_collection.errors import LeadError
from .auth import ApiError, PERMISSIONS
from .contracts import Envelope
from .source_diagnostics import Provider, SourceDiagnostics, stored_quality, timestamp, version

PROFILE_VERSION = 'provider-quality-profile.v1'
SAMPLE_LIMIT = 100
FIELDS = frozenset({'company_name', 'address', 'website', 'phone', 'email'})


class ProviderQualityProfile(SafeModel):
    schema_version: Literal['provider-quality-profile.v1'] = PROFILE_VERSION
    provider: Provider
    country_code: str
    sample_count: int | None
    synthetic_sample_count: int | None
    source_versions: list[str]
    sample_scope: dict
    method: dict
    coverage: dict
    incrementality: dict
    completeness: dict
    freshness: dict
    cost: dict
    rights: dict
    stored_measurements: dict
    diagnostics: dict
    reliability: dict
    unknown_scope: list[str]
    reassess_time: dict
    network_requests: Literal[0] = 0
    real_network_enabled: Literal[False] = False


class QualityProfiles:
    def __init__(self, settings, leads):
        self.settings, self.leads = settings, leads
        self.diagnostics = SourceDiagnostics(settings)

    def _sample(self, country, provider):
        # Existing HTTP ceiling excludes ODbL content; Google has no durable
        # content projection. Do not read their underlying source rows for stats.
        if provider not in {'sg_acra', 'overture'}:
            return [], True, 'no_readable_authorized_sample'
        if provider == 'overture':
            permit = self.leads.overture.permission
            if permit is None or permit.map_api != 'permitted' or country not in permit.grant.countries:
                return [], True, 'no_readable_authorized_sample'
        from .app import _lead
        try:
            page = self.leads.query(LeadQuery(country_code=country, provider=provider, limit=SAMPLE_LIMIT))
            samples = []
            for row in page.items:
                projected = _lead(row)
                readable = {k: v for k, v in projected.fields.items() if k in FIELDS and k in projected.allowed_fields}
                if not readable:
                    continue
                samples.append((row, projected, readable))
            return samples, bool(page.partial or page.next_offset is not None), None if samples else 'no_readable_authorized_sample'
        except (SQLAlchemyError, LeadError, OSError, ValueError):
            return [], True, 'stored_projection_unavailable'

    def read(self, country, provider, principal):
        if country not in principal.countries:
            raise ApiError('scope_forbidden', 403)
        now = datetime.now(timezone.utc).isoformat()
        samples, partial, blocked = self._sample(country, provider)
        source_versions, observed, fields = set(), [], {}
        available = 0
        measurement_partial = False
        for row, projection, readable in samples:
            safe_version = version(projection.source_version)
            if safe_version:
                source_versions.add(safe_version)
            for name in projection.allowed_fields:
                if name not in FIELDS:
                    continue
                metric = fields.setdefault(name, dict(field_name=name, sample_count=0, present_count=0))
                metric['sample_count'] += 1
                metric['present_count'] += int(bool(readable.get(name)))
                when = timestamp(row.field_evidence.get(name, {}).get('observed_at'))
                if when:
                    observed.append(when)
            # Reuse the independent company licence and country gates. Existing
            # evaluate_company scores never become provider/global truth here.
            try:
                with session_at(self.settings.database) as session:
                    measured = stored_quality(session, row, principal)
                available += int(measured['blocked_reason'] is None and measured['quality_metrics'] is not None)
            except (SQLAlchemyError, LeadError, OSError, ValueError):
                measurement_partial = True
        runs = self.diagnostics.runs(country, provider, limit=SAMPLE_LIMIT)
        run_times = [r['ended_at'] or r['started_at'] for r in runs['items'] if r['ended_at'] or r['started_at']]
        budget = 'budget' in PERMISSIONS[principal.role]
        usage = self.diagnostics.usage(country, provider, limit=SAMPLE_LIMIT) if budget else None
        attempts = usage['items'] if usage else []
        cost = (sum(r['cost_microusd'] for r in attempts) if attempts else None)
        count = len(samples) if samples else None
        return ProviderQualityProfile(provider=provider, country_code=country,
            sample_count=count, synthetic_sample_count=sum(r.synthetic for r, _, _ in samples) if samples else None,
            source_versions=sorted(source_versions),
            sample_scope=dict(country_code=country, population='authorized_retained_local_projection',
                selection='first_stable_source_ids_after_existing_destination_projection', max_records=SAMPLE_LIMIT,
                partial=partial, representative=False, geography='retained_request_or_record_country_not_verified_facility_boundary'),
            method=dict(id='authorized-local-sample-description', version=PROFILE_VERSION,
                global_generalization=False, scores_computed=False),
            coverage=dict(value=None, population_total=None, status='unknown',
                reason='no_independent_country_provider_population_denominator'),
            incrementality=dict(new_records=None, baseline=None, status='unknown',
                reason='no_comparable_before_after_source_snapshot'),
            completeness=dict(fields=[fields[k] for k in sorted(fields)],
                denominator='only_sample_rows_authorized_for_each_named_field', source_completeness=None),
            freshness=dict(latest_field_observed_at=max(observed) if observed else None,
                latest_diagnostic_run_at=max(run_times) if run_times else None, source_age_days=None,
                status='local_observation_only' if observed else 'unknown',
                note='request_time_is_not_source_update_time'),
            cost=dict(estimated_cost_microusd=cost, sample_attempt_count=len(attempts) if attempts else None,
                basis='historical_attempt_estimate_not_invoice', official_quota_remaining=None,
                partial=True, blocked_reason=usage['blocked_reason'] if usage else 'forbidden',
                worker_ledger_included=False),
            rights=dict(projection='existing_destination_grants_only', allowed_fields=sorted(fields),
                blocked_reason=blocked, grants_issued=False, raw_contract_included=False),
            stored_measurements=dict(available_sample_count=available if samples else None,
                partial=measurement_partial, authority='existing_independent_company_license_gated_evaluation',
                provider_truth_score=None),
            diagnostics=dict(sample_run_count=len(runs['items']) if runs['items'] else None,
                partial=runs['partial'], blocked_reason=runs['blocked_reason'], authority=runs['authority']),
            reliability=dict(success_rate=None, status='pending_external',
                reason='retained_attempts_do_not_establish_provider_sla'),
            unknown_scope=['global_coverage', 'country_population', 'incremental_yield', 'source_completeness',
                'source_update_schedule', 'provider_sla', 'official_quota', 'invoice_cost'],
            reassess_time=dict(evaluated_at=now, next_due_at=None,
                trigger='new_independent_source_evidence_or_rights_version_change'))


def install(app, *, require, ok):
    @app.get('/v1/experience/quality-profiles', response_model=Envelope[ProviderQualityProfile])
    def profiles(request: Request, country_code: Annotated[str, Query(pattern='^[A-Z]{2}$')],
                 provider: Provider, principal=Depends(require('tasks_read'))):
        result = QualityProfiles(app.state.settings, app.state.leads).read(country_code, provider, principal)
        return ok(request, result)
