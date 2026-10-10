"""Separate ODbL database; never joins or merges into proprietary enterprise tables."""
import json
from pathlib import Path
import sqlite3
from uuid import uuid4
from alembic import command
from alembic.config import Config
from .policy import allowed, PolicyError
from .types import Candidate
from .usage import timestamp


class ODbLStore:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists():
            with sqlite3.connect(self.path) as con:
                tables = {x[0] for x in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                if tables - {"alembic_version","osm_records","osm_assessments"}:
                    raise PolicyError("odbl_database_must_be_separate")
                revision = con.execute("SELECT version_num FROM alembic_version").fetchone()[0] if "alembic_version" in tables else None
                if revision != "osm0001":
                    backup = self.path.parent / "backups" / f"osm_before_upgrade_{uuid4().hex}.sqlite3"
                    backup.parent.mkdir(parents=True,exist_ok=True)
                    with sqlite3.connect(backup) as copy:
                        con.backup(copy)
                        if copy.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                            raise PolicyError("backup_integrity_failed")
        root = Path(__file__).resolve().parents[3]
        config = Config()
        config.set_main_option("script_location", str(root / "migrations_osm"))
        config.set_main_option("sqlalchemy.url", f"sqlite:///{self.path.resolve().as_posix()}")
        command.upgrade(config, "head")

    def save(self, candidate: Candidate, assessment: dict, rule_hash: str) -> bool:
        if candidate.source_provider != "osm" or not allowed("osm", "company_name", "odbl"):
            raise PolicyError("odbl_storage_denied")
        now = timestamp()
        with sqlite3.connect(self.path) as con:
            con.execute("BEGIN IMMEDIATE")
            exists = con.execute("SELECT 1 FROM osm_records WHERE source_record_id=?", (candidate.source_record_id,)).fetchone()
            con.execute("INSERT INTO osm_records VALUES (?,?,?,?,?,?) ON CONFLICT(source_record_id) DO UPDATE SET "
                        "content_json=excluded.content_json,last_seen_at=excluded.last_seen_at",
                        (candidate.source_record_id, candidate.model_dump_json(), now, now, "unknown", "unknown"))
            con.execute("INSERT INTO osm_assessments VALUES (?,?,?,?) ON CONFLICT(source_record_id,rule_hash) DO NOTHING",
                        (candidate.source_record_id, rule_hash, json.dumps(assessment,ensure_ascii=False), now))
            return not bool(exists)

    def records(self) -> list[Candidate]:
        with sqlite3.connect(self.path) as con:
            return [Candidate.model_validate_json(x[0]) for x in con.execute("SELECT content_json FROM osm_records")]

    def review_list(self) -> list[dict]:
        with sqlite3.connect(self.path) as con:
            rows = con.execute("SELECT source_record_id,content_json,industry_review,existence_review FROM osm_records").fetchall()
        return [{"id":i, "industry_review":s, "existence_review":e,
                 "evidence":json.loads(c)} for i,c,s,e in rows]

    def quality_report(self) -> dict:
        from .quality import assess_osm
        with sqlite3.connect(self.path) as con:
            rows = con.execute("SELECT source_record_id,content_json,industry_review,existence_review FROM osm_records").fetchall()
            records = []
            for identity,content,industry,exists in rows:
                assessment = con.execute("SELECT assessment_json,rule_hash FROM osm_assessments WHERE source_record_id=? ORDER BY measured_at DESC LIMIT 1",
                                         (identity,)).fetchone()
                result = assess_osm(Candidate.model_validate_json(content),json.loads(assessment[0]) if assessment else {},industry,exists)
                result["rule_hash"] = assessment[1] if assessment else None
                records.append(result)
        return {"provider":"osm","attribution":"© OpenStreetMap contributors","license":"ODbL-1.0",
                "license_url":"https://www.openstreetmap.org/copyright","record_count":len(records),
                "industry_candidates":sum(x["industry_match_status"] in {"matched","review"} for x in records),
                "pending_human_review":sum(x["industry_review"]=="unknown" for x in records),
                "industry_confirmed":sum(x["industry_review"]=="confirmed" for x in records),
                "existence_confirmed":sum(x["existence_review"]=="confirmed" for x in records),
                "records":records}
