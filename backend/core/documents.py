"""E2 document / object-storage service (SPRINT_E2_PLAN.md).

The pluggable storage SEAM over models.Document - the FIRST layer to persist
real bytes. It stores a frozen artifact (today: the partner payout advice + the
partner MIS, rendered once at generate time), returns it verbatim on load, and
audits every store. It RECORDS bytes + metadata only:

  (a) BLESSED CALC - untouched: this module computes NO money and does NOT
      import engine.py (asserted in tests_documents). It stores already-rendered
      bytes handed to it by the caller.
  (b) EXTERNAL SENDS - none: storing a K-2 internal artifact is NOT dispatching
      it. There is no send path here.
  (c) REAL DATA - every row lands on synthetic/dev data.

STORAGE BACKEND, config-not-code (settings.CONCORD_DOCUMENT_STORAGE, default
DB): the physical location is known ONLY to store()/load(), and RECORDED per row
on Document.storage_backend so a mixed store stays coherent.

  - DB         - bytes live in Document.blob (Postgres bytea / SQLite BLOB).
                 Durable on Render-free, whose disk is ephemeral; the default.
  - FILESYSTEM - bytes live under default_storage at a content-addressed key;
                 blob empty. Local dev / a mounted disk. A future S3 value swaps
                 default_storage via STORAGES with NO change here.

NO SILENT WRONG PAYOUT posture, applied to bytes: an unknown kind, an empty
filename, or empty data is a LOUD ValueError at entry - never a stored blank.
"""
import hashlib

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import transaction

from core import models

# The audited action name (single source; audit.py labels it, the frontend
# auditActionMeta mirrors it).
AUDIT_ACTION = 'document_stored'


def _backend():
    """The configured storage backend (settings.CONCORD_DOCUMENT_STORAGE),
    validated against the single-source vocabulary. Default DB - durable where
    the disk is not (Render-free)."""
    value = getattr(settings, 'CONCORD_DOCUMENT_STORAGE',
                    models.DocumentStorageBackend.DB)
    if value not in models.DocumentStorageBackend.values:
        raise ValueError(
            'Unknown CONCORD_DOCUMENT_STORAGE %r - it must be one of: %s.'
            % (value, ', '.join(models.DocumentStorageBackend.values)))
    return value


def _sha256(data):
    return hashlib.sha256(data).hexdigest()


def _fs_key(digest):
    """A content-addressed default_storage key (identical bytes dedupe to one
    file). The two-char shard keeps any single directory small."""
    return 'documents/%s/%s' % (digest[:2], digest)


def _snapshot(doc):
    """The audited shape of one stored Document (never the bytes themselves -
    the sha256 identifies them)."""
    return {
        'kind': doc.kind,
        'original_filename': doc.original_filename,
        'content_type': doc.content_type,
        'byte_size': doc.byte_size,
        'sha256': doc.sha256,
        'storage_backend': doc.storage_backend,
        'payout_batch': doc.payout_batch_id,
        'partner': doc.partner_id,
    }


@transaction.atomic
def store(kind, filename, content_type, data, *, payout_batch=None,
          partner=None, actor=None, supersede=False):
    """Persist `data` bytes as a frozen Document of `kind` and audit it.

    Validates LOUDLY at entry (unknown kind / empty filename / empty or non-byte
    data -> ValueError) so a blank artifact is never stored. When supersede=True
    and a payout_batch is given, the batch's prior same-kind Documents are
    DELETED first (a re-generate refreshes the artifact, bounding growth); the
    bytes stay frozen once stored (Document.save blocks in-place updates).
    Returns the created Document.
    """
    if kind not in models.DocumentKind.values:
        raise ValueError(
            'Unknown document kind %r - the kinds are: %s.'
            % (kind, ', '.join(models.DocumentKind.values)))
    filename = (filename or '').strip()
    if not filename:
        raise ValueError('A stored document must carry a filename.')
    if not isinstance(data, (bytes, bytearray)):
        raise ValueError('Document data must be bytes, got %s.'
                         % type(data).__name__)
    data = bytes(data)
    if not data:
        raise ValueError(
            'Refusing to store an empty document (%s) - an empty artifact is '
            'never a valid frozen record.' % kind)

    if supersede and payout_batch is not None:
        # Delete the batch's prior same-kind rows (DB rows drop their blob;
        # content-addressed FS files are left - identical content may be shared,
        # and an orphaned blob is harmless).
        payout_batch.documents.filter(kind=kind).delete()

    backend = _backend()
    digest = _sha256(data)
    blob = None
    storage_key = ''
    if backend == models.DocumentStorageBackend.DB:
        blob = data
    else:
        storage_key = _fs_key(digest)
        if not default_storage.exists(storage_key):
            default_storage.save(storage_key, ContentFile(data))

    doc = models.Document.objects.create(
        kind=kind,
        original_filename=filename[:500],
        content_type=content_type,
        byte_size=len(data),
        sha256=digest,
        storage_backend=backend,
        storage_key=storage_key,
        blob=blob,
        payout_batch=payout_batch,
        partner=partner,
        generated_by=actor if getattr(actor, 'pk', None) else None)

    models.AuditLog.objects.create(
        actor=actor if getattr(actor, 'pk', None) else None,
        action=AUDIT_ACTION,
        entity_type='Document', entity_id=str(doc.pk),
        before_values=None, after_values=_snapshot(doc))
    return doc


def load(doc):
    """Return the stored bytes for `doc`, from whichever backend holds them.
    A DB row with no blob or a missing FS object is a LOUD error - a stored
    reference must resolve to real bytes."""
    if doc.storage_backend == models.DocumentStorageBackend.DB:
        if doc.blob is None:
            raise ValueError(
                'Document %s is DB-backed but carries no bytes.' % doc.pk)
        return bytes(doc.blob)
    with default_storage.open(doc.storage_key, 'rb') as fh:
        return fh.read()


def latest_for_batch(batch, kind):
    """The batch's current stored Document of `kind` (newest wins), or None."""
    if batch is None:
        return None
    return batch.documents.filter(kind=kind).order_by('-id').first()
