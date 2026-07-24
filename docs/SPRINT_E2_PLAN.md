# SPRINT E2 - Document / object-storage substrate (executor brief)

> Scope + design authority for the E2 sprint. Written session 54 off the
> `e2-document-storage-scout` map (six-facet first-hand survey) + Tanish's two
> scope answers. Backend-only substrate: NO screen of its own (screens arrive
> with E3/E4), so the Mockup-Spec-Protocol does NOT gate it. Crosses NO seam:
> engine.py untouched (a), nothing dispatched (b), synthetic/dev data only (c).

## 1. Why / the gap (verified first-hand)

Today the platform persists ZERO document bytes:

- No `FileField` anywhere; `STORAGES['default']` is stock `FileSystemStorage`
  wired to nothing; no `MEDIA_ROOT`; no object-storage library.
- The 3 upload endpoints (ingestion Excel / recon MIS / vendor JSON) parse
  in-memory and DISCARD the bytes - only `original_filename` survives.
- The 4 export endpoints (payout advice / partner MIS / 6 reports / audit CSV)
  REGENERATE on every request and stream straight to the browser; nothing is
  stored or re-served. The payout advice + MIS RE-DERIVE from live scope each
  time (drift masked only by static seed data - the U-10 "snapshot-vs-live"
  follow-up).
- Two placeholder columns already reserved for E2 hold fake path strings that
  point at nothing: `PayoutBatch.mis_file_ref` ("Document-store reference of
  the generated partner MIS") = `mis/<cycle>/<id>.xlsx`; `Invoice.doc_ref` =
  `invoice/<cycle>/<id>.pdf` (a PHANTOM `.pdf` - no PDF library exists; every
  real artifact is xlsx).

PROPOSAL.md mandates a "Document Store (uploads . MIS . PDFs)" on S3-compatible
object storage with encryption-at-rest, as the shared substrate E3 (partner
invoice upload + reconcile) and E4 (partner portal + KYC vault) build on.

## 2. Scope (Tanish's answers, session 54)

**IN** - "Substrate + make the two dead refs real":

1. A first-class `Document` model (the first durable byte store) + single-source
   `DocumentKind` / `DocumentStorageBackend` TextChoices in models.py.
2. A pluggable storage SEAM (`core/documents.py`) chosen by env: local dev =
   filesystem; Render-free = bytes in Postgres (`blob` bytea); a future paid
   prod = an S3-compatible backend by one env change - config-not-code.
3. Persist the payout advice + partner MIS AT GENERATE-TIME (frozen bytes +
   sha256), point the existing `mis_file_ref` / `doc_ref` at the real stored
   docs, and SERVE THE STORED COPY on re-download (freezes the artifact; kills
   the snapshot-vs-live drift). Correct the phantom `.pdf` contract to the xlsx
   actually produced.
4. Audit every store as `document_stored` (kind + filename + sha256 + size) -
   closes the "can name the file but not prove its bytes" gap - propagated
   full-chain to the audit screen.

**OUT** (explicitly deferred - separate later epics that build ON E2):

- E3 partner-raised invoice UPLOAD + reconcile (a new inbound upload endpoint,
  a partner-invoice model, engine-free reconcile vs the computed net).
- E4 partner portal + KYC vault + PER-PARTNER access scoping (a non-staff
  authorization axis the current staff-only Role gates do not model).
- Retaining the 3 INBOUND uploads' raw bytes for provenance (a clean follow-up;
  not needed to make the two outbound refs real).
- Encryption-at-rest mechanism + retention/backup policy (owed to Open Q9 /
  finance; the store is built retention-policy-configurable, default retain).
- Any new documents API endpoint or screen (no role gate added this sprint,
  because there is no new enforcement point - avoid false surface).
- Freezing the JSON document PREVIEW payload. This sprint freezes the
  downloadable .xlsx EXPORT (+ the drawer net card + batch total already read
  the frozen snapshot); the InvoiceDocumentView JSON preview still re-derives
  LIVE, so after a post-generate scope change the preview could show a figure
  the frozen file does not. Display-only (no wrong money moves; the frozen
  snapshot is the record of truth) and it does not bite on the static synthetic
  scope. The full preview-freeze needs a stored-payload representation and folds
  into E3 (partner portal, where partners view these) - it extends the U-10
  snapshot-vs-live follow-up. Marked in code at InvoiceDocumentView.

## 3. Design

### 3.1 Storage seam (the pluggable part)

`core/documents.py` is the seam - NOT a raw `FileField` on ephemeral disk.
Backend selected by `settings.CONCORD_DOCUMENT_STORAGE` (default `DB`):

- `DB`  - bytes live in `Document.blob` (Postgres bytea / SQLite BLOB). Durable
          on Render-free where the disk is ephemeral; synthetic data only.
- `FILESYSTEM` - bytes live under `default_storage` at a content-addressed
          `documents/<sha2>/<sha256>` key; `blob` empty. Local dev / a mounted
          disk. (A future `S3` value swaps `default_storage` for an
          S3-compatible backend via `STORAGES` - no model/service change.)

`Document.storage_backend` RECORDS which backend holds each row's bytes, so a
mixed store stays coherent and a later migration never strands old rows.
`store()` and `load()` are the only physical-location-aware functions.

### 3.2 Model (append end of models.py; single-source choice sets before it)

`Document`: `kind` (DocumentKind), `original_filename` (CharField 500),
`content_type`, `byte_size`, `sha256` (64), `storage_backend`
(DocumentStorageBackend, default DB), `storage_key` (blank for DB),
`blob` (BinaryField null, editable=False), `payout_batch` FK(SET_NULL,null),
`partner` FK(SET_NULL,null), `generated_by` FK(AUTH_USER_MODEL, PROTECT, null),
`created_at`.

- **CheckConstraint** `document_bytes_locatable`: `(backend==DB AND blob NOT
  NULL) OR (backend!=DB AND storage_key != '')` - bytes are always locatable.
  RED->GREEN testable (mirrors the ledger biconditional constraints).
- **Write-once**: `save()` blocks save-as-update (a stored artifact's bytes are
  frozen; mirrors AuditLog's append-only `save()`); DELETE stays open (supersede
  + future retention). `generate_batch` SUPERSEDES prior same-kind docs for a
  batch on re-generate, so repeated generates stay bounded.
- `DocumentKind`: `PAYOUT_ADVICE`, `PARTNER_MIS` (the two this sprint produces;
  E3/E4 add `PARTNER_INVOICE` / `KYC_*` when their enforcement points land -
  declare-what-you-use, no false surface).

### 3.3 Wiring

- `invoices.generate_batch`: after footing the batch, render the MIS + advice
  workbooks (`invoices_export.build_*`), save to bytes, `documents.store(...)`
  each, set `batch.mis_file_ref = 'doc:<pk>'` / `invoice.doc_ref = 'doc:<pk>'`.
  Supersede any prior same-kind docs for the batch first. Still inside the one
  atomic block; `documents` imports models only (no engine, seam a).
- `invoices.stored_document(cycle, partner_id, <mis|invoice>)`: the batch->kind
  lookup, returns the frozen `Document` or None (single-sourced in invoices.py).
- `views.InvoiceDocumentExportView`: if `stored_document(...)` returns a doc
  (batch GENERATED/STAGED/SENT/PAID), serve `documents.load(doc)` bytes; else
  fall back to the LIVE re-derivation (an ungenerated preview) with the existing
  no-payable -> LOUD 400. The JSON PREVIEW endpoint stays live (it is a preview;
  on static seed data it agrees; freezing the preview payload too is an E3/E4
  refinement).

### 3.4 Full-chain propagation (the new pieces)

- New audit action `document_stored`: string literal in `documents.store`;
  bullet in `audit.py` SCOPE docstring; `types.ts` `AuditAction` union;
  `auditActionMeta.ts` KNOWN entry (muted tone - a benign internal-artifact
  freeze); `auditActionMeta.test.ts` BROADENED list.
- `Document` registered `ReadOnlyGridAdmin` (service-writes-only).
- `seed_dev_data` already calls `generate_batch` (guarded) - so the hosted
  synthetic instance gets stored docs automatically; NO seed change needed.

## 4. Tests (tests_documents.py, mirrors tests_ledger.py)

- CheckConstraint RED->GREEN (DB row w/ NULL blob raises; FS row w/ empty key
  raises; valid rows insert) inside `transaction.atomic`.
- Immutability: updating a stored Document raises.
- Service: `store()` DB roundtrip; `store()` FILESYSTEM roundtrip
  (`override_settings`) - PROVES pluggability; LOUD guards (unknown kind / empty
  filename / empty data); `load()` returns exact bytes; sha256 correct;
  `document_stored` audit row carries size + hash.
- Integration: `generate_batch` produces 2 Documents (PARTNER_MIS +
  PAYOUT_ADVICE); refs = `doc:<pk>`; bytes load back as a valid xlsx (openpyxl);
  re-generate SUPERSEDES (still exactly 2 current docs).
- Serve: the export endpoint returns the STORED bytes for a generated batch
  (identical to `documents.load`), re-derives for an ungenerated preview, and
  keeps the on-hold-partner LOUD 400.
- Wiring: `assert 'engine' not in vars(documents)` (seam a); no
  permission-matrix row (no new gate this sprint - asserted absent by omission).

## 5. Seam ledger

None crossed. `documents.py` + `invoices.py` do NOT import `engine.py` (a).
Storing a K-2 internal artifact is NOT dispatching it - no send path exists,
`send_log` still `dispatched:False` (b). All writes land on synthetic/dev seed
data (c). Rates/GST/TDS untouched (config-not-code intact).
