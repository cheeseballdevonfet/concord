# Demo follow-up answers - RECEIVED (invoice flow SPECIFIED; Form 16 part-answered; ledger deferred to a call)

**Status: RECEIVED.** Inbound from Pooja Shedge, 2026-07-30 ~13:08, to Rashi,
Tanish, Deepak, Kunal, Srinivas. This answers
`2026-07-29-demo-followup-three-asks-DRAFT.md` (the three stakeholder asks from
the 2026-07-14 demo). Pooja notes she answered some of Deepak's items herself
and asks him to review; she also asks for a call on the master ledger.

Logging is not a code change and crosses no seam. **No work has started on any
of the three asks** beyond the grounding recorded here.

**Net effect: ask 2 (invoice upload) is now specified enough to scope, and is
the client's stated first priority. Ask 1 (Form 16) is half-answered - the two
format questions still sit with Deepak. Ask 3 (master ledger) is deferred to a
call. One NEW requirement arrived that nobody asked about: automatic dispatch
to partners by the 21st of the month - a seam (b) crossing.**

---

## Answer summary

| Ask | Was | Now |
|-----|-----|-----|
| 1. Form 16 - format / sample | OPEN | **STILL OPEN** - deferred to Deepak |
| 1. Form 16 - what figures, what detail | OPEN | **STILL OPEN** - deferred to Deepak |
| 1. Form 16 - source of truth | OPEN | **CLOSED** - derive from the portal's own payout analysis |
| 1. Form 16 - audience | OPEN | **CLOSED** - partner AND accounts team |
| 1. Form 16 - what to capture | OPEN | **CLOSED** - PAN required; PAN + address arrive via Srinivas's API |
| 2. Invoice upload - the flow | OPEN | **SPECIFIED** - see below |
| 2. Invoice template | OPEN | **CLOSED** - the 18-July template, as shared |
| 2. What to validate | OPEN | **CLOSED in substance** - see R7 |
| 2. How many per partner per month | OPEN | **STILL OPEN - not answered** |
| 2. Mismatch handling | OPEN | **AMBIGUOUS** - see O-1 |
| 3. Master ledger | OPEN | **DEFERRED** - Pooja wants a call |
| Sequencing | OPEN | **CLOSED** - invoicing >> Form 16 >> ledger |
| Dispatch | not asked | **NEW** - system to send to partners by the 21st |

---

## Verbatim answers

**1. Quarter-wise Form 16** - *"This will be answered by the accounts team /
Deepak Sir."*

- Format / sample: *"Deepak Sir, please guide us on this point."*
- What figures, what level of detail: *"Deepak Sir, please guide us on this
  point."*
- Where should it come from: *"It should use the details from the payout
  analysis done by the portal."*
- Who is it for: *"for both"*
- What should we capture that we aren't: *"A PAN card is required for Form 16;
  thus, the API you will receive from Srinivas includes PAN card details as
  well. The address will also be used for invoice purposes (will be present in
  the API)"*

**2. Upload facility for invoices** (her written spec, verbatim):

> Invoices will be created through Concod using the format shared earlier. The
> required invoice details (GST no., TDS no. address) will be fetched through
> the API and populated automatically.
>
> Once the final invoice is generated, the partner should be able to:
> - Download the invoice from the portal.
> - Sign the invoice and upload the signed copy back into the system.
> - If the partner has already prepared their own invoice, they should also be
>   able to upload the invoice directly to the portal for further processing.
>
> The system should therefore support both portal-generated invoices and
> partner-uploaded invoices.
>
> There should also be a dedicated Invoice Status section where the operations
> team can track the status of all invoices. The system should provide
> visibility of all pending invoices that are yet to be uploaded by the
> partners, along with the relevant partner details.
>
> The payout process should be linked to the invoice submission status. Once
> the required invoice is received and successfully uploaded by the partner,
> the partner should become eligible for the final payout. Until the invoice is
> received, the corresponding payout should remain on hold.
>
> There should be a check on - GST no. both (ours and theirs), TDS no., gross
> amount, taxes, and final amount in both invoices post upload from the partner
> where the partner has used their own format. if any invoice fails the recon
> payout will be on hold. There should be a option to reupload of the invoices
> before the payout. and with permitted access post payout.
>
> The invoice status should clearly indicate stages such as:
> Invoice Generated -> Pending Partner Upload -> Invoice Received -> Verified
> -> Eligible for Payout -> Paid

**3. Our follow-up questions on the upload**

- How many per partner per month: **not answered.**
- What to do with it once in: *"discussed earlier for the checks."*
- If the invoice and our figure disagree: *"Sort out the outside system until
  we keep it on hold."*
- Which format: *"Same template shared earlier to be followed."*
- What to refuse or flag: *"Check every amount in the invoice; if it fails the
  check, flag it. + GST, Pan, Account no., Missing digital sign from partner
  and Period of invoice should be validated and flagged if wrong/missing."*

**4. Downloadable master ledger** - *"will discuss this over a call as
suggested, as we need to understand the query better. Once free, give me a
call."*
  - **2026-08-03 note (from Tanish):** the call DID happen (date not
    recorded), but its outcome was never written down and Tanish does not
    recall the specifics. Treat the requirement as STILL UNDEFINED. The
    2026-08-03 mail asks Pooja to confirm in writing what she wants in the
    download (columns / period) - the record re-anchors on her written
    answer, not on the unminuted call.

**Sequencing** - *"go as per the commission process. invoicing >>> form 16 >>
Ledger"*

**Dispatch** - *"should be sent to the partner by the system by the 21st of the
month."*

---

## The invoice flow as requirements

- **R1** Concord generates the invoice, on the 18-July template, with GSTIN /
  tax registration / address auto-populated from the partner API.
- **R2** The partner downloads it from the portal.
- **R3** The partner signs it and uploads the signed copy back.
- **R4** Alternatively the partner uploads their OWN invoice, in their own
  format.
- **R5** Both inbound routes are supported and stored.
- **R6** An Invoice Status section for the operations team, listing every
  invoice and, specifically, every one still awaiting partner upload, with the
  partner details alongside.
- **R7** On upload, validate: our GSTIN, their GSTIN, tax registration number,
  gross amount, taxes, final amount, PAN, account number, invoice period, and
  presence of the partner's signature. Anything wrong or missing is flagged.
- **R8** Payout eligibility is gated on invoice receipt. No invoice, or a
  failed check, means the payout stays on hold.
- **R9** Re-upload allowed before payout; allowed after payout only with
  permission.
- **R10** Six visible stages: Invoice Generated, Pending Partner Upload,
  Invoice Received, Verified, Eligible for Payout, Paid.

---

## Grounding - what exists today (verified first-hand)

- **PAN and address: neither field exists on `models.Partner`.** The model has
  `gstin` but no PAN, no TAN, no address, no bank fields. A word-boundary grep
  across `backend/` returns zero hits for a PAN field.
- **The API does not carry PAN or address today.** `docs/PARTNER_DETAILS_API.md`
  records the live 2026-07-23 call: address is present only as a contact string
  and is unmapped, and GSTIN / PAN / TAN are listed as absent. Pooja's answer
  says a NEW API from Srinivas will include them - that is a promise of a new
  payload, not a description of the one we have. **We already hold PAN for all
  72 in the 2026-07-23 sub-broker sheet**, so this may be a shorter path than
  waiting on the API.
- **The outbound document is deliberately NOT called an invoice.**
  `invoices.py:49-61` pins `INSTRUMENT_DOC_TYPE / _TITLE / _LABEL / _NO_PREFIX`
  to a **payout advice** - finance-confirmed 2026-07-22, with no back-compat
  alias on purpose. Pooja's flow calls it an invoice throughout. If the
  instrument really changes, that is a full-chain rename across four constants,
  the xlsx builder, the TS type and the drawer - budget for it, do not alias it.
- **Ask 8 has effectively reversed.** `2026-07-22-finance-asks-ANSWER-LOG.md:27`
  recorded the 18-July template as "reference only... Nothing built on the
  template". R1 now makes it the binding format. Trackers need updating.
- **Document storage exists, one-directional.** `documents.py` stores and
  serves bytes (E2, s54), but only for documents Concord GENERATES. There is no
  inbound upload path that keeps the file - ingestion, recon and vendor sync all
  parse and discard. `DocumentKind` has exactly two members
  (`PAYOUT_ADVICE`, `PARTNER_MIS`); `PARTNER_INVOICE` appears in a COMMENT at
  `models.py:2766` only. **Correction to `WORKLOG.md:1219` (s56), which reads as
  though it is already a member - it is not.**
- **No partner-facing portal, and no way to build one incrementally.** `Role`
  has four staff members; `User` is `AbstractUser` + role; there is no
  per-partner authorization axis anywhere (zero hits for `request.user.partner`).
  All 16 screens are internal. R2, R3, R4 and R9 are all partner-performed -
  **this is by far the largest item in the mail and is a distinct epic (E4),
  not part of an invoice sprint.**
- **No dispatch path of any kind.** A grep for `send_mail|EmailMessage|smtplib|
  EMAIL_BACKEND|EMAIL_HOST` across `backend/` returns **zero hits**.
  `notifications.emit` hardcodes STAGED; SENT/FAILED are declared and
  unreachable. No scheduler either - no celery, no apscheduler, no cron in
  requirements, settings or `render.yaml`. The "by the 21st" requirement needs
  BOTH a seam (b) sign-off AND a hosting decision (the free Render tier sleeps).
- **Three parallel "paid" vocabularies already exist and collide.**
  `PayoutBatchStatus.PAID`, `InvoiceStatus.PAID` and `LedgerPaymentStatus` -
  the only one any code writes is `InvoiceStatus.RAISED` plus the ledger set.
  R10's six-stage strip must reconcile these before it is built, not after.
- **`admin.site.register(models.Partner)` is a plain editable ModelAdmin**
  (`admin.py:209`), as are `PayoutBatch` and `Invoice` (`:211-212`). So a
  Django-staff user could write these unaudited, bypassing the services. Not
  reachable on the hosted demo (no `is_staff` user exists there), but it is a
  second, unaudited state writer that the six-stage strip would inherit.

---

## Still open

- **O-1 "Sort out the outside system until we keep it on hold."** Two readings:
  (a) hold the payout and resolve the disagreement off-platform, then release;
  (b) hold, and the platform plays no part beyond holding. Both imply HOLD, so
  R8 is safe to build either way - but the release path differs. Needs one
  question.
- **O-2 How many invoices per partner per month.** Not answered. Decides
  whether the invoice is 1:1 with a payout batch or 1:N - a data-model
  question, expensive to change later.
- **O-3 "TDS no."** We must know which number to store and check. It is not a
  field we hold today under any name.
- **O-4 What tolerance an amount check uses.** "Check every amount" needs a
  figure. This is sharper than it looks: since the D-1 rounding change, our own
  stored figures do not re-sum exactly (see `UPLOAD_DIAGNOSIS_2026-07-30.md`
  section 6), so an exact-match check would flag our OWN documents. Ask finance
  for a tolerance; do not default one. It also should NOT squat a
  `ReconConfigKey` member - that enum is scoped to the recon layer; the
  precedent for a new concern is a separate config vocabulary, as
  `document_config.py` did.
- **O-5 Digital signature.** "Missing digital sign from partner" could mean a
  cryptographic DSC/PKCS#7 signature, a scanned wet signature, or a pasted
  image. These are three very different engineering problems - the first is
  verifiable, the other two are not. One clarifying question needed.
- **O-6 Who the portal users are** and how they get credentials, if R2/R3/R4
  are to happen.
- **O-7 What happens on the 21st if the invoice never arrived** - send nothing,
  send a reminder, or send the advice anyway.
- **O-8 The instrument name.** Does R1 supersede the 2026-07-22 payout-advice
  decision, or are these two different documents?
- **O-9 Re-generating a paid batch.** The s55 hazard is now on the critical
  path: re-generating a batch after a payment is recorded re-foots the net with
  no ledger guard. R9's post-payout re-upload walks straight into it.

## Seam impact

- **(a) blessed calc logic** - untouched by everything here. Form 16 and the
  invoice checks READ stored figures; they must never recompute.
- **(b) external sends** - the dispatch-by-the-21st requirement crosses it
  squarely, and is the first thing in this project that would. Needs explicit
  sign-off covering recipients, content, timing and the failure path.
- **(c) real commission data** - the partner API load (PAN, address) and any
  real invoice upload both land here.

## Sequencing

The client's order is invoicing, then Form 16, then ledger. That order is
respected below; what moves is only the parts of "invoicing" that cross seams
or depend on inputs we do not have.

1. **Invoice loop, internal half** - store an uploaded document, validate it
   against the stored batch figures, gate payout eligibility on it, and give
   ops the Invoice Status screen. Buildable now; no seam, no portal.
2. **Master ledger export** - genuinely small and shares the existing export
   machinery. Slot it wherever it fits; it does not compete for design time.
   (Note: it is not "the only screen without an export" - recon, partners,
   vendor sync, notifications, closure, MIS mappings, users, dashboard and rate
   grids have none either.)
3. **Form 16**, when Deepak answers - the accounts-team half needs no portal
   and no send, so it can land before the partner-facing half.
4. **E4 partner portal + KYC** - its own epic, its own security review, its own
   mockup sign-off. Everything partner-performed lands here.
5. **Dispatch (the 21st)** - gated on a seam (b) sign-off and a hosting
   decision. Do not build "just the SMTP bit" as a side effect of anything
   above.
