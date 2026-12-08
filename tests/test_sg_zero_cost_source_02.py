"""Synthetic compatibility probes for SG-ZERO-COST-SOURCE-02.

Only the fixture translation lives here. No source adapter, persisted queue,
runtime configuration, transport, or business admission is added.
"""
from csv import DictReader
from dataclasses import asdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path

import pytest

from verdantrock_leads.b2b_sources.acra.pinned_csv import (
    COLUMNS, CsvRejected, validate_capture_projection,
)
from verdantrock_leads.b2b_sources.adapter import field_allowed, prepare_enrichment
from verdantrock_leads.b2b_sources.models import EnterpriseDTO, FieldFact, RightsGrant
from verdantrock_leads.enrichment.industry import assess_business
from verdantrock_leads.lead_collection.business_ingress import BusinessIngress
from verdantrock_leads.lead_collection.cross_source import _name_parts, _name_score
from verdantrock_leads.lead_collection.router import RoutingConfig
from verdantrock_leads.lead_collection.sg_bca import (
    DATASET_ID, FIELDS, DirectoryProjectionError, request_plan, validate_response,
)
from verdantrock_leads.response_diagnostics import ResponseFingerprint


FIXTURES = Path(__file__).parent / "fixtures" / "sg_zero_cost_source_02"
BCA_HEADERS = ("Uen No", "Workhead", "Grade", "Expiry Date")
GEBIZ_HEADERS = (
    "Tender No", "Tender Description", "Agency", "Award Date",
    "Tender Detail Status", "Supplier Name", "Awarded Amt",
)
UEN = "203099999A"


def bca_rows():
    raw = (FIXTURES / "bca_synthetic.csv").read_bytes()
    reader = DictReader(StringIO(raw.decode("utf-8"), newline=""), strict=True)
    assert tuple(reader.fieldnames) == BCA_HEADERS
    return [dict(zip(FIELDS, (row[header] for header in BCA_HEADERS), strict=True))
            for row in reader]


def bca_projection(rows, *, source=DATASET_ID, uen=UEN):
    # The CSV has no Datastore envelope; this is test-only translation of
    # the four product fields into the existing content validator.
    payload = dict(success=True, result=dict(resource_id=source,
        fields=[dict(id=field) for field in FIELDS], records=rows, limit=10))
    return validate_response(json.dumps(payload).encode(), uen=uen)


@pytest.fixture
def award_rows():
    raw = (FIXTURES / "gebiz_synthetic.csv").read_bytes()
    reader = DictReader(StringIO(raw.decode("utf-8"), newline=""), strict=True)
    assert tuple(reader.fieldnames) == GEBIZ_HEADERS
    return list(reader)


def test_bca_fixes_only_the_four_field_projection_and_preserves_an_old_expiry():
    page = bca_projection(bca_rows())
    assert [asdict(item) for item in page.records] == [
        dict(uen_no=UEN, workhead="SY01B", grade="L6", expiry_date=date(2026, 1, 5)),
        dict(uen_no=UEN, workhead="CR10A", grade="Single Grade", expiry_date=date(2027, 1, 1)),
    ]
    assert page.records[0].expiry_date < date(2026, 12, 9)
    assert "current_eligibility" not in asdict(page)
    assert "business_activity_attested" not in asdict(page)
    assert request_plan(UEN)["can_execute"] is False


@pytest.mark.parametrize(("field", "value", "reason"), [
    ("uen_no", "203099998B", "bca_response_scope"),
    ("workhead", "sy01b", "bca_record_format"),
    ("grade", "", "bca_record_format"),
    ("expiry_date", "31/02/2026", "bca_record_format"),
    ("tel_no", "SYNTHETIC-FORBIDDEN", "bca_row_scope"),
    ("postal_code", "SYNTHETIC-FORBIDDEN", "bca_row_scope"),
])
def test_bca_rows_reject_scope_or_shape(field, value, reason):
    one = bca_rows()[0] | {field: value}
    with pytest.raises(ValueError, match=reason) as caught:
        bca_projection([one])
    assert "SYNTHETIC-FORBIDDEN" not in str(caught.value)
    if isinstance(caught.value, DirectoryProjectionError):
        assert "SYNTHETIC-FORBIDDEN" not in str(caught.value.structure)


def test_bca_missing_duplicate_and_wrong_product_reject():
    one = bca_rows()[0]
    incomplete = {key: value for key, value in one.items() if key != "expiry_date"}
    with pytest.raises(DirectoryProjectionError, match="bca_row_scope"):
        bca_projection([incomplete])
    with pytest.raises(ValueError, match="bca_duplicate_record"):
        bca_projection([one, one])
    with pytest.raises(ValueError, match="bca_response_scope"):
        bca_projection([one], source="synthetic-unapproved-product")
    with pytest.raises(ValueError, match="bca_invalid_uen"):
        bca_projection([one], uen="not-a-uen")


def test_gebiz_csv_keeps_seven_fields_and_unknowns_without_numeric_coercion(award_rows):
    a, b, open_tender = award_rows
    assert tuple(a) == GEBIZ_HEADERS and "UEN" not in a
    assert a["Tender No"] == "SYN-00001" and b["Tender No"] == "SYN-00002"
    assert a["Agency"] == "Synthetic test agency"
    assert date.fromisoformat(a["Award Date"]) == date(2026, 3, 21)
    assert a["Tender Detail Status"] == "Awarded"
    assert Decimal(a["Awarded Amt"]) == Decimal("12345.67")
    assert open_tender["Tender Detail Status"] == "Open"
    assert open_tender["Award Date"] == open_tender["Awarded Amt"] == open_tender["Supplier Name"] == ""
    # The formatted date/status are fixture expectations; no official release was read.


def test_gebiz_name_and_text_are_reusable_candidate_clues(award_rows):
    first, second, _ = award_rows
    supplier = first["Supplier Name"]
    assert _name_parts(supplier, "SG") == _name_parts(second["Supplier Name"], "SG")
    assert first["Tender No"] != second["Tender No"]
    assert _name_score("Synthetic Concrete Pte Ltd", supplier, "SG")[0] < 100
    candidate = assess_business(first["Tender Description"])
    assert "ready_mix_concrete" in candidate["industry_candidates"]
    assert candidate["factory_status"] == "unknown"
    assert candidate["human_verified"] is False


@pytest.mark.parametrize("file", ["bca_synthetic.csv", "gebiz_synthetic.csv"])
def test_acra_pinned_contract_refuses_other_csv_products(file):
    with pytest.raises(CsvRejected, match="invalid_header|unsafe_projection"):
        validate_capture_projection((FIXTURES / file).read_bytes(), COLUMNS, 16384, 10)


@pytest.mark.parametrize("provider", ["sg_bca", "sg_gebiz"])
def test_new_products_cannot_use_router_or_acra_ingress(provider):
    route = dict(enabled=True, capabilities=["registry_identity"], mode="existing_records",
                 country_priority=1, region_priorities={}, industry_priorities={},
                 combined_priorities={}, terms_review="permitted")
    with pytest.raises(ValueError, match="unreviewed_provider_capability"):
        RoutingConfig.model_validate(dict(schema_version=1, regions={}, providers={provider: route}))
    # receipt rejects the source before any database access.
    ingress = BusinessIngress.__new__(BusinessIngress)
    with pytest.raises(ValueError, match="real_source_not_admitted"):
        ingress.receipt(provider, "synthetic-attempt")


def test_changed_fixture_fingerprint_is_detectable_without_http_or_version_assumption():
    original = (FIXTURES / "bca_synthetic.csv").read_bytes()
    modified = original.replace(b"05/01/2026", b"06/01/2026")
    assert modified != original and len(modified) == len(original)
    first = ResponseFingerprint.from_body(execution_id="fixture-exec", usage_id="fixture-use",
        format="csv", parser_version="synthetic.probe", http_status=200,
        content_type="text/csv", body=original)
    assert first.body_sha256 == sha256(original).hexdigest()
    assert first.body_sha256 != sha256(modified).hexdigest()


def test_gebiz_fixture_cannot_gain_crm_or_formal_enrichment_from_other_rights(award_rows):
    now = datetime.now(timezone.utc)
    fact = FieldFact(value=award_rows[0]["Supplier Name"], evidence_kind="supplier",
                     source_url="https://example.test/synthetic", observed_at=now)
    keys = dict(provider_id="offline_example", product_id="synthetic_award", dataset_id="synthetic_release")
    candidate = EnterpriseDTO(**keys, source_record_id=award_rows[0]["Tender No"],
        country_code="SG", identity_kind="legal_entity", facts={"company_name": fact}, synthetic=True)
    grant = RightsGrant(**keys, contract_reference="synthetic only", license_url="https://example.test/rights",
        countries=["SG"], identity_kinds=["legal_entity"], fields=["company_name"],
        commercial_internal="permitted", b2b_prospecting="permitted", retention="permitted",
        reviewer="fixture-reviewer", reviewed_at=now-timedelta(seconds=1))
    assert candidate.registration_number is None and candidate.linked_company_id is None
    assert not field_allowed(candidate, grant, "company_name", "crm")
    permitted = grant.model_copy(update={"crm_storage": "permitted"})
    assert field_allowed(candidate, permitted, "company_name", "crm")  # only the pure field check
    assert not field_allowed(candidate, permitted.model_copy(update={"product_id": "other"}), "company_name", "crm")
    assert not field_allowed(candidate, permitted.model_copy(update={"fields": ["website"]}), "company_name", "crm")
    assert not field_allowed(candidate, permitted.model_copy(update={"expires_at": now-timedelta(days=1)}), "company_name", "crm")
    with pytest.raises(ValueError, match="Synthetic records cannot become formal enrichment"):
        prepare_enrichment(candidate, permitted, company_id="never-persisted")
