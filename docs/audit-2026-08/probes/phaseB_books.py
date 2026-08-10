"""Phase B probe 3: the stored grid cells vs the md5-pinned source books.

Audit phase B areas B5 (grid data vs the client's books, cell by cell) and
B4 (what the source books actually contain per cell). READ-ONLY: the
workbooks are opened by grid_loader.parse_book (openpyxl data_only) and by
this probe for spot-checks; the database is a BYTE-IDENTICAL COPY (md5
printed) so nothing can write the real one. Nothing is persisted.

METHOD NOTE (honesty about independence): cell LOCATIONS come from the
tracked parse specs (grid_parse_specs.REAL_BOOKS - the same specs the s62
load used), so this compares STORED CELLS vs BOOK CONTENT; it does not
re-derive the block layout. Two independence belts are added: (1) a raw
re-CLASSIFICATION of every parsed cell's raw_value by this probe's own
rules, cross-checked against the loader's kind; (2) a hand spot-check that
re-reads sampled cells straight off the workbook (value + number_format)
and re-derives the DISPLAYED rate with this probe's own regex, never
grid_loader.displayed_rate.

Usage:
  .venv\\Scripts\\python docs/audit-2026-08/probes/phaseB_books.py <scratch_dir>
"""
import hashlib
import os
import re
import shutil
import sys
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
REAL_DB = ROOT / "backend" / "db.sqlite3"


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


_MY_PCT_FMT = re.compile(r"^\s*[#0,]+(?:\.(0+))?\s*%\s*$")
_MY_PCT_TEXT = re.compile(r"(\d+(?:\.\d+)?)\s*%")


def my_classify(raw):
    """This probe's OWN classification of a raw source cell value."""
    if raw is None:
        return "blank"
    if isinstance(raw, str):
        t = raw.strip()
        if t == "":
            return "blank"
        if t == "-":
            return "dash"
        if len(t) == 1 and t.isalpha():
            return "single_letter"
        if _MY_PCT_TEXT.search(t):
            return "text_with_pct"
        return "other_text"
    if isinstance(raw, bool):
        return "bool"
    if raw == 0:
        return "literal_zero"
    if 0 < raw <= 1:
        return "fraction"
    return "number_gt_1"


def main():
    scratch = Path(sys.argv[1]) if len(sys.argv) > 1 else (
        Path(os.environ.get("TEMP", ".")) / "phaseB_books")
    scratch.mkdir(parents=True, exist_ok=True)
    copy = scratch / "db_copy.sqlite3"
    shutil.copyfile(REAL_DB, copy)
    print(f"real db md5: {md5(REAL_DB)}")
    print(f"copy    md5: {md5(copy)}")

    sys.path.insert(0, str(ROOT / "backend"))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "concord.settings")
    import django

    django.setup()
    from django.conf import settings

    settings.DATABASES["default"]["NAME"] = str(copy)

    import openpyxl
    from core import grid_loader, grid_parse_specs, models

    slab_ids = {s.code: s.pk for s in models.PartnerSlab.objects.all()}
    print(f"slabs: {slab_ids}")

    grand_diffs = 0
    for book in grid_parse_specs.REAL_BOOKS:
        path = ROOT / book["path_rel"]
        print(f"\n== {book['label']} ==")
        print(f"   on-disk md5: {md5(path)} (spec pin {book['md5']})")
        parsed = grid_loader.parse_book(path, book)
        blocking = [f for f in parsed.findings if f.severity == "BLOCKING"]
        print(f"   book-level findings: {[f.code for f in parsed.findings]}"
              f" (BLOCKING: {len(blocking)})")
        if blocking:
            for f in blocking:
                print("   BLOCKING:", f.code, f.where, f.message[:120])
            continue
        slab_id = slab_ids[book["slab_code"]]

        for block in parsed.blocks:
            if not block.parsed:
                continue
            blocked = [f for f in block.findings if f.severity == "BLOCKING"]
            print(f"\n   -- block {block.block_id} ({block.product}) "
                  f"cells={len(block.cells)} findings="
                  f"{Counter(f.code for f in block.findings) or '{}'}")
            if blocked:
                print("      BLOCKING findings - cells not compared:",
                      [f.code for f in blocked])
                continue

            # [B4-2] raw census: loader kind vs this probe's classification
            census = Counter()
            for cell in block.cells:
                census[my_classify(cell.raw_value)] += 1
            print(f"      raw census (this probe's classes): {dict(census)}")
            print(f"      loader stats (incl. absent = dash/blank NO-CELL): "
                  f"{block.stats}")
            letters = [(c.source_cell, c.raw_value) for c in block.cells
                       if my_classify(c.raw_value) == "single_letter"]
            if letters:
                print("      SINGLE-LETTER CELLS:", letters)

            # stored ACTIVE (non-motor) / DRAFT (motor) version for this
            # (product, slab)
            status = ("DRAFT" if block.product == "MOTOR" else "ACTIVE")
            version = (models.RateGridVersion.objects
                       .filter(product=block.product, partner_slab_id=slab_id,
                               status=status)
                       .order_by("-effective_month", "-id").first())
            if version is None:
                print(f"      NO {status} version for ({block.product}, "
                      f"slab {slab_id})")
                continue
            stored = {c.key_signature: c
                      for c in version.cells.filter(is_archived=False)}

            book_map = {}
            for cell in block.cells:
                sig = models.grid_key_signature(cell.key)
                disp = grid_loader.displayed_rate(cell)
                if sig in book_map:
                    print(f"      DUP parsed key {sig} at {cell.source_cell}")
                book_map[sig] = (disp, cell)

            only_book = sorted(set(book_map) - set(stored))
            only_stored = sorted(set(stored) - set(book_map))
            diffs = []
            for sig, (disp, cell) in book_map.items():
                sc = stored.get(sig)
                if sc is None:
                    continue
                if sc.rate != disp.quantize(Decimal("0.0001")):
                    diffs.append((sig, str(disp), str(sc.rate),
                                  cell.source_cell))
                if str(sc.basis) != str(cell.basis):
                    diffs.append((sig, f"basis {cell.basis}",
                                  f"stored {sc.basis}", cell.source_cell))
            grand_diffs += len(diffs) + len(only_book) + len(only_stored)
            print(f"      stored v{version.pk} [{status}] cells={len(stored)}"
                  f" | book-parsed={len(book_map)}")
            print(f"      in book NOT stored: {len(only_book)}"
                  + (f" {only_book[:4]}" if only_book else ""))
            print(f"      stored NOT in book: {len(only_stored)}"
                  + (f" {only_stored[:4]}" if only_stored else ""))
            print(f"      rate/basis DIFFS: {len(diffs)}")
            for d in diffs[:10]:
                print("        DIFF", d)

            # memberships: book entries vs stored table entries
            for mem in block.memberships:
                table = (models.MembershipTable.objects
                         .filter(product=block.product, name=mem.name,
                                 is_archived=False)
                         .order_by("-effective_month").first())
                if table is None:
                    print(f"      membership {mem.name}: NO stored table")
                    continue
                book_pairs = {(t, m) for t, m, _w in mem.entries}
                stored_pairs = {(e.source_key, e.member_value)
                                for e in table.entries.all()}
                extra = stored_pairs - book_pairs
                missing = book_pairs - stored_pairs
                print(f"      membership {mem.name}: book={len(book_pairs)} "
                      f"stored={len(stored_pairs)} missing-from-stored="
                      f"{len(missing)} extra-in-stored={len(extra)}")
                if missing:
                    print("        MISSING:", sorted(missing)[:6])
                if extra:
                    alias_added = models.AuditLog.objects.filter(
                        action="MEMBERSHIP_ALIAS_ADDED").count()
                    print(f"        extra (human aliases expected; "
                          f"MEMBERSHIP_ALIAS_ADDED audit rows in DB: "
                          f"{alias_added}):")
                    for pair in sorted(extra)[:30]:
                        print("          +", pair)

        # [B5-4] independent spot-check straight off the workbook
        print("\n   -- independent display spot-check (probe's own math)")
        wb = openpyxl.load_workbook(path, data_only=True)
        checked = 0
        try:
            for block in parsed.blocks:
                if not block.parsed or not block.cells:
                    continue
                ws = wb[block.sheet]
                for cell in block.cells[:: max(1, len(block.cells) // 3)]:
                    coord = cell.source_cell.split("!")[-1]
                    raw = ws[coord].value
                    fmt = ws[coord].number_format
                    if raw is None or isinstance(raw, str):
                        continue
                    m = _MY_PCT_FMT.match(str(fmt).split(";")[0])
                    if not m:
                        continue
                    dec = len(m.group(1) or "")
                    mine = (Decimal(str(raw)) * 100).quantize(
                        Decimal(1).scaleb(-dec), rounding=ROUND_HALF_UP)
                    sig = models.grid_key_signature(cell.key)
                    status = ("DRAFT" if block.product == "MOTOR"
                              else "ACTIVE")
                    sc = models.RateGridCell.objects.filter(
                        version__product=block.product,
                        version__partner_slab_id=slab_ids[book["slab_code"]],
                        version__status=status,
                        key_signature=sig, is_archived=False).first()
                    verdict = ("MATCH" if sc is not None
                               and sc.rate == mine.quantize(Decimal("0.0001"))
                               else "MISMATCH-or-missing")
                    print(f"      {block.block_id} {cell.source_cell} "
                          f"raw={raw!r} fmt={fmt!r} my_displayed={mine} "
                          f"stored={sc.rate if sc else None} {verdict}")
                    checked += 1
                    if checked >= 14:
                        break
                if checked >= 14:
                    break
        finally:
            wb.close()

    print(f"\nGRAND TOTAL stored-vs-book differences: {grand_diffs}")
    print("real db md5 AFTER probe:", md5(REAL_DB))


if __name__ == "__main__":
    main()
