"""Exercise the public review CLI against a disposable copy of the real database."""
import csv
import json
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path
from uuid import uuid4


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RUN_DIR = DATA / f"review-cli-smoke-{uuid4().hex[:8]}"
CLONE = RUN_DIR / "leads.sqlite3"
CONFIG = RUN_DIR / "config"
EXPORT = RUN_DIR / "review.csv"
IMPORT = RUN_DIR / "review-import.csv"


def command(*args: str, success: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run([sys.executable, "-m", "verdantrock_leads.cli",
                             "--config-dir", str(CONFIG), *args], cwd=ROOT,
                            text=True, capture_output=True, check=False)
    if (result.returncode == 0) != success:
        raise AssertionError(f"Unexpected CLI result for {args}: {result.stderr}")
    return result


def main() -> None:
    DATA.mkdir(exist_ok=True)
    CONFIG.mkdir(parents=True)
    with sqlite3.connect(DATA / "leads.sqlite3") as source, sqlite3.connect(CLONE) as destination:
        source.backup(destination)
    for path in (ROOT / "config").glob("*.yaml"):
        shutil.copy2(path, CONFIG / path.name)
    (CONFIG / "app.yaml").write_text(
        (CONFIG / "app.yaml").read_text(encoding="utf-8").replace(
            "sqlite:///data/leads.sqlite3", f"sqlite:///{CLONE.as_posix()}"),
        encoding="utf-8")
    with sqlite3.connect(CLONE) as db:
        review_id = db.execute("""SELECT q.id FROM review_queue q
            JOIN source_records s ON s.source_provider=q.source_provider
              AND s.source_record_id=q.source_record_id
            WHERE q.status='open' ORDER BY q.created_at DESC LIMIT 1""").fetchone()[0]
    initial = json.loads(command("review", "show", "--id", review_id).stdout)
    assert initial["verification"] == {key: "unknown" for key in (
        "industry_relevance", "existence", "contact", "purchase_need")}
    decision = json.loads(command("review", "decide", "--id", review_id,
                                  "--actor", "CLI smoke test", "--reason", "Isolated workflow test",
                                  "--action", "relevant", "--expected-status", "open").stdout)
    after_decision = json.loads(command("review", "show", "--id", review_id).stdout)
    assert after_decision["status"] == "confirmed_related"
    assert after_decision["verification"]["industry_relevance"] == "confirmed"
    assert all(after_decision["verification"][key] == "unknown" for key in (
        "existence", "contact", "purchase_need"))
    command("review", "verify", "--id", review_id, "--actor", "CLI smoke test",
            "--reason", "Isolated workflow test", "--dimension", "existence",
            "--value", "confirmed", "--expected-status", "confirmed_related")
    command("review", "undo", "--id", review_id, "--actor", "CLI smoke test",
            "--reason", "Undo isolated existence verification")
    after_undo = json.loads(command("review", "show", "--id", review_id).stdout)
    assert after_undo["verification"]["existence"] == "unknown"
    assert after_undo["verification"]["industry_relevance"] == "confirmed"
    command("review", "export", "--output", str(EXPORT), "--overwrite")
    with EXPORT.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert any(row["review_id"] == review_id for row in rows)
    row = next(row for row in rows if row["review_id"] == review_id)
    row.update({"operation_id": f"smoke-import-{uuid4().hex}", "action": "defer",
                "actor": "CLI smoke test", "review_reason": "Isolated CSV import test",
                "expected_status": "confirmed_related"})
    with IMPORT.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerow(row)
    command("review", "import", "--input", str(IMPORT))
    assert json.loads(command("review", "show", "--id", review_id).stdout)["status"] == "deferred"
    duplicate = command("review", "import", "--input", str(IMPORT), success=False)
    assert "Duplicate operation_id" in duplicate.stderr
    print(json.dumps({"isolated_database": str(CLONE), "review_id": review_id,
                      "decision_action_id": decision["action_id"],
                      "final_status": "deferred",
                      "existence_after_undo": after_undo["verification"]["existence"],
                      "exported_review_rows": len(rows), "duplicate_import_rejected": True,
                      "real_database_modified": False},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
