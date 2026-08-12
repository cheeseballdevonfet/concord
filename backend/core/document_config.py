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
    value = (value or '').strip()
    if not value:
        raise ValueError(
            'A document config value must be non-empty (key %r). Leave the key '
            'UNSET to render "not on record"; never store a blank.' % key)
    if key == models.DocumentConfigKey.HOME_STATE_CODE:
        if value not in models.IndianState.values:
            raise ValueError(
                'Unknown GST state code %r - it must be one of the statutory '
                'IndianState codes (e.g. 27 = Maharashtra).' % value)
    row = models.DocumentConfig.objects.create(
        key=key, value=value, effective_month=effective_month, note=note or '')
    models.AuditLog.objects.create(
        actor=actor if getattr(actor, 'pk', None) else None,
        action=AUDIT_ACTION,
        entity_type='DocumentConfig', entity_id=str(row.pk),
        before_values=None, after_values=_snapshot(row))
    return row
