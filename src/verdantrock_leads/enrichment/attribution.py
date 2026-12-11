"""Attribute explicit published claims without asserting identities or creating relations."""
from dataclasses import dataclass, replace
import re
from urllib.parse import urlsplit

from ..cleaning import normalize_match_text
from .contacts import extract_contacts
from .extractor import Page
from .offline_html import OfflineResult

RULESET = 'website-attribution.v1'
_PERSON = re.compile(r'^(?:we|our company)\b', re.I)
_INTRO = re.compile(r'^(?:(?:manufacturer|supplier|distributor)\s*:\s*(.+)|(.+?)\s+(?:says|said|states|stated|writes)\s*:)$', re.I)
_NAMED = re.compile(r"[^\W\d_][\w &'().\-]{1,119}$", re.UNICODE)
_VERBS = {
    'manufacture': 'manufactures', 'manufactures': 'manufactures',
    'produce': 'manufactures', 'produces': 'manufactures',
    'distribute': 'distributes', 'distributes': 'distributes',
    'sell': 'distributes', 'sells': 'distributes',
    'supply': 'supplies', 'supplies': 'supplies',
    'operate': 'operates', 'operates': 'operates',
    'own': 'owns_facility', 'owns': 'owns_facility',
    'use': 'uses_equipment', 'uses': 'uses_equipment',
}
_ACTION = re.compile(r'^(.+?)\s+(' + '|'.join(_VERBS) + r')\s+(.+)$', re.I)
_ROLE = re.compile(r'^(.+?)\s+(?:am|are|is)\s+(?:an?\s+|the\s+)?(manufacturer|distributor|supplier|contractor|retailer)\b(?:\s+of\s+(.+))?$', re.I)
_CONTACT = re.compile(r'^(.+?)\s+(registered address|contact address|production address|(?:sales |office )?(?:phone|telephone|email))\s*:\s*(.+)$', re.I)
_LINK_ACTOR = re.compile(r'^(.+?)\s+(?:sales |office )?(?:phone|telephone|email|contact)\s*:', re.I)
_LINK_LABEL = re.compile(r'^(?:\s*(?:contact|sales|email|office|enquiries|enquiry|mailto|e-mail|general))+\s*$', re.I)
_MANUFACTURED_BY = re.compile(r'^(.+?)\s+(?:is\s+)?manufactured\s+by\s+(.+)$', re.I)
_OPERATED_BY = re.compile(r'^(.+?)\s+(?:is\s+)?operated\s+by\s+(.+)$', re.I)
_INLINE_QUOTE = re.compile(r'“([^”]*)”?|(?<!\w)"([^"]*)"?')
_LOCAL_MANUFACTURE = re.compile(r'^(?:kami\s+mengeluarkan\s+|我们生产|本公司生产)\s*(.+?)[。！]?$', re.I)
_COMPANY_HEADING = re.compile(r'\b(?:ltd|limited|berhad|corporation|llc|inc)\.?$', re.I)
_FACILITY = re.compile(r'\b(?:factory|plant|facility|mill|works)\b', re.I)
_UNCERTAIN = re.compile(r'\b(?:may|might|could|plans? to|proposed|planned|not|never|reportedly|expected to)\b', re.I)
_PRODUCT_COLUMNS = {'manufacturer': 'manufactures', 'distributor': 'distributes', 'supplier': 'supplies'}
_ROLE_BY_RELATION = {'manufactures': 'manufacturer', 'distributes': 'distributor',
                     'supplies': 'supplier', 'supplies_equipment': 'equipment_supplier'}


@dataclass(frozen=True)
class Claim:
    subject: str
    relation: str
    object: str
    locator: str
    source_url: str
    content_sha256: str
    page_id: str
    status: str = 'observed'
    method: str = 'website_attribution'


@dataclass(frozen=True)
class Attribution:
    claims: tuple[Claim, ...]
    possible_duplicates: tuple[tuple[str, str], ...]
    mixed_subjects: bool


def _name(value):
    value = value.strip(' :')
    # Explicit verbs need a named subject, rather than an open-ended noun phrase.
    if (not _NAMED.fullmatch(value) or not value[0].isupper() or _UNCERTAIN.search(value)
            or re.match(r'^(?:the|a|an|it|they|our|we|this|that)\b', value, re.I)):
        return None
    return value


def _intro(text):
    match = _INTRO.fullmatch(text)
    return _name(match[1] or match[2]) if match else None


def _subject(value, publisher, implicit):
    if _PERSON.fullmatch(value):
        return implicit
    if normalize_match_text(value) == normalize_match_text(publisher):
        return publisher
    return _name(value)


def _sentences(text):
    # A period inside a domain or address is not a sentence separator.
    return re.split(r'(?<=[.!?])\s+(?=[A-Z“"])|;\s*', text)


def _text_claims(text, publisher, implicit, url, country):
    contact = _CONTACT.fullmatch(text)
    if contact:
        actor = _subject(contact[1], publisher, implicit)
        if not actor:
            return []
        label = contact[2].lower()
        if label.endswith(' address'):
            # Production addresses refer to a named facility, not a corporate mailing address.
            if label != 'production address' or _FACILITY.search(actor):
                return [(actor, label.replace(' ', '_'), contact[3], 'observed')]
            return [(actor, 'production_address', contact[3], 'unknown')]
        kind = 'email' if label.endswith('email') else 'phone'
        # Clearly labelled third-party contact observations are temporary only.
        host = urlsplit(url).hostname
        domain = contact[3].rsplit('@', 1)[-1]
        if kind == 'email' and actor != publisher and '@' in contact[3]:
            host = domain
        fragment = Page(url, text=f'{kind}: {contact[3]}')
        values = extract_contacts(fragment, host, country if actor == publisher else '')[kind]
        return [(actor, kind, value, 'observed') for value in values]

    role = _ROLE.fullmatch(text)
    if role and (actor := _subject(role[1], publisher, implicit)):
        value = 'contractor_or_service' if role[2].lower() == 'contractor' else role[2].lower()
        claims = [(actor, 'role', value, 'observed')]
        if role[3]:
            claims.extend((actor, relation, role[3], 'observed')
                          for relation, label in _ROLE_BY_RELATION.items() if label == value)
        return claims
    local = _LOCAL_MANUFACTURE.fullmatch(text)
    if local:
        return [(implicit or '', 'manufactures', local[1], 'observed' if implicit else 'unknown')]
    action = _ACTION.fullmatch(text)
    if not action:
        passive = _MANUFACTURED_BY.fullmatch(text) or _OPERATED_BY.fullmatch(text)
        if passive and (actor := _name(passive[2])) and not _UNCERTAIN.search(passive[1]):
            relation = 'operates' if 'operated by' in passive[0].lower() else 'manufactures'
            if relation == 'manufactures' or _FACILITY.search(passive[1]):
                return [(actor, relation, passive[1], 'observed')]
        return []
    actor = _subject(action[1], publisher, implicit)
    obj = action[3].strip()
    relation = _VERBS[action[2].lower()]
    if not actor or _UNCERTAIN.search(obj):
        return [(actor or '', relation, obj, 'unknown')]
    if relation in {'operates', 'owns_facility'}:
        facility, _, place = obj.partition(' in ')
        facility = facility.split(' at ', 1)[0]
        if not (_FACILITY.search(facility) or _name(facility)):
            return [(actor, relation, obj, 'unknown')]
        claims = [(actor, relation, facility, 'observed')]
        if place and _name(facility):
            claims.append((facility, 'located_in', place, 'observed'))
        return claims
    if relation == 'uses_equipment':
        equipment, _, location = obj.removeprefix('equipment: ').partition(' at ')
        if not location or not _FACILITY.search(location):
            return [(actor, relation, equipment, 'unknown')]
        return [(actor, relation, equipment, 'observed'), (location, 'has_equipment', equipment, 'observed')]
    if relation == 'supplies' and obj.lower().startswith('equipment:'):
        return [(actor, 'supplies_equipment', obj.split(':', 1)[1].strip(), 'observed')]
    if relation in {'distributes', 'supplies'} and (passive := _MANUFACTURED_BY.fullmatch(obj)):
        manufacturer = _name(passive[2])
        if manufacturer:
            product = passive[1]
            return [(actor, relation, product, 'observed'), (manufacturer, 'manufactures', product, 'observed')]
    return [(actor, relation, obj, 'observed')]


def _fragments(text, implicit):
    start = 0
    for quote in _INLINE_QUOTE.finditer(text):
        prefix = text[start:quote.start()].strip()
        attribution = _intro(_sentences(prefix)[-1])
        if prefix and not attribution:
            yield prefix, implicit, False
        yield quote[1] if quote[1] is not None else quote[2], attribution, True
        start = quote.end()
    if start < len(text):
        yield text[start:], implicit, False


def _rows(parsed):
    headers = {}
    for row in parsed.rows:
        if row.header:
            heads = [normalize_match_text(x) for x in row.cells]
            headers[row.table] = heads if len(heads) == len(set(heads)) else ()
            continue
        columns = headers.get(row.table, ())
        if len(columns) != len(row.cells):
            continue
        values = dict(zip(columns, row.cells, strict=True))
        product = values.get('product')
        if not product:
            continue
        for column, relation in _PRODUCT_COLUMNS.items():
            if actor := _name(values.get(column, '')):
                yield actor, relation, product, f'{row.locator}, {column} and product cells'


def _with_conflicts(claims):
    points = {}
    for claim in claims:
        if claim.status == 'observed' and claim.relation in {'located_in', 'production_address'}:
            key = (normalize_match_text(claim.subject), claim.relation)
            points.setdefault(key, set()).add(normalize_match_text(claim.object))
    return tuple(
        replace(c, status='conflict')
        if c.status == 'observed' and len(points.get((normalize_match_text(c.subject), c.relation), ())) > 1 else c
        for c in claims
    )


def attribute_page(parsed: OfflineResult, publisher: str, country: str) -> Attribution:
    """Construct page-bounded observations; the caller decides which fields are authorized."""
    unique = {}
    facilities = {}
    unlabelled_links = []
    mixed = parsed.status != 'parsed' or bool(parsed.rows or any(b.quoted for b in parsed.blocks))

    def add(actor, relation, obj, locator, status='observed', method='website_attribution'):
        if not obj or len(unique) >= 256:
            return
        if actor and normalize_match_text(actor) == normalize_match_text(publisher):
            actor = publisher
        key = tuple(map(normalize_match_text, (actor, relation, obj))) + (status,)
        unique.setdefault(key, Claim(actor, relation, obj, locator, parsed.page.url,
                                     parsed.content_sha256, parsed.page_id, status, method))
        if relation in {'operates', 'owns_facility'} and status == 'observed' and _name(obj):
            stem = normalize_match_text(re.sub(r'\s+(?:factory|plant|facility|works)$', '', obj, flags=re.I))
            facilities.setdefault(stem, set()).add(obj)

    section = publisher
    container = ()
    for block in parsed.blocks:
        if block.container != container:
            section = publisher if section == publisher else None
            container = block.container
        introduction = _intro(block.text)
        if introduction or block.heading:
            if introduction:
                section = introduction if block.heading else section
                mixed = mixed or introduction != publisher
            elif block.heading and normalize_match_text(block.text) == normalize_match_text(publisher):
                section = publisher
            elif block.heading:
                section = _name(block.text) if _COMPANY_HEADING.search(block.text) else (
                    publisher if section == publisher else None)
                mixed = mixed or section != publisher
            continue
        implicit = section if not block.quoted else _intro(block.introduction[0]) if block.introduction else None
        locator = block.locator
        if block.quoted and implicit:
            locator += f'; attribution {block.introduction[1]}'
        for fragment, speaker, inline_quote in _fragments(block.text, implicit):
            mixed = mixed or inline_quote
            for sentence in _sentences(fragment):
                sentence = sentence.strip(' .!?“”"')
                for actor, relation, obj, status in _text_claims(sentence, publisher, speaker, parsed.page.url, country):
                    add(actor, relation, obj, locator, status)
                    if status == 'observed' and relation in _ROLE_BY_RELATION:
                        add(actor, 'role', _ROLE_BY_RELATION[relation], locator)
                    mixed = mixed or status != 'observed' or bool(
                        actor and relation not in {'located_in', 'has_equipment', 'production_address'}
                        and normalize_match_text(actor) != normalize_match_text(publisher))
        if block.contact_links:
            label = _LINK_ACTOR.match(block.text) if len(block.contact_links) == 1 and len(_sentences(block.text)) == 1 else None
            actor = _subject(label[1], publisher, implicit) if label else None
            for href, position in block.contact_links:
                if actor:
                    host = urlsplit(parsed.page.url).hostname
                    if actor != publisher and href.startswith('mailto:') and '@' in href:
                        host = href.split('?', 1)[0].rsplit('@', 1)[-1]
                    contacts = extract_contacts(Page(parsed.page.url, contact_links=[href]), host,
                                                country if actor == publisher else '')
                    for field in ('phone', 'email'):
                        for value in contacts[field]:
                            add(actor, field, value, f'{position}; attribution {locator}', method='html_contact_link')
                    mixed = mixed or normalize_match_text(actor) != normalize_match_text(publisher)
                elif implicit == publisher and not block.quoted and href.startswith('mailto:') and (
                        not block.text or _LINK_LABEL.fullmatch(block.text)):
                    unlabelled_links.append((href, position))
                else:
                    mixed = True

    for actor, relation, product, locator in _rows(parsed):
        add(actor, relation, product, locator, method='website_table')
        add(actor, 'role', _ROLE_BY_RELATION[relation], locator, method='website_table')
    for product in parsed.products:
        for relation, actor, jurisdiction in product.actors:
            status = ('unknown' if jurisdiction and jurisdiction.upper() != country
                      and normalize_match_text(actor) == normalize_match_text(publisher) else 'observed')
            add(actor, relation, product.observation.value, product.observation.locator, status=status, method='jsonld')
            mixed = mixed or normalize_match_text(actor) != normalize_match_text(publisher)
        if product.has_actor_reference and not product.actors:
            add('', 'product_owner', product.observation.value, product.observation.locator, 'unknown', 'jsonld')
            mixed = True
    for org in parsed.page.organizations:
        name = org.get('legalName') or org.get('name')
        mixed = mixed or bool(name and normalize_match_text(name) != normalize_match_text(publisher))

    if not mixed:
        host = urlsplit(parsed.page.url).hostname
        for href, locator in unlabelled_links:
            contacts = extract_contacts(Page(parsed.page.url, contact_links=[href]), host, country)
            for value in contacts['email']:
                add(publisher, 'email', value, locator, method='html_contact_link')

    aliases = tuple((a, b) for names in facilities.values() if len(names) > 1
                    for a, b in zip(sorted(names)[:-1], sorted(names)[1:]))
    return Attribution(_with_conflicts(unique.values()), aliases, mixed)
