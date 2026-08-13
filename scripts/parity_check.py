"""ARE LOCAL AND HOSTED THE SAME SYSTEM? (Phase 1 of docs/SPRINT_E2E_PLAN.md)

WHY THIS EXISTS. The end-to-end sprint runs the real pipeline on the HOSTED
instance and compares what it produces against what we expect. That comparison
is worthless unless the two instances START from the same data - otherwise a
difference in the output could be a bug, or could just be the two databases
holding different books, and nobody can tell which. This makes that question
answerable ONCE, up front, instead of arguing about it afterwards.

WHAT IT COMPARES: DATA, not code. Both fingerprints are produced by THIS
checkout's models, so a code difference between the instances cannot show up
here - that is what the deployed commit hash is for. What it does compare is
every row count, every money total, every config value, every partner's
commercial fields, every policy and its computed record, the grid cells, and
the membership/scope tables.

HOW IT KEYS POLICIES, and why that matters. Policies are keyed on the
NORMALISED policy number alone - deliberately NOT on (policy_no, insurer).
The two instances are known to spell the same insurer differently on the same
policy ("ROYAL SUNDARAM" vs "ROYAL SUNDARAM GENERAL INSURANCE COMPANY
LIMITED"). Keying on both would report those as four rows missing from each
side, which reads as missing DATA and hides the real defect. Keying on the
policy number alone reports them as what they are: one row, present on both,
disagreeing on a field. That is the same class of defect as the backtick -
a record that matches itself under one spelling and not the other - and it is
exactly what makes a reconciliation miss.

READ-ONLY. It opens a connection, reads, and writes nothing but its own
output file.

USAGE (from the repo root):

    .venv\\Scripts\\python scripts\\parity_check.py --out fp-local.json
    $env:DATABASE_URL = Read-Host "Paste the External Database URL"
    .venv\\Scripts\\python scripts\\parity_check.py --out fp-hosted.json
    Remove-Item Env:DATABASE_URL
    .venv\\Scripts\\python scripts\\parity_check.py --compare fp-local.json fp-hosted.json

Exit codes on --compare: 0 = no UNEXPLAINED difference; 1 = at least one.
An EXPLAINED difference is one declared in KNOWN_DIFFERENCES below, WITH a
reason - never a difference waved away at report time.
"""
import argparse
import hashlib
import json
import os
import sys
from collections import Counter
from decimal import Decimal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')

# A local command against a remote database signs nothing - same pattern as
# db_backup.py (s71) and s97_apply.py.
if os.environ.get('DATABASE_URL') and not os.environ.get(
        'CONCORD_SECRET_KEY'):
    os.environ['CONCORD_SECRET_KEY'] = 'parity-check-local-act-throwaway'
    print('Note: supplied a throwaway CONCORD_SECRET_KEY for this local '
          'read (it signs nothing here).', flush=True)

import django                                              # noqa: E402
django.setup()

from django.apps import apps                               # noqa: E402
from django.db import connection                           # noqa: E402
from core import db_target, models, normalize              # noqa: E402


# ---------------------------------------------------------------------------
# Differences we have DECIDED are deliberate. Each needs a reason; anything
# not listed here is reported as UNEXPLAINED and fails the check.
# ---------------------------------------------------------------------------
KNOWN_DIFFERENCES = [
    {
        'id': 'G-4',
        'scope': 'policies',
        'rule': 'cycle_not_2026_07',
        'reason': 'Hosted was deliberately loaded JULY-ONLY (s95 act 6). '
                  'June policies exist only on the build box. Any policy '
                  'whose ingestion batch is not the 2026-07 cycle is '
                  'expected to be local-only.',
    },
]


def _say(msg):
    print(msg, flush=True)


def _dec(value):
    """Decimals are not JSON-serialisable and float() would silently lose
    paise on a money column. Strings compare exactly."""
    return None if value is None else str(value)


def _norm_name(value):
    return ' '.join((value or '').strip().upper().split())


def _hash_rows(rows):
    """A stable digest of an iterable of tuples - so a grid with 1,400 cells
    compares in one line instead of 1,400."""
    blob = '\n'.join('|'.join('' if x is None else str(x) for x in row)
                     for row in sorted(rows))
    return hashlib.sha256(blob.encode('utf-8')).hexdigest()[:16]


def _pick(obj, *names):
    """Field names have moved before (RateGridVersion, PaymentLedgerEntry).
    Ask for what exists rather than assuming."""
    for name in names:
        if hasattr(obj, name):
            return getattr(obj, name)
    return None


# ---------------------------------------------------------------------------
# FINGERPRINT
# ---------------------------------------------------------------------------
def fingerprint():
    fp = {}

    fp['target'] = db_target.describe()

    with connection.cursor() as cur:
        cur.execute("SELECT name FROM django_migrations WHERE app='core' "
                    "ORDER BY id DESC LIMIT 5")
        fp['migrations'] = [r[0] for r in cur.fetchall()]

    # -- every model's row count -------------------------------------------
    counts = {}
    for model in apps.get_app_config('core').get_models():
        counts[model.__name__] = model.objects.count()
    fp['counts'] = counts

    # -- money, to the paise ------------------------------------------------
    money = Counter()
    for rec in models.CommissionRecord.objects.all().only(
            'gross_referral', 'gst_amount', 'tds_amount', 'net_payable'):
        for field in ('gross_referral', 'gst_amount', 'tds_amount',
                      'net_payable'):
            val = getattr(rec, field)
            if val is not None:
                money[field] += val
    fp['money'] = {k: _dec(v) for k, v in sorted(money.items())}

    # -- versioned config ---------------------------------------------------
    config = {}
    for label, model in (('document_config', models.DocumentConfig),
                         ('calc_config', models.CalcConfig),
                         ('recon_config', models.ReconConfig)):
        rows = []
        for row in model.objects.filter(is_archived=False):
            rows.append([row.key, str(row.effective_month),
                         str(row.value)[:120],
                         str(_pick(row, 'qualifier') or '')])
        # SORT THE VALUES, not the queryset. `order_by('key',
        # 'effective_month')` leaves ties in insertion order, which differs
        # between two instances that were seeded in a different order - and
        # then the diff reports a difference that is not one. (Observed on
        # the first run: the two TDS_PCT qualifier rows, identical on both
        # boxes, reported as a config mismatch purely because sqlite and
        # Postgres returned the tie in opposite orders.)
        config[label] = sorted(rows)
    fp['config'] = config

    # -- partners: the commercial fields that reach a document --------------
    partners = {}
    for p in models.Partner.objects.all():
        partners[_norm_name(p.name)] = {
            'name': p.name,
            'partner_type': p.partner_type,
            'gst_registered': bool(p.gst_registered),
            'tds_basis': p.tds_basis,
            'state_code': p.state_code or '',
            'gstin': p.gstin or '',
            'is_payable': bool(_pick(p, 'is_payable')),
            'non_payable_reason': (_pick(p, 'non_payable_reason') or ''),
            'renewal_hold_flag': bool(_pick(p, 'renewal_hold_flag')),
        }
    fp['partners'] = partners

    # aliases matter: a partner that resolves on one box and not the other
    # produces a different payout book from identical input.
    aliases = Counter()
    for a in models.PartnerAlias.objects.select_related('partner'):
        aliases[_norm_name(a.partner.name)] += 1
    fp['partner_alias_counts'] = dict(sorted(aliases.items()))

    # -- slab assignments (D-11: these are authoritative) -------------------
    slabs = {}
    for asg in models.PartnerSlabAssignment.objects.filter(
            is_archived=False).select_related('partner', 'slab'):
        slabs.setdefault(_norm_name(asg.partner.name), []).append(
            [str(asg.effective_month), asg.slab.code])
    fp['slabs'] = {k: sorted(v) for k, v in sorted(slabs.items())}

    # -- policies + their computed record, keyed on the policy NUMBER -------
    recs = {}
    for r in models.CommissionRecord.objects.all().only(
            'policy_id', 'status', 'rate_used', 'gross_referral',
            'gst_amount', 'tds_amount', 'net_payable', 'hold_reason'):
        recs[r.policy_id] = r

    policies = {}
    collisions = []
    for p in models.Policy.objects.select_related(
            'partner', 'ingestion_batch').all():
        key = normalize.normalize_policy_no(p.policy_no)
        r = recs.get(p.pk)
        entry = {
            'insurer': (p.insurer or '').strip(),
            'partner': _norm_name(p.partner.name if p.partner else ''),
            'product': p.product,
            'segment': _pick(p, 'segment') or '',
            'net_premium': _dec(p.net_premium),
            'issue_date': str(_pick(p, 'issue_date') or ''),
            'cycle': str(_pick(p.ingestion_batch, 'cycle_month')
                         if p.ingestion_batch else ''),
            'record_status': r.status if r else None,
            'rate_used': _dec(r.rate_used) if r else None,
            'gross_referral': _dec(r.gross_referral) if r else None,
            'gst_amount': _dec(r.gst_amount) if r else None,
            'tds_amount': _dec(r.tds_amount) if r else None,
            'net_payable': _dec(r.net_payable) if r else None,
            # The full sentence is prose and drifts; its first clause is the
            # classification, which is what must agree.
            'hold_head': ((r.hold_reason or '').split('.')[0][:80]
                          if r else ''),
        }
        if key in policies:
            collisions.append(key)
        policies[key] = entry
    fp['policies'] = policies
    fp['policy_key_collisions'] = sorted(set(collisions))

    # -- grids: one digest per version --------------------------------------
    # (product, slab, effective_month) is NOT unique - an ARCHIVED version and
    # its ACTIVE replacement share all three. The first cut of this keyed on
    # exactly that and silently OVERWROTE, so hosted's 8 ACTIVE grids read as
    # "ARCHIVED, 1 cell" and looked like catastrophic data loss. They were
    # never missing; the key was. Each signature now holds the LIST of its
    # versions, sorted, so a real difference cannot hide behind a collision.
    grids = {}
    for v in models.RateGridVersion.objects.select_related(
            'partner_slab').all():
        cells = models.RateGridCell.objects.filter(
            version=v, is_archived=False).values_list(
                'key_signature', 'rate', 'basis', 'specificity')
        sig = '%s|%s|%s' % (
            v.product, (v.partner_slab.code if v.partner_slab else '-'),
            v.effective_month)
        grids.setdefault(sig, []).append({
            'status': v.status,
            'cells': len(cells),
            'cells_hash': _hash_rows([(a, _dec(b), c, d)
                                      for a, b, c, d in cells]),
        })
    fp['grids'] = {k: sorted(v, key=lambda d: (d['status'], d['cells_hash']))
                   for k, v in sorted(grids.items())}

    # -- membership / scope tables (this is where the SME aliases live) -----
    membership = {}
    for t in models.MembershipTable.objects.filter(is_archived=False):
        pairs = [(e.source_key, e.member_value)
                 for e in models.MembershipEntry.objects.filter(table=t)]
        membership['%s|%s|%s' % (t.product, t.name, t.effective_month)] = {
            'count': len(pairs),
            'hash': _hash_rows(pairs),
            'pairs': sorted(pairs),
        }
    fp['membership'] = dict(sorted(membership.items()))

    # -- band schemes + motor basis (both feed the money path) --------------
    fp['motor_basis_rules'] = models.MotorBasisRule.objects.filter(
        is_archived=False).count()
    fp['band_schemes'] = sorted(
        '%s|%s|%s' % (b.product, b.dimension_name, b.effective_month)
        for b in models.BandScheme.objects.filter(is_archived=False))

    return fp


# ---------------------------------------------------------------------------
# COMPARE
# ---------------------------------------------------------------------------
class Report(object):
    def __init__(self):
        self.unexplained = []
        self.explained = []

    def add(self, section, detail, known_id=None, reason=''):
        row = {'section': section, 'detail': detail}
        if known_id:
            row['known'] = known_id
            row['reason'] = reason
            self.explained.append(row)
        else:
            self.unexplained.append(row)


def _explain_policy(entry_a, entry_b):
    """Is this policy difference one we have already decided is deliberate?"""
    for known in KNOWN_DIFFERENCES:
        if known['scope'] != 'policies':
            continue
        if known['rule'] == 'cycle_not_2026_07':
            entry = entry_a or entry_b
            if entry and entry.get('cycle') != '2026-07-01':
                return known
    return None


def compare(a, b, name_a, name_b):
    rep = Report()

    _say('')
    _say('A = %s   (%s)' % (name_a, a['target'].get('name')))
    _say('B = %s   (%s)' % (name_b, b['target'].get('name')))
    _say('A migrations: %s' % (a['migrations'][:2],))
    _say('B migrations: %s' % (b['migrations'][:2],))
    if a['migrations'][:1] != b['migrations'][:1]:
        rep.add('migrations', 'A head %s vs B head %s'
                % (a['migrations'][:1], b['migrations'][:1]))

    # -- counts -------------------------------------------------------------
    for model in sorted(set(a['counts']) | set(b['counts'])):
        na, nb = a['counts'].get(model), b['counts'].get(model)
        if na != nb:
            rep.add('counts', '%s: A=%s B=%s' % (model, na, nb))

    # -- money --------------------------------------------------------------
    for field in sorted(set(a['money']) | set(b['money'])):
        va, vb = a['money'].get(field), b['money'].get(field)
        if va != vb:
            rep.add('money', '%s: A=%s B=%s' % (field, va, vb))

    # -- simple structural sections ----------------------------------------
    for section in ('config', 'grids', 'membership', 'slabs',
                    'partner_alias_counts', 'band_schemes',
                    'motor_basis_rules'):
        va, vb = a.get(section), b.get(section)
        if va == vb:
            continue
        if isinstance(va, dict) and isinstance(vb, dict):
            for key in sorted(set(va) | set(vb)):
                if va.get(key) != vb.get(key):
                    rep.add(section, '%s: A=%r B=%r'
                            % (key, va.get(key), vb.get(key)))
        else:
            rep.add(section, 'A=%r B=%r' % (va, vb))

    # -- partners -----------------------------------------------------------
    pa, pb = a['partners'], b['partners']
    for key in sorted(set(pa) - set(pb)):
        rep.add('partners', 'ONLY IN A: %s' % pa[key]['name'])
    for key in sorted(set(pb) - set(pa)):
        rep.add('partners', 'ONLY IN B: %s' % pb[key]['name'])
    for key in sorted(set(pa) & set(pb)):
        for field in sorted(set(pa[key]) | set(pb[key])):
            if pa[key].get(field) != pb[key].get(field):
                rep.add('partners', '%s . %s: A=%r B=%r'
                        % (pa[key]['name'], field, pa[key].get(field),
                           pb[key].get(field)))

    # -- policies -----------------------------------------------------------
    qa, qb = a['policies'], b['policies']
    for key in sorted(set(qa) - set(qb)):
        known = _explain_policy(qa[key], None)
        rep.add('policies', 'ONLY IN A: %s (%s, cycle %s, %s)'
                % (key, qa[key]['insurer'][:34], qa[key]['cycle'],
                   qa[key]['record_status']),
                known and known['id'], known and known['reason'])
    for key in sorted(set(qb) - set(qa)):
        known = _explain_policy(None, qb[key])
        rep.add('policies', 'ONLY IN B: %s (%s, cycle %s, %s)'
                % (key, qb[key]['insurer'][:34], qb[key]['cycle'],
                   qb[key]['record_status']),
                known and known['id'], known and known['reason'])
    for key in sorted(set(qa) & set(qb)):
        for field in sorted(set(qa[key]) | set(qb[key])):
            va, vb = qa[key].get(field), qb[key].get(field)
            if va != vb:
                rep.add('policies', '%s . %s: A=%r B=%r'
                        % (key, field, va, vb))

    for label, fp in ((name_a, a), (name_b, b)):
        if fp.get('policy_key_collisions'):
            rep.add('policies', '%s has policy-number COLLISIONS: %s'
                    % (label, fp['policy_key_collisions'][:5]))

    return rep


def render(rep):
    _say('')
    _say('=' * 70)
    if rep.explained:
        by_id = Counter(r['known'] for r in rep.explained)
        _say('EXPLAINED differences (declared deliberate): %d'
             % len(rep.explained))
        for known_id, n in sorted(by_id.items()):
            reason = next(r['reason'] for r in rep.explained
                          if r['known'] == known_id)
            _say('   %s  x%-5d %s' % (known_id, n, reason))
    else:
        _say('EXPLAINED differences: 0')

    _say('')
    if not rep.unexplained:
        _say('UNEXPLAINED differences: 0  -- THE TWO INSTANCES ARE ALIGNED.')
        _say('=' * 70)
        return 0

    _say('UNEXPLAINED differences: %d' % len(rep.unexplained))
    _say('=' * 70)
    by_section = {}
    for row in rep.unexplained:
        by_section.setdefault(row['section'], []).append(row['detail'])
    for section in sorted(by_section):
        rows = by_section[section]
        _say('')
        _say('[%s]  %d' % (section, len(rows)))
        for detail in rows[:40]:
            _say('   %s' % detail)
        if len(rows) > 40:
            _say('   ... and %d more' % (len(rows) - 40))
    return 1


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out', help='Write a fingerprint of THIS instance.')
    ap.add_argument('--compare', nargs=2, metavar=('A', 'B'),
                    help='Diff two fingerprint files.')
    opts = ap.parse_args()

    if opts.compare:
        with open(opts.compare[0], encoding='utf-8') as fh:
            a = json.load(fh)
        with open(opts.compare[1], encoding='utf-8') as fh:
            b = json.load(fh)
        rep = compare(a, b, os.path.basename(opts.compare[0]),
                      os.path.basename(opts.compare[1]))
        return render(rep)

    if not opts.out:
        ap.error('give --out to fingerprint, or --compare A B to diff')

    db_target.print_banner(_say)
    _say('reading (nothing is written to the database)...')
    fp = fingerprint()
    with open(opts.out, 'w', encoding='utf-8') as fh:
        json.dump(fp, fh, indent=1, sort_keys=True)
    _say('wrote %s' % opts.out)
    _say('  models counted : %d' % len(fp['counts']))
    _say('  partners       : %d' % len(fp['partners']))
    _say('  policies       : %d' % len(fp['policies']))
    _say('  net_payable    : %s' % fp['money'].get('net_payable'))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
