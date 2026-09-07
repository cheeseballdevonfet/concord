"""E2 document / object-storage tests (SPRINT_E2_PLAN.md). Runs in the preship
gate.

Proves the first durable byte store:
  - the document_bytes_locatable CheckConstraint (a DB row must carry its blob;
    a FILESYSTEM/S3 row a non-empty storage_key) - RED -> GREEN;
  - a stored Document is WRITE-ONCE (in-place update raises);
  - documents.store roundtrips under BOTH backends (DB blob + FILESYSTEM
    default_storage) - PROVING the seam is pluggable - and LOUDLY refuses an
    unknown kind / empty filename / empty or non-byte data (NO SILENT WRONG
    PAYOUT, for bytes);
  - every store writes a document_stored AuditLog row carrying the sha256 + size
    (the content hash the parse-and-discard uploads never captured);
  - invoices.generate_batch persists the payout advice + partner MIS as frozen
    artifacts, points mis_file_ref / doc_ref at them, and a re-generate
    SUPERSEDES (exactly two current docs per batch);
  - the export endpoint serves the FROZEN stored copy for a generated batch (no
    snapshot-vs-live re-derivation) and keeps the on-hold-partner LOUD 400;
  - the service imports no engine.py (seam (a) untouched).

Fixtures are SYNTHETIC; no client data and no blessed figure is recomputed.
"""
import hashlib
import io
import tempfile

import openpyxl
from django.db import IntegrityError, transaction
from unittest import mock

from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from core import documents, invoices, invoices_export, models
from core.tests_invoices import JUL, InvoicesTestBase


from core.tests_seam_imports import assert_no_engine_import


def _fs_storages(location):
    """A STORAGES override pointing the default backend at `location` (so
    overriding it resets default_storage - a bare MEDIA_ROOT override would not
    rebuild the cached storage)."""
    return {
        'default': {
            'BACKEND': 'django.core.files.storage.FileSystemStorage',
            'OPTIONS': {'location': location},
        },
        'staticfiles': {
            'BACKEND': 'whitenoise.storage.CompressedStaticFilesStorage',
        },
    }


def _valid_kwargs(**over):
    base = dict(
        kind=models.DocumentKind.PARTNER_MIS,
        original_filename='f.xlsx',
        content_type='application/octet-stream',
        byte_size=5,
        sha256='0' * 64,
        storage_backend=models.DocumentStorageBackend.DB,
        storage_key='',
        blob=b'hello')
    base.update(over)
    return base


# ---------------------------------------------------------------------------
# Constraint (RED -> GREEN) + write-once
# ---------------------------------------------------------------------------

class DocumentConstraintTests(TestCase):
    def test_db_row_requires_a_blob(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                models.Document.objects.create(**_valid_kwargs(blob=None))

    def test_filesystem_row_requires_a_storage_key(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                models.Document.objects.create(**_valid_kwargs(
                    storage_backend=models.DocumentStorageBackend.FILESYSTEM,
                    blob=None, storage_key=''))

    def test_valid_db_row_inserts(self):
        doc = models.Document.objects.create(**_valid_kwargs())
        self.assertIsNotNone(doc.pk)

    def test_valid_filesystem_row_inserts(self):
        doc = models.Document.objects.create(**_valid_kwargs(
            storage_backend=models.DocumentStorageBackend.FILESYSTEM,
            blob=None, storage_key='documents/ab/abc'))
        self.assertIsNotNone(doc.pk)

    def test_document_is_write_once(self):
        doc = models.Document.objects.create(**_valid_kwargs())
        doc.original_filename = 'changed.xlsx'
        with self.assertRaises(TypeError):
            doc.save()


# ---------------------------------------------------------------------------
# Service: store / load under both backends + LOUD guards
# ---------------------------------------------------------------------------

class DocumentServiceTests(TestCase):
    def setUp(self):
        self.user = models.User.objects.create_user(
            'fin', password='x', role=models.Role.FINANCE)

    def test_db_backend_roundtrip_and_audit(self):
        data = b'a frozen xlsx payload'
        doc = documents.store(
            models.DocumentKind.PARTNER_MIS, 'mis.xlsx', 'application/x', data,
            actor=self.user)
        self.assertEqual(doc.storage_backend, models.DocumentStorageBackend.DB)
        self.assertEqual(doc.byte_size, len(data))
        self.assertEqual(doc.sha256, hashlib.sha256(data).hexdigest())
        self.assertEqual(documents.load(doc), data)
        row = models.AuditLog.objects.get(action='document_stored',
                                          entity_id=str(doc.pk))
        self.assertEqual(row.actor, self.user)
        self.assertEqual(row.entity_type, 'Document')
        self.assertEqual(row.after_values['sha256'], doc.sha256)
        self.assertEqual(row.after_values['byte_size'], len(data))

    def test_filesystem_backend_roundtrip(self):
        data = b'bytes-on-disk'
        with tempfile.TemporaryDirectory() as tmp:
            with override_settings(
                    CONCORD_DOCUMENT_STORAGE='FILESYSTEM',
                    STORAGES=_fs_storages(tmp)):
                doc = documents.store(
                    models.DocumentKind.PAYOUT_ADVICE, 'advice.xlsx',
                    'application/x', data, actor=self.user)
                self.assertEqual(doc.storage_backend,
                                 models.DocumentStorageBackend.FILESYSTEM)
                self.assertTrue(doc.storage_key)
                self.assertIsNone(doc.blob)
                self.assertEqual(documents.load(doc), data)

    def test_unknown_backend_is_loud(self):
        with override_settings(CONCORD_DOCUMENT_STORAGE='NOPE'):
            with self.assertRaises(ValueError):
                documents.store(models.DocumentKind.PARTNER_MIS, 'f', 'ct',
                                b'x')

    def test_unknown_kind_is_loud(self):
        with self.assertRaises(ValueError):
            documents.store('NOT_A_KIND', 'f.xlsx', 'ct', b'x')

    def test_empty_filename_is_loud(self):
        with self.assertRaises(ValueError):
            documents.store(models.DocumentKind.PARTNER_MIS, '  ', 'ct', b'x')

    def test_empty_data_is_loud(self):
        with self.assertRaises(ValueError):
            documents.store(models.DocumentKind.PARTNER_MIS, 'f.xlsx', 'ct',
                            b'')

    def test_non_byte_data_is_loud(self):
        with self.assertRaises(ValueError):
            documents.store(models.DocumentKind.PARTNER_MIS, 'f.xlsx', 'ct',
                            'a string')


# ---------------------------------------------------------------------------
# Integration: generate_batch persists + supersedes the two frozen documents
# ---------------------------------------------------------------------------

class DocumentGenerateTests(InvoicesTestBase):
    def setUp(self):
        super().setUp()
        self.user = models.User.objects.create_user(
            'fin', password='x', role=models.Role.FINANCE)

    def test_generate_persists_two_documents_with_real_refs(self):
        invoices.generate_batch(JUL, self.org.id, actor=self.user)
        batch = models.PayoutBatch.objects.get(month=JUL, partner=self.org,
                                               run_no=1)
        docs = {d.kind: d for d in batch.documents.all()}
        self.assertEqual(set(docs), {models.DocumentKind.PARTNER_MIS,
                                     models.DocumentKind.PAYOUT_ADVICE})
        # The reserved refs now point at the real stored docs (no fake path).
        mis_doc = docs[models.DocumentKind.PARTNER_MIS]
        advice_doc = docs[models.DocumentKind.PAYOUT_ADVICE]
        self.assertEqual(batch.mis_file_ref, 'doc:%d' % mis_doc.pk)
        invoice = batch.invoices.get(party=models.InvoiceParty.PARTNER)
        self.assertEqual(invoice.doc_ref, 'doc:%d' % advice_doc.pk)
        # The stored bytes are a real, openable xlsx.
        wb = openpyxl.load_workbook(io.BytesIO(documents.load(mis_doc)))
        self.assertGreater(wb.active.max_row, 1)

    def test_regenerate_supersedes_prior_documents(self):
        invoices.generate_batch(JUL, self.org.id, actor=self.user)
        batch = models.PayoutBatch.objects.get(month=JUL, partner=self.org,
                                               run_no=1)
        first_ids = set(batch.documents.values_list('id', flat=True))
        invoices.generate_batch(JUL, self.org.id, actor=self.user)
        # Exactly two CURRENT docs (the prior pair superseded, not accumulated).
        self.assertEqual(batch.documents.count(), 2)
        self.assertFalse(
            first_ids & set(batch.documents.values_list('id', flat=True)))

    def test_generate_writes_document_stored_audit_rows(self):
        invoices.generate_batch(JUL, self.org.id, actor=self.user)
        self.assertEqual(
            models.AuditLog.objects.filter(action='document_stored').count(), 2)


# ---------------------------------------------------------------------------
# Serve: the export endpoint returns the FROZEN stored copy
# ---------------------------------------------------------------------------

class DocumentServeTests(InvoicesTestBase):
    def setUp(self):
        super().setUp()
        self.finance = models.User.objects.create_user(
            'fin', password='x', role=models.Role.FINANCE)
        self.api = APIClient()
        self.api.force_authenticate(self.finance)

    def _url(self, partner_id, slug):
        return ('/api/invoices/partner/%d/%s/export/?cycle=2026-07'
                % (partner_id, slug))

    def _lose_the_frozen_copy(self, slug='mis'):
        """Generate, then delete the stored Document - the state the four
        pre-E2 seed batches are already in, and the state any real batch
        lands in after a document loss or a storage-backend change."""
        invoices.generate_batch(JUL, self.org.id, actor=self.finance)
        batch = models.PayoutBatch.objects.get(
            partner=self.org, month=JUL)
        models.Document.objects.filter(payout_batch=batch).delete()
        return batch

    def test_a_built_batch_with_no_frozen_copy_refuses_instead_of_rederiving(
            self):
        """AUD-D1-006, s107 follow-on 48. E2 promises a generated batch's
        download is the bytes frozen at generate time. Before this, a built
        batch whose Document row was gone took the SAME branch as a batch
        that was never generated - the endpoint quietly served a live
        re-derivation off today's records, with nothing on the file or in
        the response saying which one the downloader got. That is the
        snapshot-vs-live drift E2 exists to make impossible, made
        invisible."""
        batch = self._lose_the_frozen_copy()
        self.assertEqual(batch.status, models.PayoutBatchStatus.GENERATED)
        self.assertIsNone(invoices.stored_document(JUL, self.org.id, 'mis'))

        resp = self.api.get(self._url(self.org.id, 'mis'))

        self.assertEqual(resp.status_code, 409)
        detail = resp.data['detail']
        self.assertIn('frozen copy', detail.lower())
        self.assertIn('MISSING', detail)
        self.assertIn(str(batch.pk), detail)
        # FM-13: the way out named must EXIST from this state. Nothing has
        # been acted on, so a re-generate is legitimate here...
        self.assertIsNone(invoices.regenerate_block(batch))
        self.assertIn('Re-generate', detail)
        # ...and it works, which is what makes the refusal actionable.
        invoices.generate_batch(JUL, self.org.id, actor=self.finance)
        self.assertIsNotNone(
            invoices.stored_document(JUL, self.org.id, 'mis'))
        self.assertEqual(
            self.api.get(self._url(self.org.id, 'mis')).status_code, 200)

    def test_the_advice_download_refuses_on_its_own_missing_copy(self):
        batch = self._lose_the_frozen_copy()
        resp = self.api.get(self._url(self.org.id, 'invoice'))
        self.assertEqual(resp.status_code, 409)
        self.assertIn('payout advice', resp.data['detail'])
        self.assertIn(str(batch.pk), resp.data['detail'])

    def test_a_staged_batch_is_told_to_withdraw_first(self):
        """The way out differs by state, and a refusal that names an act
        the server would itself refuse is a dead end (FM-13). A STAGED
        batch cannot be re-generated - regenerate_block says so - so the
        sentence names the withdraw that does exist."""
        batch = self._lose_the_frozen_copy()
        batch.status = models.PayoutBatchStatus.STAGED
        batch.save(update_fields=['status'])

        resp = self.api.get(self._url(self.org.id, 'mis'))
        self.assertEqual(resp.status_code, 409)
        detail = resp.data['detail']
        self.assertIsNotNone(invoices.regenerate_block(batch),
                             'a staged batch must not be re-generatable, or '
                             'this branch is naming the wrong way out')
        self.assertIn('Withdraw', detail)
        self.assertNotIn('Re-generate the batch', detail)

    def test_a_sent_batch_is_told_the_truth_instead_of_a_button(self):
        """SENT / PAID has NO platform route back - batch_acted_on makes
        regenerate_block refuse by design, because re-footing money that has
        left the building is worse than a missing file. The refusal says the
        copy must be restored rather than offering an act that would be
        refused."""
        batch = self._lose_the_frozen_copy()
        batch.status = models.PayoutBatchStatus.SENT
        batch.save(update_fields=['status'])

        detail = self.api.get(self._url(self.org.id, 'mis')).data['detail']
        self.assertIsNotNone(invoices.regenerate_block(batch))
        self.assertIn('RESTORED', detail.upper())
        self.assertNotIn('Re-generate the batch', detail)
        self.assertNotIn('Withdraw', detail)

    def test_an_ungenerated_batch_still_re_derives_live(self):
        """The branch must fire ONLY on the lost-copy case. A partner with
        no batch at all is the ordinary preview and keeps working - a
        refusal here would break the screen it is meant to protect."""
        self.assertFalse(models.PayoutBatch.objects.filter(
            partner=self.org, month=JUL).exists())
        self.assertIsNone(invoices.frozen_copy_missing_reason(
            JUL, self.org.id, 'mis'))
        self.assertEqual(
            self.api.get(self._url(self.org.id, 'mis')).status_code, 200)

    def test_the_dev_seeder_re_freezes_a_built_batch_that_lost_its_copies(
            self):
        """AUD-D1-011's second half: "backfill/regenerate the four seed
        batches". generate_batch has frozen both documents since E2, so the
        seeder was not still MAKING this state - the four rows the audit
        found are pre-E2 history in an existing dev database. The repair
        therefore lives in the command that owns those rows."""
        from core.management.commands.seed_dev_data import Command
        batch = self._lose_the_frozen_copy()

        note = Command()._repair_frozen_documents()

        self.assertIn('re-frozen', note)
        self.assertIsNotNone(
            invoices.stored_document(JUL, self.org.id, 'mis'))
        self.assertIsNotNone(
            invoices.stored_document(JUL, self.org.id, 'invoice'))
        self.assertEqual(
            self.api.get(self._url(self.org.id, 'mis')).status_code, 200)

    def test_the_dev_seeder_refuses_to_re_foot_a_batch_that_was_acted_on(
            self):
        """The repair must not become a back door around the thing the
        refusal protects: a batch that has left the building is COUNTED and
        left alone, never re-generated to recover a file."""
        from core.management.commands.seed_dev_data import Command
        batch = self._lose_the_frozen_copy()
        batch.status = models.PayoutBatchStatus.SENT
        batch.save(update_fields=['status'])

        note = Command()._repair_frozen_documents()

        self.assertIn('cannot be re-generated', note)
        self.assertIn('RESTORED', note)
        self.assertIsNone(invoices.stored_document(JUL, self.org.id, 'mis'))
        batch.refresh_from_db()
        self.assertEqual(batch.status, models.PayoutBatchStatus.SENT)

    def test_generated_batch_serves_the_stored_bytes(self):
        invoices.generate_batch(JUL, self.org.id, actor=self.finance)
        stored = invoices.stored_document(JUL, self.org.id, 'mis')
        # Inject a SENTINEL into the stored blob (via .update, bypassing the
        # write-once save) so the served bytes can ONLY match if the view read
        # the STORED copy - a live re-derivation would never produce it. (Two
        # openpyxl saves in the same second are byte-identical, so asserting
        # resp == documents.load(stored) alone would NOT catch a regression that
        # dropped the stored-doc branch and re-derived live.)
        sentinel = b'FROZEN-STORED-SENTINEL-not-a-live-rederivation'
        models.Document.objects.filter(pk=stored.pk).update(
            blob=sentinel, byte_size=len(sentinel),
            sha256=hashlib.sha256(sentinel).hexdigest())
        resp = self.api.get(self._url(self.org.id, 'mis'))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.content, sentinel)
        self.assertIn(stored.original_filename, resp['Content-Disposition'])
        # And the sentinel is provably NOT what a live re-derivation produces.
        live = invoices_export.build_partner_mis_xlsx(
            invoices.partner_mis_document(JUL, self.org.id))
        buf = io.BytesIO()
        live.save(buf)
        self.assertNotEqual(resp.content, buf.getvalue())

    def test_advice_endpoint_serves_stored_copy(self):
        invoices.generate_batch(JUL, self.org.id, actor=self.finance)
        stored = invoices.stored_document(JUL, self.org.id, 'invoice')
        resp = self.api.get(self._url(self.org.id, 'invoice'))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.content, documents.load(stored))

    def test_ungenerated_partner_re_derives_then_holds_on_empty(self):
        # An on-hold partner has no stored copy AND no payable policy: the live
        # re-derivation is a LOUD 400, never an empty fabricated file.
        resp = self.api.get(self._url(self.held_only.id, 'mis'))
        self.assertEqual(resp.status_code, 400)

    def test_ungenerated_payable_partner_still_exports_live(self):
        # A payable partner with no batch yet has no stored copy: the export
        # falls back to a live re-derivation (200), so the screen works before
        # a generate.
        self.assertIsNone(invoices.stored_document(JUL, self.ind.id, 'mis'))
        resp = self.api.get(self._url(self.ind.id, 'mis'))
        self.assertEqual(resp.status_code, 200)


# ---------------------------------------------------------------------------
# Wiring: seam (a) - the store never imports engine.py
# ---------------------------------------------------------------------------

class DocumentWiringTests(TestCase):
    def test_service_does_not_import_engine(self):
        # RECALIBRATED s107 follow-on 48 (AUD-A2-003 / AUD-A2-006).
        # This body used to be `assertNotIn('engine', vars(...))`, which
        # by Python import semantics catches ONLY the `from core import
        # engine` spelling - `from core.engine import X`, `import
        # core.engine`, an `as` alias and any function-local import all
        # load engine.py and left it green. NO ASSERTION WAS DROPPED: the
        # count fell because both moved into assert_no_engine_import,
        # which makes the SAME name-binding assertion AND an AST walk over
        # every import statement at any depth. The helper's own behaviour
        # - that it catches all five spellings, flags calc_runs (which
        # imports the engine by design), and does not fire on innocent
        # imports - is pinned in tests_seam_imports.
        assert_no_engine_import(self, documents)


# RECALIBRATED s107 follow-on 12 (RECONGATE-1): the reconcile-before-
# generate gate is ON by default now (REQUIRE_RECONCILED_TO_GENERATE
# flipped True the day the first real reconciliation ran, D-20-measured).
# This module predates the gate and tests the document layer,
# not the gate; its fixtures never reconcile, so the module keeps the
# pre-flip default. The gate itself is tested UNMOCKED in
# tests_recon_scope (default-on pin, uncovered-refusal and
# covered-generate paths) - this patch narrows nothing there.
_RECON_GATE_OFF = mock.patch.object(
    invoices, 'REQUIRE_RECONCILED_TO_GENERATE', False)


def setUpModule():
    _RECON_GATE_OFF.start()


def tearDownModule():
    _RECON_GATE_OFF.stop()
