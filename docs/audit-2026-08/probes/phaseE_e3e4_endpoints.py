"""Phase E probes E3 (RBAC enforcement) + E4 (approvals / zero-signature).

Audit phase E of docs/SPRINT_SYSTEM_AUDIT_PLAN.md. Exercises the REAL view
classes through APIRequestFactory + force_authenticate (no session row, no
last_login write - the phase-D convention), on a byte-COPY of db.sqlite3, so
every write lands on the throwaway and the real db md5 is proven unchanged.

E3 - RBAC (the plan's 'try each write endpoint unauthenticated and as a
VIEWER; confirm nothing is written'): a representative role-gated write is
attempted as VIEWER and as anon (expect 403/401, nothing written); the three
census-flagged un-role-gated writes are attempted as VIEWER (expect they DO
write - the finding is that they are open).

E4 - approvals: (a) generate a batch whose payable members carry ZERO
signatures and confirm it SUCCEEDS today (REQUIRE_APPROVAL_TO_GENERATE=False,
warn-and-record); (b) an EDIT money override to a NEGATIVE net_payable and
confirm it PERSISTS (no sign/range/consistency guard on the override figure);
(c) the same-actor guard fires on APPROVE (confirm it is enforced).

Usage:
  .venv\\Scripts\\python docs/audit-2026-08/probes/phaseE_e3e4_endpoints.py [scratch_dir]
"""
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
        Path(os.environ.get("TEMP", ".")) / "phaseE_e3e4"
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

    from django.contrib.auth import get_user_model
    from rest_framework.test import APIRequestFactory, force_authenticate
    from core import approvals, invoices, models, notifications, views

    User = get_user_model()
    rf = APIRequestFactory()

    def a_user(role):
        return (User.objects.filter(role=role, is_active=True).first()
                or User.objects.filter(role=role).first())

    viewer = a_user(models.Role.VIEWER)
    finance = a_user(models.Role.FINANCE)
    admin = a_user(models.Role.ADMIN)
    print("viewer=%s finance=%s admin=%s"
          % (getattr(viewer, "username", None),
             getattr(finance, "username", None),
             getattr(admin, "username", None)))

    def call(view_cls, method, path, user, data=None, **urlkw):
        req = getattr(rf, method)(path, data=data, format="json")
        if user is not None:
            force_authenticate(req, user=user)
        return view_cls.as_view()(req, **urlkw)

    print("\n" + "=" * 72)
    print("E3  RBAC ENFORCEMENT - role-gated write refused; flagged writes open")
    print("=" * 72)
    n_records = models.CommissionRecord.objects.count()
    # (a) calc-run POST as VIEWER + anon -> 403/401, nothing computed.
    for label, u in (("VIEWER", viewer), ("anon", None)):
        resp = call(views.PayoutRunView, "post", "/api/payouts/run/", u,
                    data={"cycle": "2026-07-01"})
        print("  POST /api/payouts/run/ as %-6s -> HTTP %s" %
              (label, resp.status_code))
    # (b) invoices generate as VIEWER -> 403.
    part = (models.Partner.objects.filter(
        policies__commission_record__isnull=False).distinct().first()
        or models.Partner.objects.first())
    resp = call(views.InvoiceGenerateView, "post",
                "/api/invoices/partner/%s/generate/" % part.pk, viewer,
                partner_id=part.pk, data={"cycle": "2026-07-01"})
    print("  POST /api/invoices/partner/<id>/generate/ as VIEWER -> HTTP %s"
          % resp.status_code)
    print("  CommissionRecord count unchanged by the refusals: %s -> %s"
          % (n_records, models.CommissionRecord.objects.count()))

    # (c) the flagged un-role-gated writes, as VIEWER.
    unread_before = models.Notification.objects.filter(
        read_at__isnull=True).count()
    resp = call(views.NotificationReadAllView, "post",
                "/api/notifications/read-all/", viewer, data={})
    unread_after = models.Notification.objects.filter(
        read_at__isnull=True).count()
    print("  POST /api/notifications/read-all/ as VIEWER -> HTTP %s; unread "
          "%s -> %s (GLOBAL clear, no role gate)"
          % (resp.status_code, unread_before, unread_after))

    vb_before = models.VendorSyncBatch.objects.count()
    resp = call(views.VendorSyncImportView, "post",
                "/api/vendors/sync/import/", viewer,
                data={"response": []})
    vb_after = models.VendorSyncBatch.objects.count()
    print("  POST /api/vendors/sync/import/ as VIEWER -> HTTP %s; "
          "VendorSyncBatch %s -> %s (staged, no role gate)"
          % (resp.status_code, vb_before, vb_after))

    print("\n" + "=" * 72)
    print("E4  APPROVALS - zero-signature generate + unguarded EDIT override")
    print("=" * 72)
    # (a) a partner with payable-but-unapproved members: generate succeeds.
    from core import payouts
    cyc = None
    for c in (models.IngestionBatch.objects
              .values_list("cycle_month", flat=True).distinct()):
        if c is not None:
            recs = models.CommissionRecord.objects.filter(
                policy__ingestion_batch__cycle_month=c,
                status=models.CommissionStatus.CALCULATED)
            if recs.exists():
                cyc = c
                break
    print("  populated cycle with CALCULATED records: %s" % cyc)
    if cyc is not None and finance is not None:
        # A partner whose payable members are CALCULATED but NOT yet APPROVED
        # (mid-chain or unsent) - i.e. zero COMPLETED signatures. _unapproved
        # is status != APPROVED, so a mid-chain CALCULATED counts.
        pid = None
        for p in models.Partner.objects.all():
            recs = list(models.CommissionRecord.objects.filter(
                policy__partner_id=p.pk,
                policy__ingestion_batch__cycle_month=cyc,
                status=models.CommissionStatus.CALCULATED))
            if recs and not any(
                    r.status == models.CommissionStatus.APPROVED for r in recs):
                pid = p.pk
                break
        n_unsigned = models.CommissionRecord.objects.filter(
            policy__partner_id=pid, policy__ingestion_batch__cycle_month=cyc,
            status=models.CommissionStatus.CALCULATED).count()
        print("  partner %s: %s payable CALCULATED record(s), NONE APPROVED; "
              "generating as finance..." % (pid, n_unsigned))
        try:
            detail = invoices.generate_batch(cyc, pid, actor=finance)
            ua = detail.get("unapproved", {})
            print("  generate_batch -> batch_id=%s status=%s; unapproved "
                  "members=%s of %s (%s)"
                  % (detail.get("batch_id"), detail.get("status"),
                     ua.get("count"), ua.get("total"), ua.get("policy_nos")))
            print("  => a batch with ZERO completed signatures GENERATED "
                  "(REQUIRE_APPROVAL_TO_GENERATE=False); the marker+audit "
                  "record the gap, generation is not refused")
            bid = detail.get("batch_id")
            al = models.AuditLog.objects.filter(
                action="payout_batch_generated",
                entity_id=str(bid)).order_by("-id").first()
            if al:
                print("  audit row after_values.unapproved_members=%s "
                      "policy_nos=%s"
                      % (al.after_values.get("unapproved_members"),
                         al.after_values.get("unapproved_policy_nos")))
        except Exception as exc:
            print("  generate_batch raised: %s: %s"
                  % (type(exc).__name__, str(exc)[:160]))

    # (b) EDIT money override to a NEGATIVE net_payable persists. Any
    # in-chain CALCULATED record works (admin can EDIT at any step).
    if admin is not None:
        rec2 = (models.CommissionRecord.objects
                .filter(status=models.CommissionStatus.CALCULATED)
                .exclude(current_step="")
                .select_related("policy").first())
        if rec2 is not None:
            before_net = rec2.net_payable
            try:
                r, appr = approvals.decide(
                    rec2, admin, approvals.ApprovalDecision.EDIT,
                    comment="probe: forcing a negative net for the audit",
                    edits={"net_payable": "-99999.00"})
                r.refresh_from_db()
                print("  EDIT net_payable %s -> %s (status=%s): a NEGATIVE "
                      "override PERSISTS - no sign/range guard on the figure"
                      % (before_net, r.net_payable, r.status))
                # also try an absurd gross with a consistent-looking chain
                r2, _ = approvals.decide(
                    rec2, admin, approvals.ApprovalDecision.EDIT,
                    comment="probe: gross set to a typo magnitude",
                    edits={"gross_referral": "99999999.99"})
                r2.refresh_from_db()
                print("  EDIT gross_referral -> %s persists too (only the "
                      "money-shape non-null check runs, no value sanity)"
                      % r2.gross_referral)
            except Exception as exc:
                print("  EDIT raised: %s: %s"
                      % (type(exc).__name__, str(exc)[:120]))
        else:
            print("  (no in-chain CALCULATED record to EDIT)")

    # (c) same-actor guard on APPROVE (confirm enforced). Use one in-chain
    # record and the SAME admin across two consecutive steps.
    rec4 = (models.CommissionRecord.objects
            .filter(status=models.CommissionStatus.CALCULATED)
            .exclude(current_step="").exclude(
                pk=getattr(locals().get("rec2"), "pk", 0))
            .select_related("policy").first())
    if rec4 is not None and admin is not None:
        step0 = rec4.current_step
        approvals.decide(rec4, admin, approvals.ApprovalDecision.APPROVE)
        rec4.refresh_from_db()
        step1 = rec4.current_step
        print("  same-actor: admin APPROVED step %s -> now at step %s"
              % (step0, step1))
        try:
            approvals.decide(rec4, admin, approvals.ApprovalDecision.APPROVE)
            print("  same-actor 2nd APPROVE by SAME admin -> ALLOWED "
                  "(GUARD FAILED)")
        except Exception as exc:
            print("  same-actor 2nd APPROVE by SAME admin -> REFUSED (guard "
                  "enforced): %s" % str(exc)[:80])

    after = md5(REAL_DB)
    print("\nreal db md5 (after):  %s   %s" %
          (after, "UNCHANGED" if after == before else "*** CHANGED ***"))


if __name__ == "__main__":
    main()
