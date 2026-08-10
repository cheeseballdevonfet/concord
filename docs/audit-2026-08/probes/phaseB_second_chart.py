"""Phase B probe 4 (B6): the SECOND rate chart, extracted in full.

The client's own June payout workbook (protected client_data/ tree, opened
READ-ONLY via openpyxl read_only) carries two lookup sheets the June payout
ran off - 'Rate Chart Health' and 'Rate Chart SME_LIFE_Travel' - which are
NOT the Referral Grids book the platform loaded. This probe extracts BOTH
in full (bounded row scan; the sheet dimension metadata is format-inflated)
and prints every non-empty row so the comparison against the loaded grid
can be built on the real shape, not a guessed one.

Usage:
  .venv\\Scripts\\python docs/audit-2026-08/probes/phaseB_second_chart.py [--dump-only]
"""
import sys
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[3]
BOOK = ROOT / "client_data" / "June Master Payout _V2_after red delete.xlsx"
EMPTY_STOP = 60  # consecutive fully-empty rows -> end of content


def dump_sheet(wb, name, max_col=None):
    ws = wb[name]
    print(f"\n== sheet {name!r} (reported dims {ws.max_row} x {ws.max_column}) ==")
    empties = 0
    out = []
    for i, row in enumerate(ws.iter_rows(values_only=True), start=1):
        vals = list(row[:max_col] if max_col else row)
        if all(v is None or str(v).strip() == "" for v in vals):
            empties += 1
            if empties >= EMPTY_STOP:
                break
            continue
        empties = 0
        trimmed = [(j, v) for j, v in enumerate(vals, start=1) if v is not None]
        out.append((i, trimmed))
    print(f"   non-empty rows: {len(out)} (scan stopped after {EMPTY_STOP} "
          "consecutive empties)")
    for i, cells in out:
        print(f"   r{i}: {cells}")
    return out


def compare():
    """June-payout rows (the rates the client ACTUALLY paid in June) vs the
    loaded ACTIVE grid, row by row, rupees quantified.

    METHOD (audit analysis, NOT production behavior): the insurer-name ->
    rate-row mapping below is an AUDIT-ONLY normalized join built from the
    stored membership table; production matching is byte-exact and would
    HOLD on their spellings. Slab join: their 'Partner Type' Regular ->
    TYPE_1, SAAS -> TYPE_2; their Agent/Large/Aggregate classes have NO
    platform counterpart and are counted out-of-scope. Their formula is
    the same GST-inclusive divisor chain (proved on B4842729), so the
    rupee delta is reported at the GROSS level: net_premium x
    (their% - our%) / 100 / 1.18."""
    import hashlib
    import shutil
    import os

    scratch = Path(os.environ.get("TEMP", ".")) / "phaseB_chart"
    scratch.mkdir(parents=True, exist_ok=True)
    copy = scratch / "db_copy.sqlite3"
    real_db = ROOT / "backend" / "db.sqlite3"
    shutil.copyfile(real_db, copy)

    def md5(path):
        h = hashlib.md5()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()

    print(f"real db md5: {md5(real_db)}")
    print(f"copy    md5: {md5(copy)}")

    sys.path.insert(0, str(ROOT / "backend"))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "concord.settings")
    import django

    django.setup()
    from django.conf import settings

    settings.DATABASES["default"]["NAME"] = str(copy)

    from decimal import Decimal
    from core import models, normalize

    # stored ACTIVE health/travel cells per slab
    cells = {}
    for v in models.RateGridVersion.objects.filter(status="ACTIVE"):
        for c in v.cells.filter(is_archived=False):
            cells[(v.product, v.partner_slab_id, c.key_signature)] = c.rate

    # audit-only normalized insurer -> health rate_row map
    def norm(name):
        drop = {"insurance", "company", "limited", "ltd", "general",
                "health", "co", "the", "and", "allied", "india", "of"}
        toks = [t for t in str(name).lower().replace(".", " ").split()
                if t not in drop]
        return " ".join(toks)

    row_map = {}
    ambiguous_names = set()
    htable = models.MembershipTable.objects.filter(
        product="HEALTH", name="health_rate_row").first()
    for e in htable.entries.all():
        key = norm(e.source_key)
        if key in row_map and row_map[key] != e.member_value:
            ambiguous_names.add(key)
        row_map.setdefault(key, e.member_value)
    for a in sorted(ambiguous_names):
        row_map.pop(a, None)
    print(f"audit name-map entries: {len(row_map)} "
          f"(ambiguous dropped: {sorted(ambiguous_names) or 'none'})")

    def find_row(company_norm):
        """Audit-only fuzzy join: exact norm, space-stripped norm, then
        membership-norm as word-boundary prefix of the company norm (both
        spaced and space-stripped). Production matching is BYTE-EXACT and
        holds instead - this join exists only to separate 'rate differs'
        from 'name unmapped' honestly."""
        if company_norm in row_map:
            return row_map[company_norm]
        squeezed = company_norm.replace(" ", "")
        hits = set()
        for key, rowtok in row_map.items():
            k2 = key.replace(" ", "")
            if squeezed == k2:
                hits.add(rowtok)
            elif company_norm.startswith(key + " ") or squeezed.startswith(k2):
                hits.add(rowtok)
        return hits.pop() if len(hits) == 1 else None

    travel_allowed = {norm(e.source_key) for e in
                      models.MembershipTable.objects.filter(
                          product="TRAVEL").first().entries.all()}

    def travel_ok(company_norm):
        squeezed = company_norm.replace(" ", "")
        for key in travel_allowed:
            k2 = key.replace(" ", "")
            if (company_norm == key or squeezed == k2
                    or company_norm.startswith(key + " ")
                    or squeezed.startswith(k2)):
                return True
        return False

    slab_of = {"Regular": 1, "SAAS": 2}

    wb = openpyxl.load_workbook(BOOK, read_only=True, data_only=True)
    ws = wb["June Master Payout"]
    rows = ws.iter_rows(min_row=1, max_row=474, values_only=True)
    header = None
    for row in rows:
        if row and any(str(c).strip() == "Policy No." for c in row if c):
            header = list(row)
            break
    idx = {str(h).strip(): i for i, h in enumerate(header) if h is not None}
    print(f"header columns found: {sorted(k for k in idx)[:12]} ...")

    def g(row, name):
        i = idx.get(name)
        return row[i] if i is not None and i < len(row) else None

    counts = {"match": 0, "rate_diff": 0, "we_hold_they_paid": 0,
              "zero_both": 0, "oos_partner_class": 0, "oos_product": 0,
              "skipped_no_rate": 0}
    D = Decimal
    diff_gross = D("0")
    hold_paid_net = D("0")
    diff_rows = []
    hold_rows = []
    seg_ctr = {}
    for row in rows:
        seg = g(row, "Segment")
        if seg is None or g(row, "Policy No.") is None:
            continue
        seg = str(seg).strip()
        seg_ctr[seg] = seg_ctr.get(seg, 0) + 1
        their_rate = g(row, "Referal rates.")
        prem = g(row, "Net Premium Paid")
        ptype = str(g(row, "Partner Type") or "").strip()
        if seg in ("Motor", "SME", "Life"):
            counts["oos_product"] += 1
            continue
        if ptype not in slab_of:
            counts["oos_partner_class"] += 1
            continue
        if their_rate is None or prem is None:
            counts["skipped_no_rate"] += 1
            continue
        slab = slab_of[ptype]
        theirs = D(str(their_rate)) * 100
        premium = D(str(prem))
        company = norm(g(row, "Company Name") or "")
        plan = g(row, "Plan Type")
        tx = normalize.normalize_transaction_type(plan)
        ours = None
        why_hold = None
        if seg in ("Health-Travel", "Travel", "Health - Travel",
                   "Health-PA"):
            if travel_ok(company):
                ours = cells.get(("TRAVEL", slab, "insurer_allowed=ALLOWED"))
            else:
                why_hold = "travel insurer not in allowlist"
        elif seg == "Health":
            rate_row = find_row(company)
            if rate_row is None:
                why_hold = f"insurer {company!r} unmapped/ambiguous"
            elif tx is None:
                why_hold = f"plan type {plan!r} unrecognised -> HOLD"
            else:
                sa = g(row, "Sum Assured")
                if sa is None:
                    why_hold = "Sum Assured absent -> sa_band underivable"
                else:
                    band = ("SA_GTE_10L" if D(str(sa)) >= 1000000
                            else "SA_LT_10L")
                    sig = (f"business_type={tx}|rate_row={rate_row}"
                           f"|sa_band={band}")
                    ours = cells.get(("HEALTH", slab, sig))
                    if ours is None:
                        why_hold = f"no ACTIVE cell for {sig}"
        else:
            counts["oos_product"] += 1
            continue
        if ours is None:
            counts["we_hold_they_paid"] += 1
            paid = g(row, "NET PAYABLE (INCL- OF GST).")
            if paid is not None:
                hold_paid_net += D(str(paid)).quantize(D("0.01"))
            hold_rows.append((g(row, "Policy No."), seg, ptype,
                              str(plan), company, str(premium),
                              str(their_rate), why_hold))
            continue
        if abs(theirs - ours) < D("0.005"):
            if ours == 0:
                counts["zero_both"] += 1
            else:
                counts["match"] += 1
        else:
            counts["rate_diff"] += 1
            delta = (premium * (theirs - ours) / 100
                     / D("1.18")).quantize(D("0.01"))
            diff_gross += delta
            diff_rows.append((g(row, "Policy No."), seg, ptype,
                              str(plan), company, str(premium),
                              f"theirs={theirs} ours={ours}",
                              f"gross_delta={delta}"))
    wb.close()
    print(f"\nsegment census of the June payout sheet: {seg_ctr}")
    print(f"comparison counts: {counts}")
    print(f"\nRATE DIFFS ({len(diff_rows)}) - gross rupee delta total "
          f"{diff_gross} (positive = client paid MORE than our grid):")
    for r in diff_rows:
        print("   ", r)
    print(f"\nWE-HOLD-THEY-PAID rows ({len(hold_rows)}) - their net paid "
          f"total {hold_paid_net}:")
    for r in hold_rows:
        print("   ", r)
    print("\nreal db md5 AFTER:", md5(real_db))


def main():
    if "--compare" in sys.argv:
        compare()
        return
    wb = openpyxl.load_workbook(BOOK, read_only=True, data_only=True)
    try:
        dump_sheet(wb, "Rate Chart Health")
        dump_sheet(wb, "Rate Chart SME_LIFE_Travel")
    finally:
        wb.close()


if __name__ == "__main__":
    main()
