"""Phase B probe 2: ORM + behavioral derivations for the money-path audit.

Audit phase B of docs/SPRINT_SYSTEM_AUDIT_PLAN.md. This is the SECOND
derivation route (rule 1.3); the first is phaseB_money_sql.py (raw SQL,
mode=ro). It runs against a BYTE-IDENTICAL COPY of backend/db.sqlite3
(md5 printed below) so no ORM path can write the real database. All
resolver/engine calls are pure in-memory computation; nothing is saved.

SIMULATION NOTES (rule 1.2), stated here once and printed per section:
 * [B3]/[B4-forced] use as_of=2026-07-15, a FORCED DATE. The production
   path (calc_runs -> record_commission, no as_of) uses each policy's own
   issue_date, under which ALL these policies HOLD at [VERSION] (proved
   in [B4-prod] below). The forced date reproduces what a JULY-dated book
   would do; no July closure book exists yet.
 * [B2] uses synthetic in-memory Policy SHELLS (never saved) carrying
   real-book field values, resolved against the REAL loaded grid/config
   data in the DB copy. Where a category needs data no production table
   holds (rules, OD cells, negative config), the injection is named.
 * The independent B3 math uses fractions.Fraction (exact rational
   arithmetic) + a hand-rolled HALF_UP quantizer - no engine import for
   the recomputation itself.

Usage:
  .venv\\Scripts\\python docs/audit-2026-08/probes/phaseB_money_orm.py <scratch_dir>
"""
import hashlib
import os
import shutil
import sys
from collections import Counter
from datetime import date
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
REAL_DB = ROOT / "backend" / "db.sqlite3"
JULY15 = date(2026, 7, 15)


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def frac(dec):
    """Decimal -> exact Fraction."""
    return Fraction(dec)


def q2(fr):
    """HALF_UP (away from zero; all values here are >= 0) to 2dp on an
    exact Fraction -> Decimal with 2dp. Independent of decimal.quantize."""
    x = fr * 100
    q, r = divmod(x.numerator, x.denominator)
    if 2 * r >= x.denominator:
        q += 1
    return (Decimal(q) / Decimal(100)).quantize(Decimal("0.01"))


def main():
    scratch = Path(sys.argv[1]) if len(sys.argv) > 1 else (
        Path(os.environ.get("TEMP", ".")) / "phaseB_orm")
    scratch.mkdir(parents=True, exist_ok=True)
    copy = scratch / "db_copy.sqlite3"
    shutil.copyfile(REAL_DB, copy)
    print(f"real db md5: {md5(REAL_DB)}")
    print(f"copy    md5: {md5(copy)}  (must be identical - ORM runs on the copy)")

    sys.path.insert(0, str(ROOT / "backend"))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "concord.settings")
    import django

    django.setup()
    from django.conf import settings

    settings.DATABASES["default"]["NAME"] = str(copy)

    from core import engine, models, payout_holds, document_config
    from core.engine import calculate_for_policy, compute_amounts, resolve_config
    from core.models import Partner, Policy
    from core.rate_resolver import resolve_rate

    real_policies = Policy.objects.filter(ingestion_batch_id=6)
    non_motor = list(real_policies.exclude(product="MOTOR")
                     .select_related("partner").order_by("policy_no"))
    print(f"\nreal consolidated: {real_policies.count()} "
          f"({len(non_motor)} non-motor)")

    # =====================================================================
    # [B4-prod] production dating: every real non-motor policy, NO as_of
    # =====================================================================
    print("\n[B4-prod] calculate_for_policy(policy) - PRODUCTION dating "
          "(as_of = policy issue_date)")
    outcomes = Counter()
    for p in non_motor:
        r = calculate_for_policy(p)
        outcomes[(r.status, r.hold_reason[:9])] += 1
    print("    outcomes:", dict(outcomes))

    # =====================================================================
    # [B3] FORCED as_of=2026-07-15 (SIMULATION - no July book exists):
    # engine vs independent Fraction math, field by field
    # =====================================================================
    print("\n[B3] FORCED as_of=2026-07-15 (SIMULATION): engine result vs "
          "independent Fraction recomputation")
    cfg = resolve_config(JULY15)
    print(f"    config: gst={cfg.gst_pct} tds={cfg.tds_pct}")
    calculated = []
    for p in non_motor:
        r = calculate_for_policy(p, as_of=JULY15)
        if r.status == models.CommissionStatus.CALCULATED:
            calculated.append((p, r))
    print(f"    CALCULATED at forced date: {len(calculated)} of {len(non_motor)}")
    mismatches = 0
    resum_break_gst = resum_break_net = 0
    near_half = []
    for p, r in calculated:
        net_p = frac(p.net_premium)
        rate = frac(r.rate_used)
        gst = frac(cfg.gst_pct)
        tds = frac(r.tds_pct)
        gross_full = net_p * rate / 100 / (1 + gst / 100)
        gst_full = gross_full * gst / 100 if p.partner.gst_registered else Fraction(0)
        tds_full = gross_full * tds / 100
        final_full = gross_full + gst_full
        net_full = final_full - tds_full
        mine = {
            "gross_referral": q2(gross_full),
            "gst_amount": q2(gst_full) if p.partner.gst_registered else Decimal("0.00"),
            "final_referral": q2(final_full),
            "tds_amount": q2(tds_full),
            "net_payable": q2(net_full),
        }
        row_ok = True
        for f_name, my_val in mine.items():
            eng_val = getattr(r, f_name)
            if eng_val != my_val:
                row_ok = False
                mismatches += 1
                print(f"    MISMATCH {p.policy_no} {f_name}: engine={eng_val} "
                      f"independent={my_val}")
        # re-sum property on the STORED figures
        if r.gross_referral + r.gst_amount != r.final_referral:
            resum_break_gst += 1
            print(f"    RE-SUM BREAK {p.policy_no}: stored gross+gst = "
                  f"{r.gross_referral + r.gst_amount} != final {r.final_referral}")
        if r.final_referral - r.tds_amount != r.net_payable:
            resum_break_net += 1
            print(f"    RE-SUM BREAK {p.policy_no}: stored final-tds = "
                  f"{r.final_referral - r.tds_amount} != net {r.net_payable}")
        # distance of each full-precision figure from a half-paisa boundary
        for f_name, full in (("gross", gross_full), ("gst", gst_full),
                             ("tds", tds_full), ("final", final_full),
                             ("net", net_full)):
            frac_part = (full * 100) - (full * 100).numerator // (full * 100).denominator
            dist = abs(frac_part - Fraction(1, 2))
            near_half.append((float(dist), p.policy_no, f_name, str(q2(full))))
        if row_ok:
            print(f"    OK {p.policy_no}: rate={r.rate_used} gross={r.gross_referral} "
                  f"gst={r.gst_amount} final={r.final_referral} tds={r.tds_amount} "
                  f"net={r.net_payable} (all 5 fields == independent)")
    print(f"    field mismatches: {mismatches}; re-sum breaks: "
          f"gross+gst!=final {resum_break_gst}, final-tds!=net {resum_break_net}")
    near_half.sort()
    print("    figures closest to a half-paisa boundary (dist, policy, field, stored):")
    for row in near_half[:3]:
        print("      ", row)
    # sum of net across calculated (cross-check vs phase G's 34,202.44)
    total_net = sum((r.net_payable for _p, r in calculated), Decimal("0"))
    total_prem = sum((p.net_premium for p, _r in calculated), Decimal("0"))
    print(f"    calculated premium sum: {total_prem}; net payable sum: {total_net}")

    # round-EACH-figure alternative (superseded option b): which reals move?
    moved = 0
    for p, r in calculated:
        net_p = frac(p.net_premium)
        gst = frac(cfg.gst_pct)
        tds = frac(r.tds_pct)
        gross_b = frac(q2(net_p * frac(r.rate_used) / 100 / (1 + gst / 100)))
        gst_b = q2(gross_b * gst / 100) if p.partner.gst_registered else Decimal("0.00")
        tds_b = q2(gross_b * tds / 100)
        final_b = q2(gross_b + frac(gst_b))
        net_b = q2(frac(final_b) - frac(tds_b))
        if (final_b, net_b) != (r.final_referral, r.net_payable):
            moved += 1
            print(f"    D-1 SENSITIVE {p.policy_no}: option(b) final={final_b} "
                  f"net={net_b} vs option(a) final={r.final_referral} net={r.net_payable}")
    print(f"    rows where option (a) vs (b) differ: {moved} of {len(calculated)}")

    # =====================================================================
    # [B3-client] the client's own June sheet row B4842729: their figures
    # vs engine compute_amounts at THEIR rate (10%), real premium
    # =====================================================================
    print("\n[B3-client] client June sheet B4842729 back-half cross-check")
    import openpyxl
    wb = openpyxl.load_workbook(
        ROOT / "client_data" / "June Master Payout _V2_after red delete.xlsx",
        read_only=True, data_only=True)
    ws = wb["June Master Payout"]
    header, target = None, None
    for row in ws.iter_rows(min_row=1, max_row=474, values_only=True):
        if header is None and row and any(
                isinstance(c, str) and "Policy" in str(c) for c in row):
            header = row
            continue
        if row and any(str(c).strip() == "B4842729" for c in row if c is not None):
            target = row
            break
    wb.close()
    if target is None:
        print("    policy B4842729 NOT found in June Master Payout sheet")
    else:
        pairs = [(str(h), v) for h, v in zip(header, target)
                 if v is not None and str(h) != "None"]
        print("    client row (non-empty cells):")
        for h, v in pairs:
            print(f"      {h!r}: {v!r}")
        eng = compute_amounts(Decimal("67943"), Decimal("10"), Decimal("2"),
                              Decimal("18"), True)
        print("    engine compute_amounts(67943, rate=10, tds=2, gst=18, "
              "registered=True):")
        for k, v in eng.items():
            print(f"      {k}: {v}")

    # =====================================================================
    # [B4] ZERO vs ABSENT at calculation time - the real portability policy
    # =====================================================================
    print("\n[B4] the real portability policy B4842729")
    pol = Policy.objects.filter(policy_no="B4842729",
                                ingestion_batch_id=6).select_related(
                                    "partner").first()
    if pol is None:
        print("    NOT CONSOLIDATED (no Policy row)")
    else:
        print(f"    product={pol.product} plan_type={pol.plan_type!r} "
              f"insurer={pol.insurer!r} net_premium={pol.net_premium} "
              f"issue_date={pol.issue_date} partner={pol.partner.name!r} "
              f"gst_registered={pol.partner.gst_registered}")
        r1 = calculate_for_policy(pol)  # production dating
        print(f"    PRODUCTION dating: status={r1.status} "
              f"hold_reason={r1.hold_reason[:100]!r}")
        r2 = calculate_for_policy(pol, as_of=JULY15)  # FORCED (simulation)
        print(f"    FORCED 2026-07-15 (SIMULATION): status={r2.status} "
              f"hold_reason={r2.hold_reason!r}")
        print(f"      rate_used={r2.rate_used} gross={r2.gross_referral} "
              f"gst={r2.gst_amount} final={r2.final_referral} "
              f"tds={r2.tds_amount} net={r2.net_payable}")
        if r2.rate_cell is not None:
            c = r2.rate_cell
            print(f"      rate_cell id={c.pk} version={c.version_id} "
                  f"key={c.key_signature!r} rate={c.rate}")
        res = resolve_rate(pol, as_of=JULY15)
        print(f"      resolver: status={res.status} rate={res.rate} "
              f"(RESOLVED means the zero cell is a REAL rate, not a hold)")

    # =====================================================================
    # [B2] ResolveHoldCategory reachability sweep (in-memory shells against
    # the real loaded grid/config; NOTHING saved)
    # =====================================================================
    print("\n[B2] hold-category reachability (synthetic unsaved shells + "
          "real grid data; injections named)")
    real_partner = (Partner.objects.filter(
        slab_assignments__is_archived=False).distinct().first())
    fk_partner = (Partner.objects.filter(
        partner_slab__isnull=False).exclude(
        slab_assignments__is_archived=False).first())
    print(f"    shell partner (assigned): {real_partner.pk} "
          f"{real_partner.name!r} tds_basis={real_partner.tds_basis}")
    print(f"    legacy-FK-only partner: "
          f"{(fk_partner.pk, fk_partner.name) if fk_partner else None}")

    def shell(**kw):
        base = dict(policy_no="AUDIT-SHELL", partner=real_partner,
                    product="HEALTH", plan_type="Fresh",
                    insurer="Care", net_premium=Decimal("10000"),
                    sum_insured=Decimal("1500000"), issue_date=JULY15)
        base.update(kw)
        return Policy(**base)

    def show(tag, res):
        print(f"    {tag}: {res.status}"
              + (f" [{res.hold_category}] {res.hold_reason[:110]!r}"
                 if res.is_hold else f" rate={res.rate} basis={res.basis}"))

    motor_pol = real_policies.filter(product="MOTOR").select_related(
        "partner").first()
    show("PLATFORM  real motor policy, production object",
         resolve_rate(motor_pol))
    show("VERSION   shell no issue/start date", resolve_rate(shell(
        issue_date=None, start_date=None)))
    june_pol = non_motor[0]
    show("VERSION   real policy at its own June issue_date",
         resolve_rate(june_pol))
    if fk_partner is not None:
        show("VERSION   legacy-FK partner shell @2026-06-15 (STEP-1 site)",
             resolve_rate(shell(partner=fk_partner,
                                issue_date=date(2026, 6, 15))))
    show("BASE      shell negative net_premium", resolve_rate(shell(
        net_premium=Decimal("-1"))))
    inj = engine.ResolvedConfig(gst_pct=None, tds_pct={}, renewal_hold_pct=None)
    show("CONFIG    INJECTED ResolvedConfig(gst=None) - synthetic",
         resolve_rate(shell(), config=inj))
    inj2 = engine.ResolvedConfig(gst_pct=Decimal("-1"),
                                 tds_pct={real_partner.tds_basis: Decimal("2")},
                                 renewal_hold_pct=None)
    show("GUARD     INJECTED ResolvedConfig(gst=-1) - synthetic",
         resolve_rate(shell(), config=inj2))
    show("DIMENSION shell blank plan_type (required business_type)",
         resolve_rate(shell(plan_type="")))
    show("DIMENSION shell plan_type='Top Up' (unrecognised)",
         resolve_rate(shell(plan_type="Top Up")))
    show("MEMBER    shell insurer 'HDFC ERGO General Insurance Company'",
         resolve_rate(shell(insurer="HDFC ERGO General Insurance Company")))
    show("BAND(sa)  shell sum_insured=None, insurer 'Care'",
         resolve_rate(shell(sum_insured=None)))
    life_member = models.MembershipEntry.objects.filter(
        table__product="LIFE").first()
    if life_member is not None:
        show(f"BAND(ppt) LIFE shell plan={life_member.source_key!r} ppt=2 "
             "(the deliberate 1-4 gap)",
             resolve_rate(shell(product="LIFE",
                                insurer=life_member.source_key,
                                sum_insured=None, ppt=2)))
        show(f"LIFE      same shell ppt=5 (control - should this resolve?)",
             resolve_rate(shell(product="LIFE",
                                insurer=life_member.source_key,
                                sum_insured=None, ppt=5)))
    # what does the LIFE membership actually key on?
    lt = models.MembershipTable.objects.filter(product="LIFE").first()
    print(f"    (LIFE table source_field={lt.source_field!r}; "
          f"HEALTH table source_field="
          f"{models.MembershipTable.objects.filter(product='HEALTH').first().source_field!r})")
    show("RESOLVE   control: health Care/Fresh/SA 15L shell",
         resolve_rate(shell()))
    show("RESOLVE   control: travel shell insurer 'Care'",
         resolve_rate(shell(product="TRAVEL", sum_insured=None)))
    print("    RateRule rows in DB: %d -> RULE_GATE / OVERRIDE_INPUT / "
          "MODIFIER production-unreachable today (test-only)"
          % models.RateRule.objects.count())
    od_active = models.RateGridCell.objects.filter(
        version__status="ACTIVE", basis="OD", is_archived=False).count()
    print(f"    OD-basis cells in ACTIVE versions: {od_active} -> BASIS "
          "production-unreachable today (motor DRAFT only)")

    # engine-level gate vs resolver-level: 'Top Up' through the ENGINE
    r_top = calculate_for_policy(shell(plan_type="Top Up"), as_of=JULY15)
    print(f"    engine gate on 'Top Up': status={r_top.status} "
          f"reason={r_top.hold_reason[:90]!r}")

    # =====================================================================
    # [B7] config resolution edges
    # =====================================================================
    print("\n[B7] config resolution edges")
    for d in (date(2025, 12, 31), date(2026, 1, 1), JULY15):
        c = resolve_config(d)
        print(f"    resolve_config({d}): gst={c.gst_pct} tds={c.tds_pct} "
              f"renewal_hold={c.renewal_hold_pct}")
    r_nocfg = calculate_for_policy(shell(), as_of=date(2025, 12, 31))
    print(f"    engine at as_of 2025-12-31 (config unset): {r_nocfg.status} "
          f"{r_nocfg.hold_reason[:80]!r}")
    print(f"    payout_holds.resolve_hold_pct(2026-07-01): "
          f"{payout_holds.resolve_hold_pct(date(2026, 7, 1))!r}")
    print(f"    document_config.home_state_code(2026-07-15): "
          f"{document_config.home_state_code(JULY15)!r}")
    print(f"    document_config.hsn_sac_code(2026-07-15): "
          f"{document_config.hsn_sac_code(JULY15)!r}")
    print(f"    document_config.payment_terms(2026-07-15): "
          f"{document_config.payment_terms(JULY15)!r}")

    # =====================================================================
    # [B8] who would the 50/50 hold select on the real book (composition)
    # =====================================================================
    print("\n[B8] real-book health composition per partner (tx-canonical)")
    from core import normalize as nz
    by_partner = {}
    for p in real_policies.filter(product="HEALTH").select_related("partner"):
        tx = nz.normalize_transaction_type(p.plan_type)
        by_partner.setdefault(p.partner.name, Counter())[str(tx)] += 1
    renewal_only = []
    for name, ctr in sorted(by_partner.items()):
        has_fresh = ctr.get("FRESH", 0) > 0
        has_renewal = ctr.get("RENEWAL", 0) > 0
        flag = "RENEWAL-ONLY (hold would fire)" if (
            has_renewal and not has_fresh) else ""
        if has_renewal and not has_fresh:
            renewal_only.append(name)
        print(f"    {name!r}: {dict(ctr)} {flag}")
    print(f"    partners whose health book is renewal-only today: "
          f"{len(renewal_only)} {renewal_only}")
    print("    NOTE: no real CommissionRecord exists (calc never ran), so "
          "derive_holds has no real candidates YET; with RENEWAL_HOLD_PCT "
          "unset, the fire path is the LOUD ValueError -> 400.")
    print("    CommissionHold rows:", models.CommissionHold.objects.count())

    # [B8b] the production derive_holds function itself, on UNSAVED shells
    # (a renewal-only-health partner shape; DB copy supplies the config
    # lookup - RENEWAL_HOLD_PCT has no row, so the LOUD refusal must fire)
    ren_pol = Policy(policy_no="AUDIT-REN", partner=real_partner,
                     product="HEALTH", plan_type="Renewal",
                     insurer="Care", net_premium=Decimal("10000"),
                     issue_date=date(2026, 7, 10))

    class _Rec:  # minimal record shell: only fields derive_holds touches
        def __init__(self, pol):
            self.id = 999001
            self.policy = pol
            self.gross_referral = Decimal("1000.00")

    rec = _Rec(ren_pol)
    try:
        payout_holds.derive_holds(date(2026, 7, 1), [rec], [rec])
        print("    [B8b] derive_holds returned WITHOUT refusing "
              "(unexpected)")
    except ValueError as e:
        print(f"    [B8b] derive_holds LOUD refusal (pct unset): {e}")
    fresh_pol = Policy(policy_no="AUDIT-FRESH", partner=real_partner,
                       product="HEALTH", plan_type="Fresh",
                       insurer="Care", net_premium=Decimal("5000"),
                       issue_date=date(2026, 7, 10))
    plan = payout_holds.derive_holds(
        date(2026, 7, 1), [rec, _Rec(fresh_pol)], [rec])
    print(f"    [B8b] with a FRESH health in scope: plan={dict(plan)} "
          "(empty = hold defeated, full pay)")

    # =====================================================================
    # [B9] motor basis matrix: DB rows vs the pure MATRIX_1_3
    # =====================================================================
    print("\n[B9] motor basis matrix")
    from core import motor_basis
    rows = models.MotorBasisRule.objects.filter(is_archived=False)
    print(f"    MotorBasisRule active rows: {rows.count()}")
    db_map = {(r.vehicle_type, r.policy_type): r.basis for r in rows}
    pure = {(str(vt), str(pt)): str(b) for vt, pt, b in motor_basis.MATRIX_1_3}
    print(f"    pure MATRIX_1_3 entries: {len(pure)}")
    print(f"    PVT_CAR row of MATRIX_1_3: "
          f"{[(k, v) for k, v in pure.items() if k[0] == 'PVT_CAR']}")
    diffs = {k: (db_map.get(k), v) for k, v in pure.items()
             if db_map.get(k) != v}
    print(f"    DB rows matching MATRIX_1_3: {16 - len(diffs)} of 16 "
          f"(0 expected - no rows loaded)")
    mres = motor_basis.resolve_motor_basis(
        models.MotorVehicleType.PVT_CAR, models.MotorPolicyType.OD, JULY15)
    print(f"    resolve_motor_basis(PVT_CAR, OD, 2026-07-15) = {mres!r}")

    print("\nreal db md5 AFTER probe:", md5(REAL_DB), "(must equal the top line)")


if __name__ == "__main__":
    main()
