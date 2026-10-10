"""Reusable identity normalization independent of providers and storage."""
import re
import unicodedata
from urllib.parse import urlparse


COMPANY_SUFFIXES = {"sdn", "bhd", "ltd", "limited", "inc", "corp", "corporation", "llc", "co"}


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
