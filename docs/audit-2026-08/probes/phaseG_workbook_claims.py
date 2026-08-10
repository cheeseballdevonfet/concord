"""Phase G probe: the client-workbook claims, read first-hand from the files.

Audit phase G (G1). READ-ONLY: openpyxl read_only=True over the two
protected client_data workbooks; nothing is written anywhere.

Claims under test (ledger, sessions s72 / s71 top-up 7 / top-up 8):
  - the June CLOSURE book md5 455ba104337bd797d5261c0db39617b6 and the
    June MASTER PAYOUT book md5 51a6b6e8f1e1c03783042d2ce40ae49c are
    DIFFERENT files (top-up 8's two-files-ran-together correction);
  - the closure book has 382 data rows plus its OWN second header block
    at sheet row 311; 308 data rows sit before that block and 74 after,
    and ZERO rows after share a policy number with any row before (s72's
    refutation of the claimed double-pay);
  - the client's own June Master Payout prices policy B4842729 (Care
    Supreme, Portability, net premium 67,943) at 'Referal rates.' 0.1 ->
    gross 5757.881355932203, GST 1036.4186440677965, TDS 115.15762711864407,
    NET PAYABLE 6679.142372881356 (top-up 8, read off their sheet).

Usage:  .venv\\Scripts\\python docs/audit-2026-08/probes/phaseG_workbook_claims.py
"""
import hashlib
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[3]
CLOSURE = ROOT / "client_data" / "concord testing data june.xlsx"
PAYOUT = ROOT / "client_data" / "June Master Payout _V2_after red delete.xlsx"


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    print("== phase G workbook derivations ==")
    m1, m2 = md5(CLOSURE), md5(PAYOUT)
    print(f"closure book md5: {m1}")
    print(f"payout  book md5: {m2}")
    print(f"distinct files: {m1 != m2}")

    # --- closure book structure ---
    wb = load_workbook(CLOSURE, read_only=True, data_only=True)
    ws = wb[wb.sheetnames[0]]
    print(f"\nclosure sheets: {wb.sheetnames}; using {ws.title!r}")
    rows = list(ws.iter_rows(values_only=True))
    print(f"total sheet rows: {len(rows)} (row 1 = header)")
    header = [str(c) if c is not None else "" for c in rows[0]]
    print(f"header row 1 first 4 cells: {header[:4]}")
    # find the repeated header block: a row whose first cell reads like 'Policy No.'
    second_header_idx = None
    for i, r in enumerate(rows[1:], start=2):
        cells = [str(c).strip() for c in r if c is not None]
        if any(c == "Policy No." for c in cells):
            second_header_idx = i
            print(f"second header block at sheet row {i}: first 6 non-empty cells {cells[:6]}")
            break
    nonempty = [
        (i, r) for i, r in enumerate(rows[1:], start=2)
        if any(c is not None and str(c).strip() != "" for c in r)
    ]
    print(f"non-empty rows below row 1: {len(nonempty)}")
    pol_col = None
    for j, h in enumerate(header):
        if h.strip().lower() in ("policy_no", "policy no", "policy no."):
            pol_col = j
            break
    print(f"policy-no column index in header row 1: {pol_col} ({header[pol_col]!r})" if pol_col is not None else "policy-no column NOT FOUND in header row 1")
    if second_header_idx and pol_col is not None:
        def pol(r):
            v = r[pol_col] if pol_col < len(r) else None
            return str(v).strip() if v is not None else ""

        before = [(i, r) for i, r in nonempty if i < second_header_idx]
        after = [(i, r) for i, r in nonempty if i > second_header_idx]
        print(f"data rows before the second header: {len(before)}; after: {len(after)}")
        pol_before = {pol(r) for _, r in before if pol(r)}
        pol_after = {pol(r) for _, r in after if pol(r) and pol(r) != "Policy No."}
        overlap = pol_before & pol_after
        print(f"policy numbers before {len(pol_before)} / after {len(pol_after)} / OVERLAP: {len(overlap)} {sorted(overlap)[:5]}")
        # the one real duplicate in the book (DB batch 6 shows 1 DUPLICATE): repeated policy nos overall
        from collections import Counter

        all_pol = Counter(pol(r) for _, r in nonempty if pol(r) and pol(r) != "Policy No.")
        dups = {k: v for k, v in all_pol.items() if v > 1}
        print(f"repeated policy numbers in the whole book (excl. header text): {dups}")
    wb.close()

    # --- payout book: policy B4842729 ---
    wb2 = load_workbook(PAYOUT, read_only=True, data_only=True)
    print(f"\npayout book sheets: {wb2.sheetnames}")
    found = False
    for name in wb2.sheetnames:
        ws2 = wb2[name]
        hdr = None
        for r in ws2.iter_rows(values_only=True):
            if hdr is None:
                hdr = [str(c).strip() if c is not None else "" for c in r]
                continue
            if any(c is not None and "B4842729" in str(c) for c in r):
                found = True
                print(f"B4842729 found on sheet {name!r}:")
                for h, v in zip(hdr, r):
                    if v is not None and str(v).strip() != "":
                        print(f"    {h!r}: {v!r}")
                break
        if found:
            break
    if not found:
        print("B4842729 NOT FOUND in the payout book")
    wb2.close()
    print("\n== end workbook derivations ==")


if __name__ == "__main__":
    main()
