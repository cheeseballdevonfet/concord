"""GATE 1 PROBE - AUD-B7-002, tested by EXECUTING the production document.

THE CLAIM UNDER TEST (docs/SPRINT_TRUST_AND_FIX_PLAN.md 3d):
    "Nothing compares a stored record.tds_pct against the partner's live
    basis; invoices._tds_rate reads the snapshot only. A Partner.tds_basis
    edit after calculation leaves the batch paying the OLD rate while the
    advice prints the NEW basis label."

    That is a claim about a DOCUMENT a partner receives, so reading the
    source is not allowed to settle it. This probe builds the real payout
    advice through `invoices.partner_payout_advice`, flips one partner's
    basis the only way a human can (the bare Django admin - AUD-B7-001),
    rebuilds the SAME document, and compares the two payloads field by
    field.

WHY IT IS A MONEY DEFECT AND NOT A COSMETIC ONE
    The two TDS rates configured on this database differ by a full
    percentage point (ORGANISATION 2%, INDIVIDUAL 1%). After a flip the
    advice states one basis and deducts at the other's rate. The partner
    cannot reconcile it, and neither can we: nothing on the document
    records which basis the money was actually computed under. It is
    exactly the "plausible number" the working rules refuse - it does not
    HOLD, it PAYS, and it pays an amount that looks perfectly ordinary.

THE CONTROL - what makes this a finding rather than an artefact
    A SECOND partner is carried through the identical rebuild and is NOT
    flipped. Its basis label, rate and amount must all be byte-identical
    across the two rebuilds. If the control moves, the difference is not
    caused by the flip - the document is simply unstable between calls -
    and this probe is measuring nothing. It then prints *** PROBE BROKEN ***
    and exits 2 rather than reporting a defect.

SAFETY
    This probe WRITES (it must - the defect only appears after an edit), so
    it refuses to run against backend/db.sqlite3 and re-asserts the live
    connection's own path after django.setup(). See sandbox_settings.py for
    why the settings module is used instead of mutating settings.DATABASES.

EXIT CODES
    2 = PROBE BROKEN (no usable partner, or the control moved).
    1 = RED. The advice's basis label and its money disagree after a flip.
    0 = GREEN. The document refuses, or states the basis its money used.

RUN IT (from the repo root):
    python docs/probes/s106/tds_basis_drift_probe.py
"""
import datetime as dt
import os
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__)))))
REAL_DB = os.path.join(ROOT, 'backend', 'db.sqlite3')
CYCLE = dt.date(2026, 7, 1)


def _fail(msg):
    print('*** PROBE BROKEN *** %s' % msg)
    sys.exit(2)


def main():
    if not os.path.isfile(REAL_DB):
        _fail('no local database at %s - nothing to copy from.' % REAL_DB)

    sandbox_dir = tempfile.mkdtemp(prefix='concord-tds-probe-')
    sandbox = os.path.join(sandbox_dir, 'sandbox.sqlite3')
    shutil.copyfile(REAL_DB, sandbox)
    print('sandbox copy: %s' % sandbox)

    sys.path.insert(0, os.path.join(ROOT, 'backend'))
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    os.environ['CONCORD_SANDBOX_DB'] = sandbox
    os.environ['DJANGO_SETTINGS_MODULE'] = 'sandbox_settings'

    import django
    django.setup()

    from django.db import connection
    live = os.path.abspath(connection.settings_dict['NAME'])
    if live != os.path.abspath(sandbox):
        _fail('Django is NOT on the sandbox. It is on %s.' % live)
    if live == os.path.abspath(REAL_DB):
        _fail('Django is on the REAL database. Refusing to continue.')
    print('connection verified on the sandbox, not %s' % REAL_DB)

    from core import invoices, models

    # --- pick a target and a control, both with payable rows -----------
    usable = []
    for partner in models.Partner.objects.all().order_by('pk'):
        try:
            advice = invoices.partner_payout_advice(CYCLE, partner.pk)
        except Exception:
            continue
        if advice['tds']['pct'] is None or not advice['policies']:
            continue
        usable.append((partner, advice))
    if len(usable) < 2:
        _fail('need 2 partners with a payable TDS rate in %s; found %d.'
              % (CYCLE, len(usable)))

    (target, before), (control, ctl_before) = usable[0], usable[1]
    other = ('INDIVIDUAL' if target.tds_basis == 'ORGANISATION'
             else 'ORGANISATION')

    print()
    print('TARGET : %s (basis %s -> will flip to %s)'
          % (target.name, target.tds_basis, other))
    print('CONTROL: %s (basis %s - NOT touched)'
          % (control.name, control.tds_basis))
    print()
    print('BEFORE the flip, straight off partner_payout_advice:')
    _show(before)

    # --- the edit a human can actually make (the bare admin) -----------
    models.Partner.objects.filter(pk=target.pk).update(tds_basis=other)
    target.refresh_from_db()
    print()
    print('flipped %s -> tds_basis=%s (no recalculation, exactly as an '
          'admin edit leaves it)' % (target.name, target.tds_basis))

    after = invoices.partner_payout_advice(CYCLE, target.pk)
    ctl_after = invoices.partner_payout_advice(CYCLE, control.pk)

    print()
    print('AFTER the flip, the SAME document rebuilt:')
    _show(after)

    # --- the control must not have moved -------------------------------
    if (ctl_after['tds'] != ctl_before['tds']
            or ctl_after['net_payable'] != ctl_before['net_payable']):
        print()
        print('CONTROL MOVED - %s changed without being edited:' % control.name)
        _show(ctl_before)
        _show(ctl_after)
        _fail('the document is not stable between calls, so nothing here is '
              'attributable to the flip.')
    print()
    print('CONTROL HELD: %s is byte-identical across both rebuilds '
          '(basis %s, pct %s, amount %s).'
          % (control.name, ctl_after['tds']['basis_label'],
             ctl_after['tds']['pct'], ctl_after['tds']['amount']))

    # --- the verdict ---------------------------------------------------
    label_moved = before['tds']['basis_label'] != after['tds']['basis_label']
    money_moved = (before['tds']['pct'] != after['tds']['pct']
                   or before['tds']['amount'] != after['tds']['amount'])

    # --- and what does the PAY POINT do? -------------------------------
    # The label test alone would pass a build that prints an honest label
    # and then quietly mints a batch at the stale rate. The plan's gate is
    # "refuses LOUD at generate", so ASK GENERATE, on the real function.
    print()
    try:
        invoices.generate_batch(CYCLE, target.pk)
        generate_refused = None
        print('generate_batch RAN and produced a batch.')
    except Exception as exc:
        generate_refused = str(exc)
        print('generate_batch REFUSED:')
        for line in generate_refused.splitlines():
            print('    %s' % line)

    print()
    if generate_refused is None:
        print('*** RED - the pay point did not refuse ***')
        print('  The basis was edited after calculation and generate_batch')
        print('  still minted a batch at the stale rate. Whatever the')
        print('  document prints, the money left at a rate nobody re-derived.')
        return 1

    print()
    if label_moved and not money_moved:
        print('*** RED - AUD-B7-002 REPRODUCED ***')
        print('  The advice now says the TDS basis is %r,'
              % after['tds']['basis_label'])
        print('  while the rate it deducted at is still %s%% and the amount'
              % after['tds']['pct'])
        print('  is still %s - both computed under the OLD basis %r.'
              % (after['tds']['amount'], before['tds']['basis_label']))
        print('  Nothing on the document records which basis the money used,')
        print('  and nothing refused. The partner is handed a paper that')
        print('  states one basis and pays at another.')
        return 1
    if label_moved and money_moved:
        print('GREEN - the money followed the basis; label and rate agree.')
        return 0
    print('GREEN on both halves:')
    print('  - the document states %r, the basis its money was actually'
          % after['tds']['basis_label'])
    print('    computed under, instead of the edited master value %r;'
          % models.TdsBasis(target.tds_basis).label)
    print('  - and generate_batch REFUSED to mint a batch at the stale rate.')
    return 0


def _show(advice):
    t = advice['tds']
    print('  basis_label = %-14r pct = %-8s amount = %-12s net = %s'
          % (t['basis_label'], t['pct'], t['amount'],
             advice['net_payable']))


if __name__ == '__main__':
    sys.exit(main())
