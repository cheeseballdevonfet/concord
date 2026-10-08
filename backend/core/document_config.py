"""Outbound-DOCUMENT presentation config resolver (2026-07-22, ask-7/ask-8).

The versioned, audited read/write layer over models.DocumentConfig - the
document analogue of engine.resolve_config and recon_config, and DELIBERATELY
SEPARATE from both:

  - engine ConfigKey (seam (a)) decides what a partner is PAID;
  - ReconConfigKey decides how a statement is MATCHED;
  - DocumentConfigKey decides only what an outbound document PRINTS.

Nothing here enters the money path. A home state changes CGST+SGST into IGST on
the FACE of the payout advice; the GST amount (18%) and the net payable are
identical either way.

CONFIG, NOT CODE: invoices.py reads the company state / HSN-SAC / payment terms
from HERE, never a hardcoded constant.

NO SAFE DEFAULT, ON PURPOSE. recon_config can fall back to "tolerance 0" because
exact-match is a defensible, conservative behaviour. There is no conservative
guess for "which state are we registered in" or "what HSN applies" - a wrong one
prints a wrong tax split on a partner-facing document. So an unset key resolves
to None and the document renders a LOUD "not on record" marker instead. All
three values are finance inputs owed as of 2026-07-22 and are UNSET in code.
"""
from django.db import transaction

from core import models

# The audited action name (single source; audit.py labels it).
AUDIT_ACTION = 'document_config_created'


def _resolve(key, as_of):
    """The active value for `key` effective on-or-before `as_of`, or None.
    Latest non-archived effective_month wins (engine.resolve_config's rule)."""
    return (models.DocumentConfig.objects
            .filter(key=key, is_archived=False, effective_month__lte=as_of)
            .order_by('-effective_month', '-id')
            .values_list('value', flat=True)
            .first())


def home_state_code(as_of):
    """BeyondSure's own GST state code at `as_of`, or None when not on record.

    None is NOT an error - it is the honest answer that propagates to an
    UNKNOWN place of supply, which withholds the tax split on the document.
    """
    return _resolve(models.DocumentConfigKey.HOME_STATE_CODE, as_of)


def hsn_sac_code(as_of):
    """The HSN/SAC printed for the referral-fee line, or None (not on record).
    The 2026-07-22 invoice-template reading confirmed this is a mandatory field
    on a compliant document; the VALUE is still owed from finance."""
    return _resolve(models.DocumentConfigKey.HSN_SAC_CODE, as_of)


def payment_terms(as_of):
    """The payment-terms line printed on the payout advice, or None."""
    return _resolve(models.DocumentConfigKey.PAYMENT_TERMS, as_of)


def entity_address(as_of):
    """PARTNER-DOC-FMT-1: the paying entity's registered address printed on
    the payout advice, or None (not on record - printed as such)."""
    return _resolve(models.DocumentConfigKey.ENTITY_ADDRESS, as_of)


def entity_gstin(as_of):
    """PARTNER-DOC-FMT-1: the paying entity's own GSTIN, or None."""
    return _resolve(models.DocumentConfigKey.ENTITY_GSTIN, as_of)


def entity_pan(as_of):
    """PARTNER-DOC-FMT-1: the paying entity's own PAN, or None."""
    return _resolve(models.DocumentConfigKey.ENTITY_PAN, as_of)


# PAY-4 / AUD-P3-002: what a document prints when nobody has said which entity
# raises it. LOUD by construction - it is not a name, so it can never be
# mistaken for one on a partner's desk, and it is the SAME marker the unset
# HSN/payment-terms fields already use.
ENTITY_NOT_ON_RECORD = 'ENTITY NAME NOT ON RECORD'


def entity_name(as_of):
    """The legal name of the entity raising the payout at `as_of`, or None when
    not on record (D-14: SHRIGODA INSURANCE BROKERS LIMITED per the GST
    certificate, set as DATA - never defaulted in code).

    THERE IS DELIBERATELY NO FALLBACK. A hardcoded default is exactly the
    defect this replaces: 'BeyondSure' printed on every document for weeks
    because it was a constant nobody had to decide. An unset key renders
    ENTITY_NOT_ON_RECORD, which is impossible to mistake for a legal name."""
    return _resolve(models.DocumentConfigKey.ENTITY_NAME, as_of)


def entity_name_or_marker(as_of):
    """`entity_name` with the LOUD marker substituted - the ONE call every
    document builder and export uses, so no surface has to remember the
    fallback rule (and none can invent its own)."""
    return entity_name(as_of) or ENTITY_NOT_ON_RECORD


def _snapshot(row):
    """The audited shape of one DocumentConfig row."""
    return {
        'key': row.key,
        'value': row.value,
        'effective_month': str(row.effective_month),
        'is_archived': row.is_archived,
        'note': row.note,
    }


# Entry validation (refuter s107 follow-on 20). These strings reach
# partner-facing documents and a spreadsheet export, so: text only (a JSON
# number is accepted and stringified - '9983' typed as 9983 is a natural
# client slip; bool/list/dict are refused), the column's own length, no
# control characters, and never a leading formula character.
VALUE_MAX = 200
NOTE_MAX = 500
FORMULA_LEADERS = ('=', '+', '-', '@')


def _clean_text(value, what, max_len):
    if value is None:
        return ''
    if isinstance(value, bool) or isinstance(value, (list, dict, tuple)):
        raise ValueError('%s must be text (got %s).' % (what, type(value).__name__))
    text = str(value).strip()
    if any(ord(ch) < 32 for ch in text):
        raise ValueError('%s must not contain control characters.' % what)
    if len(text) > max_len:
        raise ValueError('%s must be at most %d characters (got %d).'
                         % (what, max_len, len(text)))
    return text


def append_config(key, value, effective_month, actor=None, note=''):
    """Append a new versioned document-config value and audit it (append-only,
    like CalcConfig/ReconConfig: a later effective_month supersedes at resolve
    time; no row is mutated). Validates the key against the single-source
    DocumentConfigKey vocabulary, refuses an empty value, and validates a
    HOME_STATE_CODE against the statutory IndianState list - all LOUDLY at
    entry, so a typo'd state can never reach a partner-facing document.
    Returns the created row."""
    if key not in models.DocumentConfigKey.values:
        raise ValueError(
            'Unknown document config key %r - the keys are: %s.'
            % (key, ', '.join(models.DocumentConfigKey.values)))
    value = _clean_text(value, 'A document config value', VALUE_MAX)
    note = _clean_text(note, 'The note', NOTE_MAX)
    if not value:
        raise ValueError(
            'A document config value must be non-empty (key %r). Leave the key '
            'UNSET to render "not on record"; never store a blank.' % key)
    if value[0] in FORMULA_LEADERS:
        raise ValueError(
            'A document config value must not start with %s - a spreadsheet '
            'would read it as a formula, and this text reaches partner-facing '
            'documents.' % ' '.join(FORMULA_LEADERS))
    if key == models.DocumentConfigKey.HOME_STATE_CODE:
        if value not in models.IndianState.values:
            raise ValueError(
                'Unknown GST state code %r - it must be one of the statutory '
                'IndianState codes (e.g. 27 = Maharashtra).' % value)
    # ONE transaction (refuter s107 follow-on 20): the audit row IS the
    # value's provenance; a crash between the two creates must not leave an
    # effective, unaudited value printing on partner documents.
    with transaction.atomic():
        row = models.DocumentConfig.objects.create(
            key=key, value=value, effective_month=effective_month, note=note)
        models.AuditLog.objects.create(
            actor=actor if getattr(actor, 'pk', None) else None,
            action=AUDIT_ACTION,
            entity_type='DocumentConfig', entity_id=str(row.pk),
            before_values=None, after_values=_snapshot(row))
    return row


# --- OPERABILITY-1 (s107 follow-on 20): the write surface's gate + the
# --- versioned read the screen renders. Before this the only writer was the
# --- set_document_config management command - a developer act on hosted.

# WHO may set what a partner-facing document PRINTS: the legal entity, its
# GST state, the SAC, the payment terms - finance facts, so the finance gate
# (mirrors config_service.CONFIG_EDIT_ROLES). Single source: the view imports
# this; the permission matrix derives from it.
DOCUMENT_CONFIG_EDIT_ROLES = (models.Role.FINANCE, models.Role.ADMIN)


def can_edit_document_config(user):
    """True if `user` may append a document-config value (Finance / Admin)."""
    return bool(getattr(user, 'is_authenticated', False)
                and getattr(user, 'role', None) in DOCUMENT_CONFIG_EDIT_ROLES)


def _row_dict(row, is_current):
    return {
        'id': row.pk,
        'value': row.value,
        'effective_month': str(row.effective_month),
        'is_archived': row.is_archived,
        'is_current': is_current,
        'note': row.note,
        'created_at': row.created_at.isoformat() if row.created_at else None,
    }


def history(as_of):
    """Every DocumentConfigKey as a versioned timeline (newest first), exactly
    ONE row flagged is_current - the one `_resolve` picks at `as_of`. A key
    with nothing in force says so (on_record False) - the document prints its
    LOUD marker for exactly that state, and the screen must show the same
    truth rather than a blank that reads as fine."""
    rows = list(models.DocumentConfig.objects.order_by(
        'key', '-effective_month', '-id'))
    buckets = {}
    for r in rows:
        buckets.setdefault(r.key, []).append(r)
    groups = []
    for key in models.DocumentConfigKey.values:
        group_rows = buckets.get(key, [])
        current_id = next((r.pk for r in group_rows
                           if not r.is_archived and r.effective_month <= as_of),
                          None)
        groups.append({
            'key': key,
            'key_label': models.DocumentConfigKey(key).label,
            'on_record': current_id is not None,
            'versions': [_row_dict(r, r.pk == current_id) for r in group_rows],
        })
    return groups


def resolved(as_of):
    """What the documents PRINT at `as_of`, per key, with on_record flags -
    the entity name shown with its marker substituted, the way every document
    renders it."""
    return {
        'entity_name': {'value': entity_name_or_marker(as_of),
                        'on_record': entity_name(as_of) is not None},
        'home_state_code': {'value': home_state_code(as_of),
                            'on_record': home_state_code(as_of) is not None},
        'hsn_sac_code': {'value': hsn_sac_code(as_of),
                         'on_record': hsn_sac_code(as_of) is not None},
        'payment_terms': {'value': payment_terms(as_of),
                          'on_record': payment_terms(as_of) is not None},
        'entity_address': {'value': entity_address(as_of),
                           'on_record': entity_address(as_of) is not None},
        'entity_gstin': {'value': entity_gstin(as_of),
                         'on_record': entity_gstin(as_of) is not None},
        'entity_pan': {'value': entity_pan(as_of),
                       'on_record': entity_pan(as_of) is not None},
        'state_codes': [{'value': v, 'label': l}
                        for v, l in models.IndianState.choices],
    }
