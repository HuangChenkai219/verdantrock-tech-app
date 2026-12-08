"""Artificial OSS-P0-01 inputs and hand-labeled HTML text."""

from dataclasses import dataclass
from html import escape

URL = "https://northstar.example.invalid/products"
EMAIL = "sales@northstar.example.invalid"
PHONE = "+6560000000"
RECEIPT = "approved-fixture-r1"


@dataclass(frozen=True)
class PageCase:
    name: str
    title: str
    html: str
    body_truth: str


def page(name, title, parts, *, main=None, chrome="", head=""):
    body = "".join(f"<p>{escape(part)}</p>" for part in parts) if main is None else main
    html = (
        f"<!doctype html><html><head><title>{escape(title)}</title>{head}</head>"
        f"<body>{chrome}<main><article>{body}</article></main></body></html>"
    )
    return PageCase(name, title, html, " ".join(parts))


PAGES = (
    page("business", "Northstar Materials", (
        "Our northern batching plant produces ready mixed concrete for local industrial projects.",
        "The plant operates two controlled mixing lines and publishes batch quality records.",
        "Technical inquiries are handled by the company sales office during ordinary business hours.",
    ), chrome=(
        f'<nav><a href="/contact">Contact index</a></nav><aside>Newsletter subscription</aside>'
        f'<footer><a href="mailto:{EMAIL}">Sales office</a>'
        f'<a href="tel:{PHONE}">Company telephone</a></footer>'
    ), head=(
        '<script type="application/ld+json">{"@type":"Organization",'
        '"name":"Northstar Materials","url":"https://northstar.example.invalid"}</script>'
    )),
    page("long_navigation", "Manufacturing handbook", (
        "Fine aggregates are stored in dedicated covered bays before automated dosing.",
        "Operators sample incoming material to document moisture and consistency each morning.",
        "The plant uses recorded batch sequences to trace each manufacturing operation.",
        "Maintenance staff inspect conveyors before the second shift begins.",
        "Each returned sample is assigned to a controlled reference batch.",
        "A laboratory technician reviews strength results before releasing each test report.",
        "Approved mixtures are stored as versioned recipes with dates and equipment settings.",
        "Customers may request the technical product sheet for the appropriate grade.",
    ), chrome="<nav>" + "".join(f"<a>Menu section entry {i}</a>" for i in range(1, 33)) + "</nav>"),
    page("product", "Precast specification", (
        "The facility produces precast retaining panels using reusable steel moulds.",
        "Each panel is marked with its casting date and production batch.",
        "Engineers must review the installation specification before approving a configuration.",
    ), chrome="<aside>Offer voucher promotional coupon</aside>"),
    page("table", "Production table", (
        "The following table lists the nominal size and curing cycle.",
        "Product", "Size", "Cycle", "Precast pile", "600 mm", "12 hours",
    ), main=(
        "<p>The following table lists the nominal size and curing cycle.</p>"
        "<table><thead><tr><th>Product</th><th>Size</th><th>Cycle</th></tr></thead>"
        "<tbody><tr><td>Precast pile</td><td>600 mm</td><td>12 hours</td></tr></tbody></table>"
    )),
    page("bilingual", "Batch plant 配料工厂", (
        "本工厂提供再生材料配比试验，并记录每批生产参数。",
        "The trial line accepts controlled batches for independent laboratory testing.",
        "配料参数、设备标识和样品编号由工厂记录。",
    ), chrome="<nav>菜单 首页 Home</nav>"),
    page("malformed", "Irregular HTML", (
        "The milling facility produces fine mineral powder for concrete applications.",
        "The operator checks the grinding equipment during each shift.",
    ), main=(
        "<p>The milling facility produces fine mineral powder for concrete applications."
        "<p><b>The operator checks the grinding equipment during each shift."
    )),
    page("short", "Dispatch", ("Dispatch closes at noon.",), chrome="<aside>Advertising placement</aside>"),
    page("duplicate", "Repeated boilerplate", ("The factory dispatches products on weekdays.",),
         main="<p>The factory dispatches products on weekdays.</p>" * 3,
         chrome="<nav>Trending topics user comments</nav>"),
    page("static_dynamic", "Order portal", ("Batch documents are available upon written request.",),
         chrome='<script>const pageText = "Invented capacity never appears in the static page";</script>'
         '<template>Hydrated page content is intentionally missing</template>'),
)

REJECTIONS = (
    ("empty", b"", None, "empty", "empty_html"),
    ("invalid_encoding", b"\xff", "utf-8", "rejected", "decode_failed"),
    ("unsupported_encoding", b"<p>Hello</p>", "utf-7", "rejected", "encoding_not_supported"),
    ("oversized", b"x" * 1_048_577, None, "rejected", "html_too_large"),
    ("invalid_jsonld", b'<script type="application/ld+json">{"a":1,"a":2}</script>',
     None, "partial", "jsonld_invalid"),
)

OBSERVATION_TYPES = {
    "ordinal": "int64", "observation_id": "string", "entity_id": "string",
    "company_name": "string", "country": "string", "region": "string",
    "authority": "string", "registration_id": "string", "phone": "string",
    "source_record_id": "string", "source_version": "string",
    "observed_at": "timestamp[us]", "staff_size": "int64", "production": "string",
    "received_state": "string",
}
DIRECTORY_TYPES = {
    "country": "string", "authority": "string", "registration_id": "string", "directory_ref": "string",
}
NULL_MARKER = "\\N"


def observations(groups):
    """Five observations per entity, including one exact logical copy and ties."""
    jurisdictions = [("SG", "registry-a"), ("MY", "registry-b"), ("GB", "registry-c")]
    for group in range(groups):
        country, authority = jurisdictions[group % len(jurisdictions)]
        registration = f"{group // 3:010}" if group % 17 else None
        for step, day in enumerate((1, 2, 3, 3, 3)):
            yield {
                "ordinal": group * 5 + step,
                "observation_id": f"obs-{group:06}-{min(step, 3)}",
                "entity_id": f"entity-{group:06}",
                "company_name": f"合成材料 {group % 57:03}",
                "country": country,
                "region": "" if group % 19 == 0 else "WEST",
                "authority": authority,
                "registration_id": registration,
                "phone": "+6560000000" if group % 5 else None,
                "source_record_id": f"{group:09}",
                "source_version": f"fixture-{1 if step == 0 else 2}",
                "observed_at": f"2026-01-{day:02}T08:00:00",
                "staff_size": None if group % 7 == 0 else group % 10,
                "production": (None, "", "UNKNOWN", "evidenced")[group % 4],
                "received_state": "invalid" if step == 0 else "active",
            }


def directory(groups):
    jurisdictions = [("SG", "registry-a"), ("MY", "registry-b"), ("GB", "registry-c")]
    for group in range(groups):
        if group % 11 and group % 17:
            country, authority = jurisdictions[group % len(jurisdictions)]
            yield dict(country=country, authority=authority, registration_id=f"{group // 3:010}",
                       directory_ref=f"{RECEIPT}-{group}")
