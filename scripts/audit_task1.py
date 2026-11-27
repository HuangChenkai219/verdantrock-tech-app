"""Reproducible read-only audit of Task 1 rules and bounded scan order."""
import hashlib
import json
import re
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import yaml

from verdantrock_leads.config import Industry, Scoring, load_config
from verdantrock_leads.geo import fetch_boundary
from verdantrock_leads.models import MatchResult
from verdantrock_leads.providers import OvertureAdapter


def _contains(text: str, phrase: str) -> bool:
    phrase = phrase.casefold().replace("_", " ")
    return bool(re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", text.casefold().replace("_", " ")))


def classify(record, industries, rules):
    """Frozen Task 1 rule implementation for future comparisons."""
    best = MatchResult(match_score=0, status="unmatched")
    name, description = record.company_name, record.description or ""
    categories = [record.basic_category or "", *record.taxonomy]
    for industry in industries:
        exclusions = [word for words in industry.exclude.values() for word in words]
        if any(_contains(name + " " + description, word) for word in exclusions):
            continue
        taxonomy_hits = [word for word in industry.taxonomy if any(_contains(value, word) for value in categories)]
        name_hits = [word for words in industry.keywords.values() for word in words if _contains(name, word)]
        desc_hits = [word for words in industry.keywords.values() for word in words if _contains(description, word)]
        if not (taxonomy_hits or name_hits or desc_hits):
            continue
        signals = sum(bool(x) for x in (taxonomy_hits, name_hits, desc_hits))
        score = (rules.taxonomy_match if taxonomy_hits else 0) + (rules.specific_name_match if name_hits else 0)
        score += rules.description_match if desc_hits else 0
        if record.confidence is not None and record.confidence >= 0.8:
            score += rules.source_confidence_bonus
        if signals >= 2:
            score += rules.corroboration_bonus
        if industry.priority == "P3" and signals == 1:
            score = min(score, rules.vague_name_cap)
        score = min(100, score)
        candidate = MatchResult(industry_category=industry.id, lead_priority=industry.priority,
                                match_score=score,
                                status="matched" if score >= rules.high_threshold and signals >= 2 else "review",
                                evidence=([f"taxonomy:{x}" for x in taxonomy_hits] +
                                          [f"name:{x}" for x in name_hits] +
                                          [f"description:{x}" for x in desc_hits]))
        if candidate.match_score > best.match_score:
            best = candidate
    return best


def bucket(value, minimum, maximum, divisions=4):
    return min(divisions - 1, max(0, int((value - minimum) / (maximum - minimum) * divisions)))


def keep_sample(samples, label, record, match, limit=12):
    digest = hashlib.sha256(record.source_record_id.encode()).hexdigest()
    item = {"source_record_id": record.source_record_id, "company_name": record.company_name,
            "basic_category": record.basic_category, "taxonomy": record.taxonomy,
            "latitude": record.latitude, "longitude": record.longitude,
            "source_dataset": record.source_dataset, "source_license": record.source_license,
            "source_version": record.source_version, "match_status": match.status,
            "match_score": match.match_score, "evidence": match.evidence,
            "sample_reason": label, "human_label": None}
    samples[label].append((digest, item))
    samples[label].sort(key=lambda x: x[0])
    del samples[label][limit:]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--release", default="2026-09-23.1")
    args = parser.parse_args()
    from verdantrock_leads.multi_source.types import ProviderError
    raise ProviderError('worker_execution_required')
    config = load_config("config")
    root = Path("config/baselines")
    industries = [Industry.model_validate(item) for item in yaml.safe_load((root / "task1_industries.yaml").read_text(encoding="utf-8"))]
    scoring = Scoring.model_validate(yaml.safe_load((root / "task1_scoring.yaml").read_text(encoding="utf-8")))
    country = config.country("MY")
    region = config.region("MY", "Kuala Lumpur")
    boundary = fetch_boundary(country, region, config.app.request_timeout_seconds, config.app.user_agent)
    provider = OvertureAdapter(config.app.request_timeout_seconds, config.app.user_agent, release=args.release)
    counts = Counter()
    source_licenses = Counter()
    category_counts = Counter()
    first_cells = Counter()
    full_cells = Counter()
    samples = defaultdict(list)
    west, south, east, north = boundary.bbox
    for record in provider.iter_places(boundary.bbox, "MY", "Kuala Lumpur", 1_000_000, 500, 512):
        position = provider.scanned_records
        counts["valid_bbox_records"] += 1
        cell = f"{bucket(record.longitude, west, east)}-{bucket(record.latitude, south, north)}"
        full_cells[cell] += 1
        if position <= 50_000:
            first_cells[cell] += 1
        if not boundary.contains(record.longitude, record.latitude):
            counts["outside_administrative_boundary"] += 1
            continue
        counts["inside_administrative_boundary"] += 1
        if position <= 50_000:
            counts["inside_first_50000"] += 1
        else:
            counts["inside_after_50000"] += 1
        source_licenses[record.source_license or "UNKNOWN"] += 1
        if not record.basic_category and not record.taxonomy:
            counts["missing_all_category_fields"] += 1
            keep_sample(samples, "missing_category", record, classify(record, industries, scoring))
        if record.basic_category:
            category_counts[record.basic_category] += 1
        if any(ord(ch) > 127 for ch in record.company_name):
            counts["non_ascii_names"] += 1
        if record.address is None:
            counts["missing_address"] += 1
        if record.website is None:
            counts["missing_website"] += 1
        if record.phone is None:
            counts["missing_phone"] += 1
        if record.email is None:
            counts["missing_email"] += 1
        match = classify(record, industries, scoring)
        if match.status != "unmatched":
            counts["baseline_matched_or_review"] += 1
            keep_sample(samples, "baseline_matched", record, match)
        positive = any(_contains(record.company_name, term)
                       for industry in industries for terms in industry.keywords.values() for term in terms)
        excluded = any(_contains(record.company_name, term)
                       for industry in industries for terms in industry.exclude.values() for term in terms)
        if excluded and positive:
            counts["positive_keyword_with_exclusion"] += 1
            keep_sample(samples, "keyword_excluded", record, match)
        if match.status == "unmatched":
            counts["baseline_unmatched"] += 1
            if not positive:
                counts["no_configured_name_keyword"] += 1
            if record.basic_category or record.taxonomy:
                counts["unmatched_with_category"] += 1
            if any(_contains(record.company_name, term) for term in
                   ("construction", "material", "bahan binaan", "konkrit", "simen", "预制", "混凝土", "水泥")):
                keep_sample(samples, "related_word_unmatched", record, match)
            elif record.basic_category in ("manufacturer", "building_materials", "contractor", "home_service"):
                keep_sample(samples, "ambiguous_category", record, match)
        if position % 50_000 == 0:
            print(f"scanned={position} inside={counts['inside_administrative_boundary']}", flush=True)
    output = Path("data/diagnostics")
    output.mkdir(parents=True, exist_ok=True)
    report = {"source_version": provider.version(), "boundary_id": boundary.boundary_id,
              "boundary_license": boundary.license, "boundary_url": boundary.source_url,
              "bbox": boundary.bbox, "scanned_raw": provider.scanned_records,
              "invalid_records": provider.invalid_records, "decoded_bytes": provider.decoded_bytes,
              "limit_reached": provider.scanned_records >= 1_000_000,
              "counts": dict(counts), "source_licenses_inside": dict(source_licenses),
              "top_basic_categories": category_counts.most_common(30),
              "first_50000_cell_counts": dict(first_cells), "all_cell_counts": dict(full_cells),
              "sample_counts": {key: len(items) for key, items in samples.items()}}
    (output / "task1_audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    with (output / "task1_samples.jsonl").open("w", encoding="utf-8") as stream:
        for label, items in samples.items():
            for _, item in items:
                stream.write(json.dumps(item, ensure_ascii=False) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
