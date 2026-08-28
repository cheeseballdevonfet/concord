"""GATE 1/3 PROBE - AUD-B7-004, the GST arm of AUD-B7-002.

THE CLAIM UNDER TEST: "a gst_registered flip desyncs the advice GST note
from the money with no refusal outside the 50/50 belt" (AUD-B7-002,
2026-08-10). The TDS half of that finding was fixed on 2026-08-29; this
half was recorded PARTIAL rather than FIXED precisely because it had not
been.

WHY IT NEEDED ITS OWN PROBE, AND WHY THE FIRST ATTEMPT WAS NOT ENOUGH.
    A single-partner check answered the question WRONGLY. The first
    partner tried happened to sit on the renewal-hold path, where
    payout_holds._belt already re-derives the chain - it refused, and
    "the system is guarded" looked true from that one sample. It is not:
    the belt is reachable only via derive_holds -> _split_record, so
    whether a partner is protected depends on whether they happen to have
    renewal holds. A guard that covers a subset selected by an unrelated
    property is a coincidence, not a guard. So this probe sweeps EVERY
    GST-registered partner with payable rows and reports the split.

METHOD
    For each such partner, inside a transaction that is ALWAYS rolled
    back: build the real advice, flip `gst_registered` the only way a
    human can (the bare Django admin - AUD-B7-001), rebuild the SAME
    document, and record whether it refused or published. Then ask the pay
    point itself, because a truthful document that still mints a batch at
    the stale figures is not a fix.

SAFETY
    Writes go to a throwaway copy AND are rolled back; the probe refuses
    to run against backend/db.sqlite3 and re-asserts the live connection's
    own path after django.setup(). See sandbox_settings.py.

EXIT CODES
    2 = PROBE BROKEN (no usable partner).
    1 = RED. At least one partner publishes an advice whose GST note
        contradicts its own money, or mints a batch after the flip.
    0 = GREEN. Every partner either refuses or stays coherent.

RUN IT (from the repo root):
    .venv\\Scripts\\python docs\\probes\\s106\\gst_registration_drift_probe.py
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
        _fail('no local database at %s.' % REAL_DB)
    sandbox = os.path.join(tempfile.mkdtemp(prefix='concord-gstdrift-'),
                           'sandbox.sqlite3')
    shutil.copyfile(REAL_DB, sandbox)
    print('sandbox copy: %s' % sandbox)

    sys.path.insert(0, os.path.join(ROOT, 'backend'))
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    os.environ['CONCORD_SANDBOX_DB'] = sandbox
    os.environ['DJANGO_SETTINGS_MODULE'] = 'sandbox_settings'

    import django
    django.setup()
    from django.db import connection, transaction
    live = os.path.abspath(connection.settings_dict['NAME'])
    if live != os.path.abspath(sandbox):
        _fail('Django is NOT on the sandbox. It is on %s.' % live)
    print('connection verified on the sandbox, not %s' % REAL_DB)

    from core import invoices, models, payouts

    targets = []
    for p in models.Partner.objects.all().order_by('pk'):
        recs = [r for r in payouts.scope_for_cycle(CYCLE)
                if r.policy.partner_id == p.pk]
        payable, _held = invoices._split(recs)
        if payable and p.gst_registered:
            targets.append(p.pk)
    if not targets:
        _fail('no GST-registered partner has payable rows in %s.' % CYCLE)

    doc_refused = doc_published = incoherent = 0
    gen_refused = gen_ran = 0
    examples = []
    for pk in targets:
        with transaction.atomic():
            partner = models.Partner.objects.get(pk=pk)
            models.Partner.objects.filter(pk=pk).update(gst_registered=False)
            try:
                after = invoices.partner_payout_advice(CYCLE, pk)
                doc_published += 1
                note = after.get('gst_not_applicable_note')
                total = after['gst']['total']
                bad = bool(note) and total not in (None, '0.00')
                if bad:
                    incoherent += 1
                    if len(examples) < 3:
                        examples.append((partner.name, note[:60], total,
                                         after['net_payable']))
            except ValueError:
                doc_refused += 1
            try:
                invoices.generate_batch(CYCLE, pk)
                gen_ran += 1
            except Exception:
                gen_refused += 1
            transaction.set_rollback(True)

    print()
    print('GST-registered partners with payable rows: %d' % len(targets))
    print('  ADVICE  refused: %-3d published: %d'
          % (doc_refused, doc_published))
    print('  GENERATE refused: %-3d ran: %d' % (gen_refused, gen_ran))
    print('  advices whose "no GST is charged" note sits beside GST in the '
          'money: %d' % incoherent)
    for name, note, total, net in examples:
        print('    %s: note=%r gst_total=%s net=%s'
              % (name, note, total, net))

    print()
    if incoherent:
        print('*** RED - the advice contradicts its own money on %d '
              'partner(s) ***' % incoherent)
        return 1
    if gen_ran:
        print('*** RED - generate minted a batch for %d partner(s) after the '
              'flag moved under the money ***' % gen_ran)
        return 1
    print('GREEN - every partner refused at the pay point, and no advice')
    print('        printed a GST note beside GST it was still paying.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
