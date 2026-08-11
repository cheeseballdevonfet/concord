"""AUD-E2-001 / AUD-B7-001: the Django admin back-door is VIEW-ONLY for
money/state models.

The audit enumerated 14 models add/change/delete-able via /admin/ with no
audit row and no app-role gate - the CommissionRecord money row, PayoutBatch
/ Invoice totals, Partner tds_basis/gst_registered, ReconciliationItem
hold_state (a hold release bypassing the release gate), the legacy RateGrid,
Policy, and the ingestion/recon/master tables. Every one of those has a
gated, audited app-service write path; admin is an inspection tool (its own
module docstring). These tests pin the lockdown: a SUPERUSER may still view,
but add/change/delete are denied on every locked model.

Deliberate exceptions, each pinned below so a future change is a conscious
decision, not drift:
  - CalcConfig stays writable: its admin writes ARE audited (save_model /
    delete_model append AuditLog rows) - the sprint brief keeps it.
  - User stays writable: UserAdmin is the emergency-bootstrap path; whether
    to restrict role/password editing is Tanish's recorded open call
    (sprint brief, Slice 4 'decide first').

No seam touched: permission overrides only, synthetic fixtures, no engine
import.
"""
from django.contrib import admin as django_admin
from django.test import RequestFactory, TestCase

from core import models
from core.tests_recon import (make_calc_record, make_insurer, make_partner,
                              make_policy)

# The lockdown set: every audit-enumerated writable model whose writes
# belong to a gated app service (all of AUD-E2-001's 14 minus User and the
# audited CalcConfig).
LOCKED_MODELS = (
    models.CommissionRecord,
    models.PayoutBatch,
    models.Invoice,
    models.Partner,
    models.Policy,
    models.RateGrid,
    models.ReconciliationItem,
    models.ReconciliationRun,
    models.IngestionBatch,
    models.Insurer,
    models.InsurerAlias,
    models.PartnerAlias,
    models.SourceTemplate,
)


class AdminLockdownTests(TestCase):
    def setUp(self):
        self.superuser = models.User.objects.create_superuser(
            'root', 'root@example.com', 'x')
        self.request = RequestFactory().get('/admin/')
        self.request.user = self.superuser

    def _admin_for(self, model):
        self.assertIn(model, django_admin.site._registry,
                      '%s is not registered in admin' % model.__name__)
        return django_admin.site._registry[model]

    def test_locked_models_deny_add_change_delete_even_to_superuser(self):
        for model in LOCKED_MODELS:
            model_admin = self._admin_for(model)
            self.assertFalse(
                model_admin.has_add_permission(self.request),
                '%s: admin add must be denied' % model.__name__)
            self.assertFalse(
                model_admin.has_change_permission(self.request),
                '%s: admin change must be denied' % model.__name__)
            self.assertFalse(
                model_admin.has_delete_permission(self.request),
                '%s: admin delete must be denied' % model.__name__)

    def test_locked_models_remain_viewable(self):
        # Inspection stays: view permission holds for the superuser, so the
        # changelist and read-only detail pages still render.
        for model in LOCKED_MODELS:
            model_admin = self._admin_for(model)
            self.assertTrue(
                model_admin.has_view_permission(self.request),
                '%s: admin view must remain' % model.__name__)

    def test_calc_config_admin_stays_writable(self):
        # The AUDITED exception: CalcConfigAdmin.save_model/delete_model
        # append AuditLog rows, so its admin write path is not a silent one.
        model_admin = self._admin_for(models.CalcConfig)
        self.assertTrue(model_admin.has_change_permission(self.request))
        self.assertTrue(model_admin.has_add_permission(self.request))

    def test_user_admin_left_writable_pending_decision(self):
        # DELIBERATE (sprint brief Slice 4): UserAdmin is the emergency
        # bootstrap path; restricting it is Tanish's open call. This pin
        # makes the current posture visible - flipping it must be a
        # recorded decision, not drift.
        model_admin = self._admin_for(models.User)
        self.assertTrue(model_admin.has_change_permission(self.request))

    def test_commission_record_change_post_denied_functionally(self):
        # The end-to-end proof: a logged-in SUPERUSER POSTing to the admin
        # change view of a money row gets 403, and the row is unchanged.
        ins = make_insurer()
        partner = make_partner()
        pol = make_policy(partner, ins)
        rec = make_calc_record(pol, net_payable='1960.00')
        self.client.force_login(self.superuser)
        url = '/admin/core/commissionrecord/%d/change/' % rec.pk
        resp = self.client.post(url, {'net_payable': '1.00'})
        self.assertEqual(resp.status_code, 403)
        rec.refresh_from_db()
        self.assertEqual(str(rec.net_payable), '1960.00')

    def test_payout_batch_and_invoice_add_post_denied_functionally(self):
        self.client.force_login(self.superuser)
        for path in ('/admin/core/payoutbatch/add/',
                     '/admin/core/invoice/add/'):
            resp = self.client.post(path, {})
            self.assertEqual(resp.status_code, 403, path)
        self.assertEqual(models.PayoutBatch.objects.count(), 0)
        self.assertEqual(models.Invoice.objects.count(), 0)
