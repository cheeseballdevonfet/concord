"""U-1(iv): global top-bar search (UI_STRUCTURE global shell).

READ-ONLY lookup over the three identity domains the top bar promises:
policy number, partner, insurer. It computes NO money, writes NOTHING and
does not import engine.py (seam (a) untouched). Results are typed refs the
UI routes on:
  - a policy hit carries its CommissionRecord id (record_id) when one
    exists, so the UI can open the shared payout drawer directly; a
    policy with no record yet says so honestly (record_id null);
  - a partner hit routes to the Partners screen;
  - an insurer hit routes to the Rate Grids screen (the insurer-centric
    surface).
Matching is case-insensitive CONTAINS on the canonical strings plus the
alias tables (a search for a known raw variant must find its canonical
owner - the same resolution promise M1 makes). Result sets are capped per
type; `truncated` says so LOUDLY rather than pretending the list is
complete.
"""
from core import models

MAX_PER_TYPE = 8
MIN_QUERY_LEN = 2


def _policy_results(q):
    rows = list(
        models.Policy.objects.filter(policy_no__icontains=q)
        .select_related('partner', 'commission_record')
        .order_by('-issue_date', '-id')[:MAX_PER_TYPE + 1])
    truncated = len(rows) > MAX_PER_TYPE
    out = []
    for p in rows[:MAX_PER_TYPE]:
        try:
            record_id = p.commission_record.id
        except models.CommissionRecord.DoesNotExist:
            record_id = None
        out.append({
            'type': 'policy',
            'id': p.id,
            'record_id': record_id,
            'label': p.policy_no,
            'sub': '%s - %s - %s' % (
                models.ProductLine(p.product).label, p.partner.name,
                p.insurer),
            'cycle': (p.issue_date.strftime('%Y-%m')
                      if p.issue_date else None),
        })
    return out, truncated


def _partner_results(q):
    ids = set(
        models.Partner.objects.filter(name__icontains=q)
        .values_list('id', flat=True)[:MAX_PER_TYPE + 1])
    # A raw alias ('MMPL - Naman Pansari') must find its canonical owner.
    ids |= set(
        models.PartnerAlias.objects.filter(raw_name__icontains=q)
        .values_list('partner_id', flat=True)[:MAX_PER_TYPE + 1])
    rows = list(
        models.Partner.objects.filter(id__in=ids)
        .order_by('name')[:MAX_PER_TYPE + 1])
    truncated = len(rows) > MAX_PER_TYPE
    out = [{
        'type': 'partner',
        'id': p.id,
        'label': p.name,
        'sub': models.PartnerType(p.partner_type).label,
    } for p in rows[:MAX_PER_TYPE]]
    return out, truncated


def _insurer_results(q):
    ids = set(
        models.Insurer.objects.filter(
            canonical_name__icontains=q, is_active=True)
        .values_list('id', flat=True)[:MAX_PER_TYPE + 1])
    ids |= set(
        models.InsurerAlias.objects.filter(
            raw_name__icontains=q, insurer__is_active=True)
        .values_list('insurer_id', flat=True)[:MAX_PER_TYPE + 1])
    rows = list(
        models.Insurer.objects.filter(id__in=ids)
        .order_by('canonical_name')[:MAX_PER_TYPE + 1])
    truncated = len(rows) > MAX_PER_TYPE
    out = [{
        'type': 'insurer',
        'id': i.id,
        'label': i.canonical_name,
        'sub': 'Insurer',
    } for i in rows[:MAX_PER_TYPE]]
    return out, truncated


def search(query):
    """The top-bar lookup: {query, results, truncated}. A too-short query
    returns an empty result set (the UI explains the minimum), never a
    full-table dump."""
    q = (query or '').strip()
    if len(q) < MIN_QUERY_LEN:
        return {'query': q, 'results': [], 'truncated': False}
    policies, t1 = _policy_results(q)
    partners, t2 = _partner_results(q)
    insurers, t3 = _insurer_results(q)
    return {
        'query': q,
        'results': policies + partners + insurers,
        'truncated': t1 or t2 or t3,
    }
