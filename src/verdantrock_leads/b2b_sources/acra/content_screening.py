"""Local screening of corporate registration values before any raw retention.

These signals support a bounded content decision. They neither identify people
by name nor establish third-party rights, ownership or current industry activity.
"""
import re
from unicodedata import category, normalize

from .pinned_csv import COLUMNS, FILTERS, CsvRejected, csv_value_shape
from .ssic import normalized


POLICY_REVISION = 'acra-c-content-screen-v1'
PASS, OUT_OF_SCOPE, REVIEW_REQUIRED = 'pass', 'out_of_scope', 'review_required'
FIXED_VALUES = {COLUMNS[index]: value for index, value in FILTERS.items()}
TEXT_FIELDS = {'entity_name', 'primary_ssic_description', 'secondary_ssic_description'}
ABSENT_TEXT = {'', 'na', 'n a', 'none', 'null'}

DOCUMENT_LABEL = re.compile(
    r'\b(?:nric|fin|passport|national\s+id|identity\s+card)\s*(?:no\.?|number)?\s*[:=#]?\s*'
    r'(?=[a-z0-9]{0,3}\d)[a-z0-9][a-z0-9 .-]{4,}[a-z0-9]\b', re.I)
NRIC_SHAPE = re.compile(r'(?<!\w)[stfgm][ -]?\d{7}[ -]?[a-z](?!\w)', re.I)
PERSONAL_LABEL = re.compile(r'\b(?:attn\.?|attention|director|officer|contact person|sole proprietor|'
                            r'individual|date of birth|dob)\s*[:=]\s*\S', re.I)
CONTACT = re.compile(
    r'[\w.!#$%&\x27*+/=?^`{|}~-]+\s*@\s*[\w.-]+\.[a-z]{2,}\b'
    r'|\b(?:https?://|mailto:|tel:|www\.)\S+'
    r'|(?<!\w)\+65[\s.-]*[3689]\d{3}[\s.-]*\d{4}\b'
    r'|\b(?:telephone|tel\.?|phone|mobile|fax|call|whats\s*app|wechat)\s*(?::|=)?\s*'
    r'(?:\+\s*\d{1,3}[\s.-]*)?\(?\d[\d ().-]{5,}\d\b', re.I)
ADDRESS_LABEL = re.compile(
    r'\b(?:(?:home|residential|postal|mailing|office|registered|personal)\s+address|'
    r'address)\s*[:=]\s*\S|\bp\.?\s*o\.?\s+box\s*\d+\b', re.I)
ADDRESS_SHAPE = re.compile(r'#\s*\d{1,3}\s*-\s*\d{1,4}\b|\bsingapore\s+\d{6}\b', re.I)
THIRD_PARTY_NOTICE = re.compile(
    r'©|℗|\b(?:all\s+rights\s+reserved|copyright\s+notice|used\s+under\s+licen[cs]e|'
    r'reproduction\s+prohibited|permission\s+required)\b', re.I)
PERSON_PREFIX = re.compile(r'^(?:mr|mrs|ms|miss|madam|mdm|dr)\s', re.I)
COMPANY_SUFFIX = re.compile(r'\b(?:ltd|limited|corporation|corp|inc|incorporated)\b', re.I)
INDUSTRY_TEXT = re.compile(
    r'\b(?:manufactur\w*|produc\w*|wholesale|retail|construction|contractors?|holding\w*|activit\w*|'
    r'services?|management|installation|repair|processing|consult\w*|trad\w*|distribution|rental|'
    r'letting|supply|operation\w*|leasing|transport\w*|storage|insurance|financ\w*|communications?|'
    r'engineering|development|education\w*|agriculture|farming|health\w*)\b')


def _activity_compatible(description, code, ssic_rules):
    if not code:
        return False
    if code == '23951':
        # Reuse the registered activity; allow the supply/production phrasing
        # used in the C projection as well as the taxonomy's ready-mix wording.
        terms = set(description.split())
        production = any(term.startswith(('manufactur', 'produc', 'batch')) for term in terms)
        return ('concrete' in terms and (production or 'ready mix' in description or 'dry mix' in description)
                and not terms.intersection({'wholesale', 'retail'}))
    rule = (ssic_rules or {}).get(code)
    if rule is not None:
        return all(normalized(anchor) in description for anchor in rule.anchors)
    # A secondary code need not be in the project's construction subset. Accept
    # coherent industry wording there without inferring the unreviewed mapping.
    return bool(INDUSTRY_TEXT.search(description))


def screen_value(field, value, *, ssic_code=None, ssic_rules=None, fixed_values=None, check_activity=True):
    """Return a disposition and fixed diagnostic code for a validated value."""
    if field not in COLUMNS:
        return OUT_OF_SCOPE, 'unapproved_field'
    scope = FIXED_VALUES if fixed_values is None else fixed_values
    if not isinstance(value, str) or (field in scope and value != scope[field]):
        return OUT_OF_SCOPE, 'outside_scope'
    if field not in TEXT_FIELDS:
        return PASS, None  # Structural and lexical types have already been validated.

    text = normalize('NFKC', value).strip()
    if DOCUMENT_LABEL.search(text):
        return OUT_OF_SCOPE, 'identity_document'
    if CONTACT.search(text):
        return OUT_OF_SCOPE, 'contact_detail'
    if ADDRESS_LABEL.search(text):
        return OUT_OF_SCOPE, 'address_detail'
    if PERSONAL_LABEL.search(text):
        return OUT_OF_SCOPE, 'individual_detail'
    if any(category(char) in {'Cc', 'Cf', 'Cs'} for char in value):
        return REVIEW_REQUIRED, 'obscured_value'
    if NRIC_SHAPE.search(text):
        return REVIEW_REQUIRED, 'possible_identity_document'
    if ADDRESS_SHAPE.search(text):
        return REVIEW_REQUIRED, 'possible_address'
    if THIRD_PARTY_NOTICE.search(text):
        return REVIEW_REQUIRED, 'third_party_notice'

    semantics = normalized(text)
    if field == 'entity_name':
        if PERSON_PREFIX.search(semantics) and not COMPANY_SUFFIX.search(semantics):
            return REVIEW_REQUIRED, 'ambiguous_registrant'
    elif check_activity and semantics not in ABSENT_TEXT and not _activity_compatible(semantics, ssic_code, ssic_rules):
        return REVIEW_REQUIRED, 'activity_description_conflict'
    return PASS, None


def require_screened_rows(rows, *, ssic_rules=None, line_numbers=None, fixed_values=None, measured_activity_fields=None):
    """Reject the whole projection if a value is unapproved or unresolved."""
    def reject(outcome, reason, field=None):
        code = 'content_out_of_scope' if outcome == OUT_OF_SCOPE else 'content_review_required'
        error = CsvRejected(code, 'content_screening', field=field,
                            line=line_numbers[index] if line_numbers is not None else None,
                            count=len(row))
        error.rejection['reason'] = reason
        if field is not None and isinstance(row[field], str):
            error.rejection['value_shape'] = csv_value_shape(field, row[field])
        raise error

    for index, row in enumerate(rows):
        if row.keys() != set(COLUMNS):
            reject(OUT_OF_SCOPE, 'unapproved_projection')
        activity_conflict = None
        for field in COLUMNS:
            code = row['primary_ssic_code'] if field.startswith('primary_') else row['secondary_ssic_code']
            outcome, reason = screen_value(field, row[field], ssic_code=code, ssic_rules=ssic_rules,
                                           fixed_values=fixed_values,
                                           check_activity=measured_activity_fields is None or field in measured_activity_fields)
            if measured_activity_fields is not None and reason == 'activity_description_conflict':
                activity_conflict = activity_conflict or field
                continue  # Complete the sensitive-content checks before allowing a row exclusion.
            if outcome != PASS:
                reject(outcome, reason, field)
        if activity_conflict is not None:
            reject(REVIEW_REQUIRED, 'activity_description_conflict', activity_conflict)
