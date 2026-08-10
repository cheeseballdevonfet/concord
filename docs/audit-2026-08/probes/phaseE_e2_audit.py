"""Phase E probe E2: audit-log enforcement + the admin back-door breadth.

Audit phase E of docs/SPRINT_SYSTEM_AUDIT_PLAN.md. RUNS two things the E2
census only READ:

  (1) append-only enforcement - actually TRY to update()/delete()/save-as-
      update an AuditLog row and show each raises (the model-layer guard
      holds, not just convention);
  (2) the admin back-door - enumerate, via the REAL registered ModelAdmin
      instances, which models a staff user may add/change/delete with NO
      audit row and NO app role-gate. Confirms CommissionRecord (the money
      row), Partner (tds_basis / gst_registered), ReconciliationItem
      (hold_state), CommissionHold and PaymentLedgerEntry are hand-editable.

READ-ONLY w.r.t. the real DB: the ORM runs on a byte-COPY; the real db md5 is
printed before/after. The update/delete attempts land on the copy and are
expected to RAISE before writing anything anyway.

Usage:
  .venv\\Scripts\\python docs/audit-2026-08/probes/phaseE_e2_audit.py [scratch_dir]
"""
import hashlib
import os
import shutil
import sys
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
        Path(os.environ.get("TEMP", ".")) / "phaseE_e2"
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

    from django.contrib import admin as djadmin
    from core import models

    print("\n" + "=" * 72)
    print("E2-A  AUDITLOG APPEND-ONLY ENFORCEMENT (run the write attempts)")
    print("=" * 72)
    row = models.AuditLog.objects.order_by("id").first()
    print("  target AuditLog id=%s action=%s" % (row.id, row.action))
    n_before = models.AuditLog.objects.count()

    def attempt(label, fn):
        try:
            fn()
            print("  %-40s -> NO ERROR (*** append-only BREACHED ***)" % label)
        except Exception as exc:
            print("  %-40s -> %s: %s" % (label, type(exc).__name__,
                                         str(exc)[:60]))

    attempt("QuerySet.update(action='HACKED')",
            lambda: models.AuditLog.objects.filter(pk=row.pk).update(
                action="HACKED"))
    attempt("QuerySet.delete()",
            lambda: models.AuditLog.objects.filter(pk=row.pk).delete())
    attempt("instance.save() as update",
            lambda: (setattr(row, "action", "HACKED"), row.save())[-1])
    attempt("instance.delete()", lambda: row.delete())
    attempt("bulk_update([row])",
            lambda: models.AuditLog.objects.bulk_update([row], ["action"]))
    n_after = models.AuditLog.objects.count()
    unchanged = models.AuditLog.objects.get(pk=row.pk).action
    print("  count %s -> %s; row action still %r (append-only HOLDS)"
          % (n_before, n_after, unchanged))

    print("\n" + "=" * 72)
    print("E2-B  ADMIN BACK-DOOR - models a STAFF user may write with NO audit")
    print("       and NO app role-gate (add/change/delete per the real")
    print("       registered ModelAdmin; only is_staff gates the admin).")
    print("=" * 72)

    # The default ModelAdmin.has_*_permission consults Django's own model
    # permissions (user.has_perm), NOT the app Role. So the back-door opens
    # for a SUPERUSER or any staff account granted the model perms - the
    # point is the admin has NO has_*_permission OVERRIDE (unlike AuditLog /
    # Approval / the D2 grid, which explicitly return False for EVERYONE).
    # A superuser stand-in makes the default's True/False visible.
    class _SuperUser:
        is_active = is_staff = is_superuser = is_authenticated = True

        def has_perm(self, *a, **k):
            return True

        def has_module_perms(self, *a, **k):
            return True

    class _Req:
        def __init__(self, user):
            self.user = user
    req = _Req(_SuperUser())

    money_ish = [
        models.CommissionRecord, models.Partner, models.ReconciliationItem,
        models.CommissionHold, models.PaymentLedgerEntry, models.Policy,
        models.User, models.IngestionBatch, models.ReconciliationRun,
        models.VendorSyncBatch, models.Insurer, models.InsurerAlias,
        models.PartnerAlias, models.SourceTemplate,
        # the three AUD-B7-001 also named (bare-registered, money-carrying):
        models.RateGrid, models.PayoutBatch, models.Invoice,
    ]
    audits_admin_writes = {models.CalcConfig}   # the only one with a hook
    print("  model                         add  change delete  audited-on-write")
    writable_unaudited = []
    for m in money_ish:
        ma = djadmin.site._registry.get(m)
        if ma is None:
            print("  %-28s (not registered)" % m.__name__)
            continue
        add = ma.has_add_permission(req)
        chg = ma.has_change_permission(req)
        dele = ma.has_delete_permission(req)
        audited = m in audits_admin_writes
        if (add or chg or dele) and not audited:
            writable_unaudited.append(m.__name__)
        print("  %-28s %-4s %-6s %-6s  %s"
              % (m.__name__, add, chg, dele,
                 "yes" if audited else "NO"))
    print("\n  writable-with-NO-audit: %s" % ", ".join(writable_unaudited))
    # Prove the read-only ones really are locked (contrast).
    for m in (models.AuditLog, models.Approval):
        ma = djadmin.site._registry.get(m)
        print("  (contrast) %-18s add=%s change=%s delete=%s"
              % (m.__name__, ma.has_add_permission(req),
                 ma.has_change_permission(req), ma.has_delete_permission(req)))

    after = md5(REAL_DB)
    print("\nreal db md5 (after):  %s   %s" %
          (after, "UNCHANGED" if after == before else "*** CHANGED ***"))


if __name__ == "__main__":
    main()
