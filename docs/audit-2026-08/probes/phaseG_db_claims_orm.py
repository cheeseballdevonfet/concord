"""Phase G probe 2/2: Django-ORM derivation of the ledger's DB-backed claims.

Audit phase G (G1) of docs/SPRINT_SYSTEM_AUDIT_PLAN.md. This is the SECOND
of the two independent derivations rule 1.3 requires. It runs against a
BYTE-IDENTICAL COPY of backend/db.sqlite3 (md5-proven below) so that no ORM
code path can possibly write to the real database. Resolver/engine calls
are pure in-memory computation; nothing is saved.

SIMULATION NOTE (rule 1.2): the as_of=2026-07-15 sweep below is a FORCED
DATE, reproducing the ledger's own forced-date figure. The production path
(calc_runs -> record_commission with no as_of) uses each policy's
issue_date; that path is derived here separately with as_of=None.

Usage:
  .venv\\Scripts\\python docs/audit-2026-08/probes/phaseG_db_claims_orm.py <scratch_dir>
"""
import hashlib
import os
import shutil
import sys
from collections import Counter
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
    scratch = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(os.environ.get("TEMP", ".")) / "phaseG_orm"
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

    from django.db.models import Sum
    from core.models import IngestionRow, Policy, Partner
    from core.ingestion import resolve_partner, resolve_insurer
    from core.rate_resolver import resolve_rate
    from core.engine import calculate_for_policy

    held = IngestionRow.objects.filter(batch_id=6, status="HELD")

    # [A] money sums via ORM DecimalField semantics (route 2 for probe 1's [1],[2],[4])
    print("\n[A] ORM sums (DecimalField semantics)")
    print("    held count:", held.count())
    print("    held premium Sum():", held.aggregate(s=Sum("net_premium"))["s"])
    py_sum = sum((r.net_premium for r in held), Decimal("0"))
    print("    held premium python-sum of field values:", py_sum)
    tir = held.filter(partner_raw="Tirupati")
    print("    Tirupati:", tir.count(), tir.aggregate(s=Sum("net_premium"))["s"])
    rest = held.exclude(partner_raw="Tirupati")
    print("    remainder:", rest.count(), rest.aggregate(s=Sum("net_premium"))["s"])
    sme = IngestionRow.objects.filter(batch_id=6, product="SME")
    print("    SME:", sme.count(), sme.aggregate(s=Sum("net_premium"))["s"])

    # [B] CLAIM (t7): 242 rows blocked on PARTNER, 70 on INSURER, 35 on both;
    #     (s72): 137 non-Tirupati rows across 28 partner + 14 company spellings;
    #     (t8): 33 of 70 insurer-blocked rows are MOTOR
    print("\n[B] live re-resolution of the 277 held rows against the current master")
    p_blocked = i_blocked = both = 0
    p_spell, i_spell = set(), set()
    i_blocked_products = Counter()
    for r in held:
        pu = resolve_partner(r.partner_raw) is None
        iu = resolve_insurer(r.insurer_raw) is None
        if pu:
            p_blocked += 1
            p_spell.add(r.partner_raw)
        if iu:
            i_blocked += 1
            i_spell.add(r.insurer_raw)
            i_blocked_products[r.product] += 1
        if pu and iu:
            both += 1
    print(f"    partner-blocked {p_blocked} / insurer-blocked {i_blocked} / both {both}")
    print(f"    distinct unresolved partner spellings: {len(p_spell)} (incl Tirupati: {'Tirupati' in p_spell})")
    print(f"    distinct unresolved insurer spellings: {len(i_spell)}")
    print(f"    insurer-blocked rows by product: {dict(i_blocked_products)}")
    print(f"    unresolved insurer names: {sorted(i_spell)}")

    # [C] CLAIM (s72 correction): all 19 non-motor batch-6 policies at their OWN
    #     issue dates -> (HOLD,'VERSION') x19  [production-path as_of]
    nonmotor = Policy.objects.filter(ingestion_batch_id=6).exclude(product="MOTOR").order_by("id")
    print("\n[C] resolver at each policy's own issue date (production as_of): n =", nonmotor.count())
    outcomes = Counter()
    for p in nonmotor:
        res = resolve_rate(p)  # as_of=None -> the resolver's own default dating
        outcomes[(res.status, res.hold_category)] += 1
    print("    resolve_rate(policy) (status, hold_category):", dict(outcomes))

    # [D] SIMULATION (t7's own forced-date number): as_of=2026-07-15 engine pass
    import datetime

    as_of = datetime.date(2026, 7, 15)
    print("\n[D] FORCED as_of=2026-07-15 engine pass over the 19 non-motor policies (SIMULATION, matches t7's method)")
    n_calc = n_hold = 0
    prem = Decimal("0")
    net = Decimal("0")
    rates = Counter()
    holds = Counter()
    hold_names = []
    for p in nonmotor:
        cr = calculate_for_policy(p, as_of=as_of)
        st = getattr(cr, "status", None)
        if st == "CALCULATED":
            n_calc += 1
            prem += p.net_premium
            net += cr.net_payable
            rates[str(cr.rate_used)] += 1
        else:
            n_hold += 1
            reason = getattr(cr, "hold_reason", "") or ""
            cat = reason.split("]")[0].lstrip("[") if reason.startswith("[") else reason[:30]
            holds[cat] += 1
            hold_names.append((p.policy_no, p.insurer, cat))
    print(f"    CALCULATED {n_calc} / HOLD {n_hold}")
    print(f"    premium of CALCULATED: {prem}")
    print(f"    net payable of CALCULATED: {net}")
    print(f"    rate_used distribution: {dict(rates)}")
    print(f"    hold categories: {dict(holds)}")
    for t in hold_names:
        print("      HOLD:", t)

    # [E] CLAIM (t8): B4842729 is HEALTH portability, net premium 67,943, SAAS
    #     (TYPE_2) partner; resolves rate 0.0000 at 2026-07-15
    print("\n[E] policy B4842729")
    b = Policy.objects.filter(policy_no="B4842729").first()
    if b is None:
        print("    NOT FOUND as a consolidated policy")
    else:
        print(f"    product={b.product} plan_type={b.plan_type} net_premium={b.net_premium} partner={b.partner.name} type={b.partner.partner_type}")
        res = resolve_rate(b, as_of=as_of)
        print(f"    resolve_rate @2026-07-15: status={res.status} rate={res.rate}")
        res2 = resolve_rate(b)
        print(f"    resolve_rate @default dating: status={res2.status} hold={res2.hold_category} reason={res2.hold_reason[:100]}")

    # [F] CLAIM (t8): Rollover rows' Fire-vs-other descriptor lives in Type of
    #     Policy -> where is it stored on the staged row?
    print("\n[F] the 6 SME Rollover rows: where the type_of_policy descriptor lives")
    for r in IngestionRow.objects.filter(batch_id=6, product="SME", plan_type__icontains="ollover"):
        print(f"    row {r.source_row_number}: segment={r.segment!r} attrs={r.product_attributes!r}")

    print("\n== end of ORM derivations ==")


if __name__ == "__main__":
    main()
