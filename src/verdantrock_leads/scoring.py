"""Industry relevance score, distinct from data quality and commercial value."""
from .config import Scoring


def score_evidence(rules: Scoring, *, specific_taxonomy: bool, broad_producer: bool,
                   strong_name: bool, weak_name: bool, description_hit: bool,
                   role: str, role_conflict: bool, compound_product_plant: bool,
                   priority: str) -> int:
    score = rules.taxonomy_match if specific_taxonomy else 0
    score += rules.broad_taxonomy_bonus if broad_producer else 0
    score += rules.specific_name_match if strong_name else (rules.weak_name_match if weak_name else 0)
    score += rules.description_match if description_hit else 0
    if role == "producer" and priority in ("P1", "P2"):
        score += rules.producer_role_bonus
    elif role == "distributor":
        score += rules.distributor_role_bonus
    elif role == "contractor":
        score -= rules.contractor_penalty
    elif role == "retailer":
        score -= rules.retailer_penalty
    if compound_product_plant:
        score += rules.specific_compound_bonus
    if sum((specific_taxonomy, strong_name or weak_name, description_hit, broad_producer)) >= 2:
        score += rules.corroboration_bonus
    if role_conflict:
        score -= rules.contractor_penalty // 2
    if priority == "P3" and not (specific_taxonomy or strong_name):
        score = min(score, rules.vague_name_cap)
    return max(0, min(100, score))
