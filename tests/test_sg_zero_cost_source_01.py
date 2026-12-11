"""Official-catalogue shape and failure probes for the synthetic SG intake.

This module adds no operational CSV intake or authority. The prior fixture
translation, existing source validators and existing destination checks are
used without opening a company or provider data file.
"""
from csv import DictReader
from datetime import datetime, timedelta, timezone
from io import StringIO

import pytest
from pydantic import ValidationError
from test_sg_zero_cost_source_02 import (
    BCA_HEADERS, FIXTURES, GEBIZ_HEADERS, UEN, bca_projection, bca_rows,
)

from verdantrock_leads.b2b_sources.adapter import field_allowed
from verdantrock_leads.b2b_sources.models import EnterpriseDTO, FieldFact, RightsGrant
from verdantrock_leads.lead_collection.sg_bca import (
    MAXIMUM_RECORDS, MAXIMUM_RESPONSE_BYTES, DirectoryProjectionError, validate_response,
)
from verdantrock_leads.response_diagnostics import ResponseFingerprint, ResponseRejection


@pytest.mark.parametrize("case", ["byte_limit", "row_limit"])
def test_existing_bca_validator_rejects_open_ended_input(case):
    if case == "byte_limit":
        with pytest.raises(ValueError, match="^bca_response_limit$"):
            validate_response(b" " * (MAXIMUM_RESPONSE_BYTES + 1), uen=UEN)
    else:
        with pytest.raises(ValueError, match="^bca_response_scope$"):
            bca_projection([bca_rows()[0]] * (MAXIMUM_RECORDS + 1))


def test_bca_rejection_receipt_contains_no_unapproved_csv_values():
    row = bca_rows()[0] | {"tel_no": "SYNTHETIC-PRIVATE-VALUE"}
    with pytest.raises(DirectoryProjectionError, match="^bca_row_scope$") as failed:
        bca_projection([row])
    diagnostic = ResponseRejection(stage="projection", code=str(failed.value))
    assert diagnostic.model_dump()["code"] == "bca_row_scope"
    assert failed.value.structure["rejected_row"]["unknown_field_count"] == 1
    assert "SYNTHETIC-PRIVATE-VALUE" not in str(failed.value.structure)


@pytest.mark.parametrize("filename,fields", [
    ("bca_synthetic.csv", BCA_HEADERS),
    ("gebiz_synthetic.csv", GEBIZ_HEADERS),
])
def test_official_minimal_header_and_content_fingerprints_are_separate(filename, fields):
    body = (FIXTURES / filename).read_bytes()
    headers = next(iter(StringIO(body.decode("utf-8"), newline=""))).strip()
    assert tuple(headers.split(",")) == fields
    changed = body.replace(fields[0].encode(), b"Unexpected Column", 1)
    reader = DictReader(StringIO(changed.decode("utf-8"), newline=""), strict=True)
    assert tuple(reader.fieldnames) != fields
    options = dict(execution_id="synthetic-source01", usage_id="fixture-only", format="csv",
                   parser_version="synthetic.source01", http_status=200, content_type="text/csv")
    first = ResponseFingerprint.from_body(**options, body=body)
    second = ResponseFingerprint.from_body(**options, body=changed)
    assert first.body_sha256 != second.body_sha256
    incomplete = ResponseFingerprint.from_body(**options, body=body[:12], body_state="incomplete")
    assert incomplete.body_sha256 is None and incomplete.body_bytes == 12


def test_gebiz_catalogue_date_status_and_missing_uen_are_compatible_offline():
    # Only the date/status spellings and seven display headers come from the catalogue.
    # The agency, supplier, tender and amount here are synthetic.
    text = (
        ",".join(GEBIZ_HEADERS) + "\n"
        "SYN-104,Test concrete tender,Synthetic agency,6/9/2021,Awarded by Items,Synthetic Supplier,123.00\n"
        "SYN-105,Test concrete tender,Synthetic agency,1/2/2026,Awarded to No Suppliers,,0\n"
    )
    award, no_award = DictReader(StringIO(text, newline=""), strict=True)
    assert tuple(award) == GEBIZ_HEADERS and "UEN" not in award
    assert datetime.strptime(award["Award Date"], "%d/%m/%Y").date().isoformat() == "2021-09-06"
    assert award["Tender Detail Status"] == "Awarded by Items" and award["Supplier Name"]
    assert no_award["Tender Detail Status"] == "Awarded to No Suppliers" and not no_award["Supplier Name"]


def inspect_synthetic_manifest(files, *, expected_version, headers, byte_limit, row_limit):
    """Exercise the proposed one-file CSV envelope on synthetic bytes only."""
    if len(files) != 1:
        raise ValueError("fixture_file_count")
    (version, body), = files
    if version != expected_version:
        raise ValueError("fixture_version_changed")
    if not 0 < len(body) <= byte_limit:
        raise ValueError("fixture_byte_limit")
    reader = DictReader(StringIO(body.decode("utf-8"), newline=""), strict=True)
    if tuple(reader.fieldnames or ()) != headers:
        raise ValueError("fixture_header_scope")
    count = 0
    for count, row in enumerate(reader, 1):
        if count > row_limit:
            raise ValueError("fixture_row_limit")
        if None in row or None in row.values():
            raise ValueError("fixture_row_shape")
    return count


@pytest.mark.parametrize("filename,headers,row_count", [
    ("bca_synthetic.csv", BCA_HEADERS, 2),
    ("gebiz_synthetic.csv", GEBIZ_HEADERS, 3),
])
def test_synthetic_one_file_version_and_resource_envelope(filename, headers, row_count):
    body = (FIXTURES / filename).read_bytes()
    files = [("fixed-synthetic-v1", body)]
    args = dict(expected_version="fixed-synthetic-v1", headers=headers,
                byte_limit=len(body), row_limit=row_count)
    assert inspect_synthetic_manifest(files, **args) == row_count
    cases = (
        (files * 2, args, "fixture_file_count"),
        ([("changed-synthetic-v2", body)], args, "fixture_version_changed"),
        (files, args | {"byte_limit": len(body) - 1}, "fixture_byte_limit"),
        (files, args | {"row_limit": row_count - 1}, "fixture_row_limit"),
        ([(files[0][0], body.replace(headers[0].encode(), b"Other Field", 1))],
         args | {"byte_limit": len(body) + 16}, "fixture_header_scope"),
    )
    for invalid_files, invalid_args, reason in cases:
        with pytest.raises(ValueError, match=f"^{reason}$"):
            inspect_synthetic_manifest(invalid_files, **invalid_args)


@pytest.mark.parametrize("field", ["workhead", "grade", "expiry_date", "award_date", "tender_detail_status"])
def test_generic_rights_cannot_be_used_as_approval_for_product_fields(field):
    now = datetime.now(timezone.utc)
    with pytest.raises(ValidationError, match="Unknown licensed field"):
        RightsGrant(provider_id="offline_example", product_id="synthetic", dataset_id="fixture",
                    contract_reference="synthetic only", license_url="https://example.test/rights",
                    countries=["SG"], identity_kinds=["legal_entity"], fields=[field],
                    reviewer="synthetic", reviewed_at=now)


@pytest.mark.parametrize("change,destination", [
    ({"b2b_prospecting": "denied"}, "enrichment"),
    ({"commercial_internal": "unknown"}, "crm"),
    ({"csv_export": "denied"}, "csv"),
    ({"retention": "denied"}, "enrichment"),
    ({"fields": ["website"]}, "enrichment"),
])
def test_existing_field_gate_rejects_unlicensed_purpose_or_field(change, destination):
    now = datetime.now(timezone.utc)
    key = dict(provider_id="offline_example", product_id="synthetic", dataset_id="fixture")
    record = EnterpriseDTO(**key, source_record_id="synthetic-unit", country_code="SG",
                           identity_kind="legal_entity", synthetic=True, facts={
                               "company_name": FieldFact(value="Synthetic Supplier",
                                   evidence_kind="supplier", source_url="https://example.test/test",
                                   observed_at=now),
                           })
    scope = RightsGrant(**key, contract_reference="synthetic only", license_url="https://example.test/rights",
                        countries=["SG"], identity_kinds=["legal_entity"], fields=["company_name"],
                        reviewer="synthetic", reviewed_at=now - timedelta(seconds=1),
                        commercial_internal="permitted", b2b_prospecting="permitted",
                        crm_storage="permitted", csv_export="permitted", retention="permitted")
    assert field_allowed(record, scope, "company_name", destination)
    assert not field_allowed(record, scope.model_copy(update=change), "company_name", destination)
