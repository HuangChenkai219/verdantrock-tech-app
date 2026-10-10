"""Lawful, conservative overlap counts. No merge and no Google derived identities."""
from ..cleaning import normalize_match_text, website_domain
from .policy import require_comparison
from .types import Candidate


def overlap(left: list[Candidate], right: list[Candidate]) -> dict:
    require_comparison({x.source_provider for x in left + right})
    overlaps, ambiguous = 0, 0
    matched_right = set()
    for a in left:
        possible = []
        for index, b in enumerate(right):
            if a.country_code != b.country_code:
                continue
            name = normalize_match_text(a.company_name or "")
            same_name = bool(name and name == normalize_match_text(b.company_name or ""))
            domain = website_domain(a.website)
            same_domain = bool(domain and domain == website_domain(b.website))
            if same_name and same_domain:
                possible.append(index)
            elif same_name:
                ambiguous += 1
        if possible:
            overlaps += 1
            matched_right.update(possible)
    return {"possible_overlap":overlaps, "left_without_confident_overlap":len(left)-overlaps,
            "right_without_confident_overlap":len(right)-len(matched_right), "ambiguous_name_pairs":ambiguous,
            "auto_merged":0, "basis":"exact_normalized_name_and_same_domain; incomplete data means unknown overlap"}
