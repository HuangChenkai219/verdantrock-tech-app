"""Unlabeled real-sample workflow and honest classification metrics."""
import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from rapidfuzz.fuzz import ratio
from .classifier import classify
from .config import Config
from .models import PlaceRecord


FIELDS = ["sample_id", "sample_type", "source_record_id", "candidate_source_record_id",
          "company_name", "candidate_company_name", "basic_category", "taxonomy_json",
          "source_license", "source_version", "sample_reason", "baseline_status",
          "baseline_score", "new_status", "new_score", "new_industry", "new_role",
          "new_evidence_json", "human_label", "label_evidence", "reviewer", "reviewed_at"]


def _safe(value) -> str:
    if value is None:
        return ""
    text = str(value)
    return "'" + text if text.lstrip().startswith(("=", "+", "-", "@")) else text


def build_sample(config: Config, audit_jsonl: Path, output: Path, overwrite: bool = False) -> dict:
    if output.exists() and not overwrite:
        raise ValueError(f"Sample already exists: {output}")
    records = [json.loads(line) for line in audit_jsonl.read_text(encoding="utf-8").splitlines() if line]
    quotas = {"baseline_matched": 7, "related_word_unmatched": 10,
              "ambiguous_category": 7, "missing_category": 7}
    selected = defaultdict(list)
    for record in records:
        label = record["sample_reason"]
        if label in quotas and len(selected[label]) < quotas[label]:
            selected[label].append(record)
    rows = []
    seen = set()
    for label in quotas:
        for record in selected[label]:
            source_id = record["source_record_id"]
            if source_id in seen:
                continue
            seen.add(source_id)
            place = PlaceRecord(source_provider="overture", source_record_id=source_id,
                                source_version=record["source_version"], company_name=record["company_name"],
                                country_code="MY", latitude=record["latitude"], longitude=record["longitude"],
                                basic_category=record["basic_category"], taxonomy=record["taxonomy"],
                                source_license=record["source_license"])
            result = classify(place, config.industries, config.scoring, config.taxonomy_map, config.roles)
            rows.append({"sample_id": hashlib.sha256(f"industry:{source_id}".encode()).hexdigest()[:20],
                         "sample_type": "industry", "source_record_id": source_id,
                         "candidate_source_record_id": "", "company_name": record["company_name"],
                         "candidate_company_name": "", "basic_category": record["basic_category"],
                         "taxonomy_json": json.dumps(record["taxonomy"], ensure_ascii=False),
                         "source_license": record["source_license"], "source_version": record["source_version"],
                         "sample_reason": label, "baseline_status": record["match_status"],
                         "baseline_score": record["match_score"], "new_status": result.status,
                         "new_score": result.match_score, "new_industry": result.industry_category,
                         "new_role": result.role,
                         "new_evidence_json": json.dumps(result.evidence, ensure_ascii=False),
                         "human_label": "", "label_evidence": "", "reviewer": "", "reviewed_at": ""})
    matched = [record for record in records if record["sample_reason"] == "baseline_matched"]
    pairs = sorted(((ratio(a["company_name"].casefold(), b["company_name"].casefold()), a, b)
                    for index, a in enumerate(matched) for b in matched[index + 1:]),
                   key=lambda x: x[0], reverse=True)
    if pairs and pairs[0][0] >= 60:
        similarity, left, right = pairs[0]
        pair_key = ":".join(sorted((left["source_record_id"], right["source_record_id"])))
        rows.append({"sample_id": hashlib.sha256(f"duplicate:{pair_key}".encode()).hexdigest()[:20],
                     "sample_type": "fuzzy_duplicate", "source_record_id": left["source_record_id"],
                     "candidate_source_record_id": right["source_record_id"],
                     "company_name": left["company_name"],
                     "candidate_company_name": right["company_name"],
                     "basic_category": "", "taxonomy_json": "", "source_license": left["source_license"],
                     "source_version": left["source_version"],
                     "sample_reason": f"name_similarity_{round(similarity)}", "baseline_status": "",
                     "baseline_score": "", "new_status": "review", "new_score": "",
                     "new_industry": "", "new_role": "", "new_evidence_json": "[]",
                     "human_label": "", "label_evidence": "", "reviewer": "", "reviewed_at": ""})
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: _safe(row.get(key)) for key in FIELDS})
    return {"sample_count": len(rows), "industry_samples": sum(row["sample_type"] == "industry" for row in rows),
            "fuzzy_duplicate_samples": sum(row["sample_type"] == "fuzzy_duplicate" for row in rows),
            "human_labeled": 0, "output": str(output)}


def evaluate_sample(path: Path) -> dict:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    sample_ids = [row.get("sample_id", "") for row in rows]
    if not all(sample_ids) or len(set(sample_ids)) != len(sample_ids):
        raise ValueError("Missing or duplicate sample_id")
    industry = [row for row in rows if row.get("sample_type") == "industry"]
    for row in rows:
        label = row.get("human_label", "").strip()
        allowed = ("relevant", "irrelevant", "uncertain") if row.get("sample_type") == "industry" else (
            "same_company", "different_company", "uncertain")
        if label and label not in allowed:
            raise ValueError(f"Invalid human label in {row['sample_id']}: {label}")
        if label and (not row.get("label_evidence", "").strip() or not row.get("reviewer", "").strip()):
            raise ValueError(f"Label requires evidence and reviewer: {row['sample_id']}")
    complete = bool(industry) and all(row.get("human_label") in ("relevant", "irrelevant") for row in industry)
    report = {"sample_count": len(rows), "industry_sample_count": len(industry),
              "industry_labeled": sum(row.get("human_label") in ("relevant", "irrelevant") for row in industry),
              "duplicate_labeled": sum(row.get("sample_type") == "fuzzy_duplicate" and
                                       row.get("human_label") in ("same_company", "different_company") for row in rows),
              "review_ratio": (sum(row.get("new_status") == "review" for row in industry) / len(industry)
                               if industry else None),
              "precision": None, "recall": None, "false_positives": None, "false_negatives": None,
              "reason_metrics_unavailable": None}
    if not complete:
        report["reason_metrics_unavailable"] = "Industry sample lacks complete evidence-backed human labels"
        return report
    tp = sum(row["new_status"] == "matched" and row["human_label"] == "relevant" for row in industry)
    fp = sum(row["new_status"] == "matched" and row["human_label"] == "irrelevant" for row in industry)
    fn = sum(row["new_status"] != "matched" and row["human_label"] == "relevant" for row in industry)
    report.update({"precision": tp / (tp + fp) if tp + fp else None,
                   "recall": tp / (tp + fn) if tp + fn else None,
                   "false_positives": fp, "false_negatives": fn,
                   "reason_metrics_unavailable": None})
    return report
