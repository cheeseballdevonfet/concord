"""Deterministic name / policy-number normalisation (Sprint 2, M1+M2).

Pure functions, ZERO Django imports, so both models.py and the ingestion /
grid services import them with no cycle. These handle only TRIVIAL noise
(case, surrounding + internal whitespace) - the SAFE, mechanical part of
normalisation. SEMANTIC variants ("MMPL - Naman Pansari" -> "MMPL",
"ICICI (Kolkata)" -> the Lombard master) are NOT guessed here: they are
mapped by explicit alias rows (InsurerAlias / PartnerAlias), so a wrong
merge is a data decision a human made, never a silent transform.

WHY conservative: aggressively stripping suffixes ("Ltd", "Company") or
punctuation risks merging two DISTINCT entities into one payout bucket -
exactly the NO SILENT WRONG PAYOUT failure. Unmatched names route to HELD
(surfaced), never to a guessed partner/insurer.
"""
import re

_WS = re.compile(r'\s+')


def normalize_name(value):
    """Casefold + collapse whitespace. The matching key for partner/insurer
    aliases: 'CENTRUM ' and 'Centrum' collapse to the same key; 'MMPL' and
    'MMPL - Naman Pansari' do NOT (that needs an explicit alias)."""
    if value is None:
        return ''
    return _WS.sub(' ', str(value).strip().lower())


def normalize_policy_no(value):
    """Upper-case + collapse whitespace. Policy numbers are compared as
    identifiers: '620 6247263' and '620  6247263' collapse; case is folded
    to upper. Internal single spaces are PRESERVED (removing them could
    collide two genuinely different numbers)."""
    if value is None:
        return ''
    return _WS.sub(' ', str(value).strip().upper())


def policy_dedup_key(insurer, policy_no, issue_date):
    """Business-identity key for de-duplication (GAP-S2a).

    Identity = (canonical insurer, normalised policy number, issue date).
    A RENEWAL is the same policy number in a new period -> a DIFFERENT
    issue_date -> a DIFFERENT key -> legitimately a distinct Policy. An exact
    re-upload collapses to the same key -> caught as a DUPLICATE. issue_date
    may be None (undated source row); the key still forms, and two undated
    same-number same-insurer rows are treated as one identity (documented
    limit - such rows also route to HOLD at calc for having no cycle date)."""
    ins = normalize_name(insurer)
    pol = normalize_policy_no(policy_no)
    day = issue_date.isoformat() if issue_date else ''
    return '%s|%s|%s' % (ins, pol, day)
