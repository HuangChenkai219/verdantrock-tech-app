"""Reusable identity normalization independent of providers and storage."""
import re
import unicodedata
from urllib.parse import urlparse


COMPANY_SUFFIXES = {"sdn", "bhd", "ltd", "limited", "inc", "corp", "corporation", "llc", "co"}
CLAUSE_BREAK = re.compile(r"[.!?;:\n。！？；：]+|\b(?:but|however|whereas|instead(?!\s+of\b))\b|但是|然而|而是",
                          re.IGNORECASE)
NEGATED_CLAIM = re.compile(
    r"\b(?:no|not(?!\s+only\b)|never|neither|nor|without|except|instead\s+of|rather\s+than)\b|n['’]t\b|"
    r"不(?:再|会|能)?(?:生产|制造|供应|销售|提供|经营)|没有|并非|从未|未(?:生产|供应)|暂无",
    re.IGNORECASE,
)


def normalize_name(value: str) -> str:
    words = re.findall(r"\w+", value.casefold(), flags=re.UNICODE)
    while words and words[-1] in COMPANY_SUFFIXES:
        words.pop()
    return " ".join(words)


def website_domain(value: str | None) -> str | None:
    if not value:
        return None
    parsed = urlparse(value if "://" in value else "https://" + value)
    host = parsed.hostname
    return host.removeprefix("www.").casefold() if host else None


def normalize_match_text(value: str) -> str:
    """Normalize Latin punctuation/accents and Unicode width without transliterating CJK."""
    value = unicodedata.normalize("NFKC", value).casefold().replace("_", " ")
    value = "".join(ch for ch in unicodedata.normalize("NFKD", value)
                    if not unicodedata.combining(ch))
    return re.sub(r"[^\w\u3400-\u9fff]+", " ", value).strip()


def contains_phrase(text: str, phrase: str) -> bool:
    haystack = normalize_match_text(text)
    needle = normalize_match_text(phrase)
    if not needle:
        return False
    if any("\u3400" <= char <= "\u9fff" for char in needle):
        return needle.replace(" ", "") in haystack.replace(" ", "")
    return bool(re.search(r"(?<!\w)" + re.escape(needle) + r"(?!\w)", haystack))


def affirmed_claim_clauses(text: str) -> tuple[str, ...]:
    """Keep clauses without explicit negation for conservative business-evidence matching."""
    return tuple(clause for part in CLAUSE_BREAK.split(unicodedata.normalize('NFKC', text))
                 if (clause := part.strip()) and not NEGATED_CLAIM.search(clause))
