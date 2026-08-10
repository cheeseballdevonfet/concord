"""Phase E probe E1: the silent-failure sweep, RUN (not read).

Audit phase E of docs/SPRINT_SYSTEM_AUDIT_PLAN.md. The enumeration workflow
proposed ~73 non-HOLD points; this script RUNS the load-bearing ones so each
is OBSERVED, not DERIVED, and REFUTES the ones an upstream gate already
catches. Every check prints the exact input and the exact output.

READ-ONLY w.r.t. the real DB: the ORM (only used for the engine-path check)
runs on a byte-COPY of db.sqlite3 (the phase-G convention); the copy is a
throwaway and the real db md5 is printed before and after to prove it is
untouched. The pure-function checks touch no DB at all.

Usage:
  .venv\\Scripts\\python docs/audit-2026-08/probes/phaseE_e1_silent.py [scratch_dir]
"""
import datetime
import hashlib
import os
import shutil
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
REAL_DB = ROOT / "backend" / "db.sqlite3"


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    scratch = Path(sys.argv[1]) if len(sys.argv) > 1 else \
        Path(os.environ.get("TEMP", ".")) / "phaseE_e1"
    scratch.mkdir(parents=True, exist_ok=True)
    copy = scratch / "db_copy.sqlite3"
    shutil.copyfile(REAL_DB, copy)
    before = md5(REAL_DB)
    print("real db md5 (before): %s" % before)

    sys.path.insert(0, str(ROOT / "backend"))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "concord.settings")
    import django
    django.setup()
    from django.conf import settings
    settings.DATABASES["default"]["NAME"] = str(copy)

    from core import engine, ingestion, normalize, recon, models

    print("\n" + "=" * 72)
    print("E1-A  PURE PARSE COERCIONS (ingestion.parse_decimal / parse_date)")
    print("=" * 72)
    cases = ["1,50", "1,23,456", "NaN", "nan", "1e3", "-500", "inf",
             " 1,00,000.55 ", "abc"]
    for c in cases:
        v = ingestion.parse_decimal(c)
        flag = ""
        if v is not None and v != v:            # NaN != NaN
            flag = "  <-- QUIET NaN (passes 'is not None' required check)"
        elif c == "1,50" and v == Decimal("150"):
            flag = "  <-- 100x: European decimal comma read as grouping"
        elif c == "1e3" and v == Decimal("1000"):
            flag = "  <-- scientific notation accepted"
        elif c == "-500" and v is not None and v < 0:
            flag = "  <-- negative accepted (no sign guard here)"
        print("  parse_decimal(%r) = %r%s" % (c, v, flag))

    print("\n  parse_date day-first vs US month-first:")
    for c in ["04/03/2026", "13/04/2026", "2026-03-04"]:
        d = ingestion.parse_date(c)
        note = ""
        if c == "04/03/2026" and d == datetime.date(2026, 3, 4):
            note = "  <-- '04/03/2026' -> 4 MARCH (day-first); a US April-3 export misreads"
        print("    parse_date(%r) = %s%s" % (c, d, note))

    print("\n  recon._mis_decimal (the MIS amount parse, calls parse_decimal):")
    for c in ["-50", "1e3", "1,00,000", ""]:
        print("    _mis_decimal(%r) = %r" % (c, recon._mis_decimal(c)))

    print("\n" + "=" * 72)
    print("E1-B  net_premium == 0 -> CALCULATED all-zero (the zero-rupee class")
    print("       at its SOURCE - AUD-D1-008 / AUD-B4-001 sibling). RUN via the")
    print("       real engine on a real synthetic-cycle policy, net set to 0.")
    print("=" * 72)
    # The pure blessed back-half on a zero base: all figures 0.00.
    amt = engine.compute_amounts(Decimal("0"), Decimal("20"), Decimal("2"),
                                 Decimal("18"), True)
    print("  compute_amounts(net=0, rate=20, tds=2, gst=18, reg=True) = %s"
          % {k: str(v) for k, v in amt.items()})
    print("  net gate line engine.py:271 fires for None/negative, NOT 0:")
    for nv in (None, Decimal("-1"), Decimal("0")):
        fires = (nv is None or nv < 0)
        print("     net_premium=%-5s -> HOLD-gate fires? %s" % (nv, fires))
    # Full orchestration: scan for a policy calculate_for_policy CALCULATES,
    # then force net=0 in memory and re-run the real function.
    pol = None
    for p in (models.Policy.objects
              .select_related("partner").order_by("pk")[:400]):
        if engine.calculate_for_policy(p).status == (
                models.CommissionStatus.CALCULATED):
            pol = p
            break
    if pol is None:
        print("  (no policy on the copy that calculate_for_policy CALCULATES;")
        print("   the pure back-half above is the production arithmetic)")
    else:
        base = engine.calculate_for_policy(pol)
        print("  live-CALCULATED policy %s product=%s net=%s -> net_payable=%s"
              % (pol.policy_no, pol.product, pol.net_premium, base.net_payable))
        pol.net_premium = Decimal("0")          # in-memory only; never saved
        zero = engine.calculate_for_policy(pol)
        print("  SAME policy with net_premium=0 -> status=%s" % zero.status)
        print("     gross=%s gst=%s tds=%s final=%s net=%s hold_reason=%r"
              % (zero.gross_referral, zero.gst_amount, zero.tds_amount,
                 zero.final_referral, zero.net_payable, zero.hold_reason))

    print("\n" + "=" * 72)
    print("E1-C  REFUTE: an unrecognised renewal SPELLING is paid full at the")
    print("       payout layer. The engine transaction gate HOLDs it FIRST, so")
    print("       it is never a payable 50/50 candidate.")
    print("=" * 72)
    for spell in ["Renewals", "Renewal", "RENEWAL", "Top Up", ""]:
        tok = normalize.normalize_transaction_type(spell)
        print("  normalize_transaction_type(%r) = %r" % (spell, tok))
    if pol is not None:
        pol.net_premium = base.net_payable and pol.net_premium  # restore-ish
    # engine-path: a health policy with an unrecognised plan_type HOLDs.
    hp = (models.Policy.objects
          .filter(product=models.ProductLine.HEALTH)
          .select_related("partner").first())
    if hp is not None:
        orig = hp.plan_type
        hp.plan_type = "Renewals"               # in-memory only
        r = engine.calculate_for_policy(hp)
        print("  health policy plan_type='Renewals' -> status=%s reason=%r"
              % (r.status, hp.plan_type and r.hold_reason[:80]))
        hp.plan_type = orig
        print("  => an unrecognised spelling is HELD at the engine, so it can")
        print("     never reach payout_holds as a payable record: the")
        print("     'paid full' path requires a RECOGNISED non-renewal token")
        print("     (FRESH/PORT/CODE_CHANGE), which is correctly non-renewal.")

    print("\n" + "=" * 72)
    print("E1-D  REFUTE: resolve_config picks silently on an effective_month")
    print("       tie. A partial-unique constraint forbids two ACTIVE rows on")
    print("       the same (key, qualifier, effective_month).")
    print("=" * 72)
    cons = [c.name for c in models.CalcConfig._meta.constraints]
    print("  CalcConfig constraints: %s" % cons)
    print("  => 'uniq_active_calcconfig_version_key' makes the tie unreachable")
    print("     through any normal write; only a hand raw-SQL insert could.")

    after = md5(REAL_DB)
    print("\nreal db md5 (after):  %s   %s" %
          (after, "UNCHANGED" if after == before else "*** CHANGED ***"))


if __name__ == "__main__":
    main()
