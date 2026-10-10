import csv
import json
from pathlib import Path
from unittest.mock import patch
import pytest
from shapely.geometry import box
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from verdantrock_leads.classifier import classify
from verdantrock_leads.config import load_config
from verdantrock_leads.evaluation import evaluate_sample
from verdantrock_leads.geo import Boundary
from verdantrock_leads.models import (Base, Company, CompanyVerification, IndustryAssessment,
                                      PlaceRecord, ReviewItem, ScanTile, SourceRecord)
from verdantrock_leads.quality import evaluate_company
from verdantrock_leads.dedupe import decide
from verdantrock_leads.review import apply_action, import_reviews, review_detail
from verdantrock_leads.rules import rule_hash
from verdantrock_leads.scanning import build_tiles, owns_point, scan_region
from verdantrock_leads.storage import add_review, persist, record_assessment


ROOT = Path(__file__).resolve().parents[1]


def config_for(tmp_path):
    config = load_config(ROOT / "config")
    config.app.database_url = f"sqlite:///{(tmp_path / 'task2.sqlite3').as_posix()}"
    config.app.log_dir = str(tmp_path / "logs")
    return config


def place(name="Alpha Ready Mix Concrete Plant", source_id="id-1", lon=101.7, lat=3.1):
    return PlaceRecord(source_provider="overture", source_record_id=source_id,
                       source_version="2026-09-23.1", source_dataset="meta",
                       source_license="CDLA-Permissive-2.0", company_name=name,
                       country_code="MY", region="Kuala Lumpur", longitude=lon,
                       latitude=lat, basic_category="manufacturer", taxonomy=["manufacturer"])


def test_multilingual_matching_roles_and_exclusions(tmp_path):
    config = config_for(tmp_path)
    for name in ("Loji Bancuhan Konkrit Sdn Bhd", "吉隆坡混凝土搅拌站"):
        match = classify(place(name), config.industries, config.scoring,
                         config.taxonomy_map, config.roles)
        assert match.status in ("review", "matched") and match.industry_category == "ready_mix_concrete"
        assert match.evidence
    assert classify(place("Concrete Imprint Empire"), config.industries,
                    config.scoring, config.taxonomy_map, config.roles).status == "excluded"
    assert classify(place("K and L Concrete Repair"), config.industries,
                    config.scoring, config.taxonomy_map, config.roles).status == "excluded"
    assert classify(place("Kuala Lumpur Restaurant"), config.industries,
                    config.scoring, config.taxonomy_map, config.roles).status == "unmatched"
    for broad_category in (False, True):
        trader_record = place("SegiNiaga Trading Precast")
        if not broad_category:
            trader_record.basic_category = None
            trader_record.taxonomy = []
        trader = classify(trader_record, config.industries,
                          config.scoring, config.taxonomy_map, config.roles)
        assert trader.role == "distributor" and trader.lead_priority == "P3"
        assert trader.status == "review"
    materials = classify(place("Kuala Lumpur Building Materials Manufacturer"), config.industries,
                         config.scoring, config.taxonomy_map, config.roles)
    assert materials.industry_category == "construction_materials"
    assert materials.role == "producer"
    supplier_record = place("Acme Concrete Supplier")
    supplier_record.basic_category = "ready_mix_concrete_supplier"
    supplier_record.taxonomy = ["ready_mix_concrete_supplier"]
    supplier = classify(supplier_record, config.industries,
                        config.scoring, config.taxonomy_map, config.roles)
    assert supplier.role == "distributor" and supplier.lead_priority == "P3"
    assert supplier.status == "review"


def test_review_dimensions_undo_and_conflicting_import(tmp_path):
    config = config_for(tmp_path)
    engine = create_engine(config.app.database_url)
    Base.metadata.create_all(engine)
    record = place()
    match = classify(record, config.industries, config.scoring, config.taxonomy_map, config.roles)
    with Session(engine) as session, session.begin():
        persist(session, record, match)
        add_review(session, record, "human check", match.evidence)
        session.flush()
        review_id = session.scalar(select(ReviewItem.id))
    with Session(engine) as session, session.begin():
        first = apply_action(session, review_id, "relevant", "reviewer", "Public plant listing",
                             evidence_url="https://example.org/plant", operation_id="op-1",
                             expected_status="open")
        assert first.new_status == "confirmed_related"
        detail = review_detail(session, review_id)
        assert detail["verification"] == {"industry_relevance": "confirmed", "existence": "unknown",
                                          "contact": "unknown", "purchase_need": "unknown"}
    with Session(engine) as session, session.begin():
        second = apply_action(session, review_id, "verify", "reviewer", "Verified public registration",
                              dimension="existence", value="confirmed", operation_id="op-2")
        second_id = second.id
    with Session(engine) as session, session.begin():
        apply_action(session, review_id, "undo", "reviewer", "Wrong registration",
                     target_action_id=second_id, operation_id="op-3")
        assert review_detail(session, review_id)["verification"]["existence"] == "unknown"
        company = session.scalar(select(Company))
        quality = evaluate_company(session, company)
        assert quality["business_value_score"] is None
        assert quality["sales_export_eligible"] is False
        assert quality["human_review"]["industry_relevance"] == "confirmed"
    csv_path = tmp_path / "reviews.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=["operation_id", "review_id", "action", "actor",
                                                   "review_reason", "expected_status"])
        writer.writeheader()
        writer.writerow({"operation_id": "same", "review_id": review_id, "action": "defer",
                         "actor": "reviewer", "review_reason": "wait", "expected_status": "confirmed_related"})
        writer.writerow({"operation_id": "same", "review_id": review_id, "action": "irrelevant",
                         "actor": "reviewer", "review_reason": "wait", "expected_status": "confirmed_related"})
    with Session(engine) as session:
        with pytest.raises(ValueError, match="Duplicate"):
            import_reviews(session, csv_path)
        assert session.get(ReviewItem, review_id).status == "confirmed_related"
    with csv_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=["operation_id", "review_id", "action", "actor",
                                                   "review_reason", "expected_status"])
        writer.writeheader()
        writer.writerow({"operation_id": "op-4", "review_id": review_id, "action": "defer",
                         "actor": "reviewer", "review_reason": "More evidence needed",
                         "expected_status": "confirmed_related"})
    with Session(engine) as session, session.begin():
        assert import_reviews(session, csv_path) == 1
    with Session(engine) as session:
        assert session.get(ReviewItem, review_id).status == "deferred"
        with pytest.raises(ValueError, match="Duplicate operation_id"):
            import_reviews(session, csv_path)
    with csv_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=["operation_id", "review_id", "action", "actor",
                                                   "review_reason", "expected_status"])
        writer.writeheader()
        writer.writerow({"operation_id": "op-5", "review_id": review_id, "action": "relevant",
                         "actor": "reviewer", "review_reason": "New evidence", "expected_status": "open"})
    with Session(engine) as session, session.begin():
        with pytest.raises(ValueError, match="Status conflict"):
            import_reviews(session, csv_path)
        assert session.get(ReviewItem, review_id).status == "deferred"


def test_unpersisted_review_keeps_public_source_evidence(tmp_path):
    config = config_for(tmp_path)
    engine = create_engine(config.app.database_url)
    Base.metadata.create_all(engine)
    record = place("SegiNiaga Trading Precast")
    record.basic_category = None
    record.taxonomy = []
    record.source_url = "https://explore.overturemaps.org/?id=id-1"
    with Session(engine) as session, session.begin():
        match = classify(record, config.industries, config.scoring, config.taxonomy_map, config.roles)
        record_assessment(session, record, match, rule_hash(config))
        add_review(session, record, "weak evidence", ["name_weak:en:precast"])
        session.flush()
        review_id = session.scalar(select(ReviewItem.id))
        detail = review_detail(session, review_id)
        assert detail["company_name"] == record.company_name
        assert detail["source_license"] == record.source_license
        assert detail["source_url"] == record.source_url
        assert detail["industry_assessment"]["role"] == "distributor"


class GridProvider:
    def __init__(self, records):
        self.records = records
        self.calls = 0
        self.scanned_records = 0
        self.invalid_records = 0
        self.decoded_bytes = 0
        self.exhausted = False

    def version(self):
        return "2026-09-23.1"

    def iter_places(self, bbox, country_code, region, limit, batch_size, max_read_mb):
        self.calls += 1
        self.scanned_records = 0
        self.exhausted = False
        for record in self.records:
            if bbox[0] <= record.longitude <= bbox[2] and bbox[1] <= record.latitude <= bbox[3]:
                if self.scanned_records >= limit:
                    return
                self.scanned_records += 1
                yield record
        self.exhausted = True


def test_tile_resume_skips_completed_and_keeps_idempotence(tmp_path):
    config = config_for(tmp_path)
    engine = create_engine(config.app.database_url)
    Base.metadata.create_all(engine)
    boundary = Boundary(box(100, 2, 102, 4), "https://example.org/boundary", "CC BY 4.0", "test")
    names = ["North Ready Mix Concrete Plant", "East Cement Works",
             "South Precast Concrete Factory", "West Dry Mix Mortar Plant"]
    records = [place(names[index], f"id-{index}", lon, lat)
               for index, (lon, lat) in enumerate(((100.5, 2.5), (101.5, 2.5),
                                                   (100.5, 3.5), (101.5, 3.5)))]
    provider = GridProvider(records)
    with patch("verdantrock_leads.scanning.fetch_boundary", return_value=boundary):
        first = scan_region(config, "MY", "Kuala Lumpur", grid_size=2, max_tiles=1,
                            provider=provider, max_scan_per_tile=10)
    assert first["completed_tiles"] == 1
    assert first["completed_polygon_fraction"] == 0.25
    assert provider.calls == 1
    second = scan_region(config, "MY", "Kuala Lumpur", resume_job_id=first["job_id"],
                         provider=provider, max_scan_per_tile=10)
    assert second["completed_tiles"] == 4 and second["status"] == "completed"
    assert provider.calls == 4
    third = scan_region(config, "MY", "Kuala Lumpur", resume_job_id=first["job_id"], provider=provider)
    assert provider.calls == 4 and third["completed_tiles"] == 4
    with Session(engine) as session:
        assert len(session.scalars(select(SourceRecord)).all()) == 4


def test_tile_limit_is_not_reported_as_complete(tmp_path):
    config = config_for(tmp_path)
    engine = create_engine(config.app.database_url)
    Base.metadata.create_all(engine)
    boundary = Boundary(box(100, 2, 102, 4), "https://example.org/boundary", "CC BY 4.0", "test")
    records = [place("Ready Mix Concrete Plant A", "a", 100.5, 2.5),
               place("Ready Mix Concrete Plant B", "b", 100.6, 2.6)]
    with patch("verdantrock_leads.scanning.fetch_boundary", return_value=boundary):
        report = scan_region(config, "MY", "Kuala Lumpur", grid_size=1,
                             provider=GridProvider(records), max_scan_per_tile=1)
    assert report["completed_tiles"] == 0
    assert report["tiles"][0]["status"] == "partial"
    assert report["unfinished_ranges"]


def test_partial_tile_resume_replays_safely(tmp_path):
    config = config_for(tmp_path)
    engine = create_engine(config.app.database_url)
    Base.metadata.create_all(engine)
    boundary = Boundary(box(100, 2, 102, 4), "https://example.org/boundary", "CC BY 4.0", "test")
    records = [place("Alpha Ready Mix Concrete Plant", "first", 100.5, 2.5),
               place("Zeta Cement Factory", "second", 100.6, 2.6)]
    provider = GridProvider(records)
    with patch("verdantrock_leads.scanning.fetch_boundary", return_value=boundary):
        first = scan_region(config, "MY", "Kuala Lumpur", grid_size=1,
                            provider=provider, max_scan_per_tile=1)
    assert first["status"] == "partial" and first["tiles"][0]["attempts"] == 1
    second = scan_region(config, "MY", "Kuala Lumpur", resume_job_id=first["job_id"],
                         provider=provider, max_scan_per_tile=10)
    assert second["status"] == "completed" and second["tiles"][0]["attempts"] == 2
    assert second["tiles"][0]["duplicates"] == 1
    with Session(engine) as session:
        assert len(session.scalars(select(SourceRecord)).all()) == 2


def test_explicit_industry_exclusion_keeps_reason(tmp_path):
    config = config_for(tmp_path)
    engine = create_engine(config.app.database_url)
    Base.metadata.create_all(engine)
    boundary = Boundary(box(100, 2, 102, 4), "https://example.org/boundary", "CC BY 4.0", "test")
    record = place("Concrete Imprint Empire", "imprint-1", 100.5, 2.5)
    with patch("verdantrock_leads.scanning.fetch_boundary", return_value=boundary):
        report = scan_region(config, "MY", "Kuala Lumpur", grid_size=1,
                             provider=GridProvider([record]), max_scan_per_tile=10)
    assert report["tiles"][0]["excluded"] == 1
    with Session(engine) as session:
        assessment = session.scalar(select(IndustryAssessment))
        assert assessment.status == "excluded"
        assert "concrete imprint" in assessment.evidence_json
        assert session.scalar(select(Company)) is None


def test_similar_plant_names_do_not_silently_merge(tmp_path):
    config = config_for(tmp_path)
    engine = create_engine(config.app.database_url)
    Base.metadata.create_all(engine)
    first = place("Buildcon Concrete Matrade Plant", "source-a", 101.5, 3.1)
    second = place("Builcon Concrete Matrade Plant", "source-b", 101.7, 3.2)
    match = classify(first, config.industries, config.scoring, config.taxonomy_map, config.roles)
    with Session(engine) as session, session.begin():
        persist(session, first, match)
    with Session(engine) as session:
        decision, candidate, reason = decide(session, second)
        assert decision == "review" and candidate is not None
        assert "similarity" in reason


def test_unknown_license_blocks_sales_even_after_independent_confirmations(tmp_path):
    config = config_for(tmp_path)
    engine = create_engine(config.app.database_url)
    Base.metadata.create_all(engine)
    record = place()
    record.source_license = None
    match = classify(record, config.industries, config.scoring, config.taxonomy_map, config.roles)
    with Session(engine) as session, session.begin():
        persist(session, record, match)
        add_review(session, record, "verify", match.evidence)
        session.flush()
        review_id = session.scalar(select(ReviewItem.id))
    with Session(engine) as session, session.begin():
        apply_action(session, review_id, "relevant", "reviewer", "Public product listing")
        apply_action(session, review_id, "verify", "reviewer", "Public registration",
                     dimension="existence", value="confirmed")
        company = session.scalar(select(Company))
        result = evaluate_company(session, company)
        assert result["license_status"] == "unknown"
        assert result["sales_export_eligible"] is False
        assert result["contact_completeness"] == 0
        assert result["truth_confidence_index"] is not None


def test_sample_metrics_need_complete_evidence_backed_labels(tmp_path):
    path = tmp_path / "labels.csv"
    fields = ["sample_id", "sample_type", "new_status", "human_label", "label_evidence", "reviewer"]
    rows = [
        {"sample_id": "a", "sample_type": "industry", "new_status": "matched",
         "human_label": "relevant", "label_evidence": "Public product page", "reviewer": "A"},
        {"sample_id": "b", "sample_type": "industry", "new_status": "review",
         "human_label": "relevant", "label_evidence": "Factory registry", "reviewer": "A"},
        {"sample_id": "c", "sample_type": "industry", "new_status": "matched",
         "human_label": "irrelevant", "label_evidence": "Service listing", "reviewer": "A"},
    ]
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    report = evaluate_sample(path)
    assert report["precision"] == 0.5 and report["recall"] == 0.5
    assert report["false_positives"] == 1 and report["false_negatives"] == 1
    rows[1]["human_label"] = ""
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    report = evaluate_sample(path)
    assert report["precision"] is None and report["recall"] is None
