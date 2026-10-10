from pathlib import Path
from unittest.mock import patch
import pytest
from alembic import command
from alembic.config import Config as AlembicConfig
from shapely.geometry import box
from sqlalchemy import create_engine, inspect, select
from sqlalchemy.orm import Session
from verdantrock_leads.classifier import classify
from verdantrock_leads.cli import _csv_cell
from verdantrock_leads.config import load_config
from verdantrock_leads.dedupe import normalize_name
from verdantrock_leads.geo import Boundary
from verdantrock_leads.models import Base, Company, PlaceRecord, SourceRecord
from verdantrock_leads.providers import adapt_overture
from verdantrock_leads.runner import run
from verdantrock_leads.storage import persist


CONFIG = Path(__file__).resolve().parents[1] / "config"


def sample(source_id="id-1"):
    return PlaceRecord(source_provider="overture", source_record_id=source_id,
                       source_version="2026-09-23.1", source_dataset="meta",
                       company_name="Alpha Ready Mix Concrete Sdn Bhd", country_code="MY",
                       region="Kuala Lumpur", latitude=3.1, longitude=101.7,
                       address="1 Jalan Test", website="https://alpha.example", confidence=0.9,
                       basic_category="concrete_manufacturer", taxonomy=["concrete_manufacturer"])


def test_v2_adapter_preserves_missing_contact_fields():
    raw = {"id": "abc", "names": {"primary": "Concrete Works"},
           "bbox": {"xmin": 101.7, "ymin": 3.1},
           "taxonomy": {"primary": "concrete_manufacturer", "hierarchy": ["manufacturer", "concrete_manufacturer"]},
           "basic_category": "manufacturer", "sources": [{"dataset": "meta", "license": None}]}
    record = adapt_overture(raw, "2026-09-23.1", "MY", "Kuala Lumpur")
    assert record.taxonomy[-1] == "concrete_manufacturer"
    assert record.website is None and record.phone is None and record.email is None
    assert record.source_license is None


def test_classifier_requires_corroboration_for_high_priority():
    config = load_config(CONFIG)
    record = sample()
    match = classify(record, config.industries, config.scoring)
    assert match.industry_category == "ready_mix_concrete"
    assert match.match_score >= 80 and match.status == "matched"
    vague = record.model_copy(update={"company_name": "Building Materials Supplier", "basic_category": None,
                                      "taxonomy": [], "confidence": None})
    result = classify(vague, config.industries, config.scoring)
    assert result.match_score < 50 and result.status == "review"


def test_source_idempotence_and_conservative_merge(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'test.sqlite3'}")
    Base.metadata.create_all(engine)
    match = classify(sample(), load_config(CONFIG).industries, load_config(CONFIG).scoring)
    with Session(engine) as session, session.begin():
        assert persist(session, sample(), match) == "new"
    with Session(engine) as session, session.begin():
        assert persist(session, sample(), match) == "duplicate"
        assert persist(session, sample("id-2"), match) == "updated"
    with Session(engine) as session:
        assert len(session.scalars(select(Company)).all()) == 1
        assert len(session.scalars(select(SourceRecord)).all()) == 2
    assert normalize_name("Alpha Ready Mix Concrete Sdn Bhd") == "alpha ready mix concrete"


class FakeProvider:
    def version(self):
        return "2026-09-23.1"

    def iter_places(self, bbox, country_code, region, limit, batch_size, max_read_mb):
        yield sample()


def test_dry_run_does_not_create_database(tmp_path):
    config = load_config(CONFIG)
    db = tmp_path / "dry.sqlite3"
    config.app.database_url = f"sqlite:///{db}"
    config.app.log_dir = str(tmp_path / "logs")
    boundary = Boundary(box(101.6, 3.0, 101.8, 3.2), "https://example.org/boundary", "CC BY 4.0", "test")
    with patch("verdantrock_leads.runner.fetch_boundary", return_value=boundary):
        run_id, metrics = run(config, "MY", "Kuala Lumpur", dry_run=True, provider=FakeProvider())
    assert metrics.raw_candidates == 1 and metrics.industry_passed == 1
    assert not db.exists()
    assert (tmp_path / "logs" / f"{run_id}.log").exists()


def test_initial_migration_builds_six_tables(tmp_path):
    root = Path(__file__).resolve().parents[1]
    cfg = AlembicConfig(str(root / "alembic.ini"))
    cfg.set_main_option("script_location", str(root / "migrations"))
    db = tmp_path / "migrated.sqlite3"
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db.as_posix()}")
    command.upgrade(cfg, "head")
    tables = set(inspect(create_engine(f"sqlite:///{db.as_posix()}")).get_table_names())
    assert {"companies", "business_locations", "source_records", "search_tasks",
            "task_runs", "review_queue"} <= tables


def test_csv_export_does_not_execute_source_text():
    assert _csv_cell("=HYPERLINK(\"bad\")") == "'=HYPERLINK(\"bad\")"
