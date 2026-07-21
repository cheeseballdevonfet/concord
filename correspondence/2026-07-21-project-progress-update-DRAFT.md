# Concord - Commission Automation Platform
## Project Progress Update - 21 July 2026

**SENT by Tanish, 2026-07-21.** (Prepared the same day. Concord itself sent
nothing - the human-sends rule held.) Answers, when they arrive, go into a
dated ANSWER-LOG file alongside this one, per the correspondence convention.

---

**From:** Tanish
**Subject:** Concord progress - the platform is built and live for testing; a short list of decisions now stands between us and real payouts

---

Hi all,

A full status update on Concord, in three parts: what is done, what is
pending, and the exact inputs we need to move forward.

**The one-line summary:** every screen and module planned in the proposal is
now built, tested, and running on a live team-test site. What remains before
we compute real partner payouts is a handful of finance decisions and two
data files - listed at the end of this mail with a copy-paste answer block.

**Try it yourself:** https://concord-81gy.onrender.com
The site runs on sample data only (no real partner or payout figures).
Demo logins are on the login screen; each login shows the platform as a
different role (Finance / Operations / Admin / Viewer). Note: the free
hosting tier sleeps when idle - the first page load can take about a minute.

---

## 1. What is DONE

**Data intake.** Business-closure Excel files import through the platform:
rows are validated, duplicates detected, and conflicts surfaced for a human
decision - bad data is never silently absorbed. Insurer commission
statements import the same way: all six real statement files we hold
(Care, HDFC Ergo, ICICI Lombard, Go Digit, and two TATA AIG formats) parse
correctly, whether they arrive as real Excel, tab-separated files disguised
as .xls, or CSV.

**Commission calculation engine.** The formula was confirmed line-by-line
with Finance in the 15 July review and reproduces the Master Payout working:
referral rate -> gross referral -> GST portion -> TDS -> net payable. Every
figure on screen shows its full derivation (which rate, which grid, which
config values). The core safety rule throughout: **no silent wrong payout** -
a missing rate, an ambiguous grid cell, or an unresolved motor case puts the
record on HOLD and says so loudly; the platform never guesses a number.

**Rate grids.** The referral grids are data, not code: versioned, audited,
and adjustable by Finance without a software release. Both real May-June
grid books already parse cell-by-cell in dry-run mode, checked by an
independent proof calculation. Nothing is activated yet - that happens only
after the sign-offs below.

**Reconciliation.** Insurer statements reconcile against our computed
payouts with three checks (found / premium match / commission match).
Mismatches go to a hold queue with carry-forward across cycles, aging
alerts past an SLA, and a release action restricted to Finance/Admin.
The premium-match tolerance is a visible setting (currently exact match).

**Approval workflow.** The four-step sign-off chain (Operations check ->
Review -> Approve -> Finance release) is live: approve / reject / send back /
edit, with every action recorded - who, when, and for money edits a
mandatory written reason with before/after values. Segregation of duties is
enforced: the same person can never sign two consecutive steps of a record
(Admins included), and as of this week every queue and counter shows each
person exactly what is theirs to sign versus what needs a different
approver.

**Reports and MIS.** Five of the six BRD reports are live with Excel
exports (Partner Payout MIS, Insurance Company Commission, Pending Payout,
Error Report, GST & TDS), plus the full 36-column Master Payout workbook in
the agreed format. The sixth (Recovery) is deliberately parked - it depends
on the cancellation/clawback rules listed under pending scope.

**Partner MIS and invoices.** Per-partner payout batches generate the two
outbound documents - the Partner Payout MIS and the self-billing tax
invoice (CGST/SGST split, totals reconcile to the paisa). A partner with
held records cannot be generated for - holds must be resolved first.
Documents can be generated and staged, but **nothing is emailed or
dispatched** - deliberately, until we jointly switch sending on.

**Platform.** One web application with role-based logins: dashboard,
master payout sheet, partner directory, calculation-config screen
(GST/TDS changes are append-only and audited), users-and-roles
administration, in-app notifications, a filterable append-only audit log,
a per-insurer statement column-mapping editor, and a review screen for
vendor-system partner-list syncs (additions apply only after Finance/Admin
review; conflicts are never auto-applied).

**Quality.** Over 900 automated checks (807 backend tests + 96 UI tests)
run before every change ships; every session's work is verified against
real files and re-proven, and all rates and percentages live as versioned,
audited configuration - never hardcoded.

---

## 2. What is PENDING

1. **Locking the engine against the real grids.** Everything is staged for
   this: the grids parse, the proof oracle agrees, the loader refuses
   anything lossy. It is gated on two finance decisions (rounding, motor
   grid version) - see the asks below. Once they land: load, prove every
   cell to the paisa against the source books, and freeze the calculation.
2. **Motor OD/TP payouts.** Fully built (basis matrix, vehicle-type capture,
   grid rules) but held on purpose until the motor grid decision - motor
   rates change often and the two books we hold disagree on four cells.
3. **Real partner data.** The platform runs on sample data until we receive
   the Partner Data sheet (partner -> type / slab / GST / TDS). Real payouts
   cannot start without it.
4. **Sending documents.** Email/dispatch of partner MIS and invoices is not
   built yet, by design - everything stages for send. Switching this on is
   its own small, gated piece of work once you confirm the format and
   instrument questions below.
5. **Vendor system live connection.** The safe review-and-commit intake is
   built; we need one real sample export to finalise the field mapping
   before connecting live.
6. **The new scope from the 14 July demo** - agreed as a next phase, needs
   prioritisation: partner-raised billing to the company (with invoice
   upload + reconciliation), a partner-facing portal with KYC document
   upload, a per-transaction accounting ledger (TDS/GST deposited or not),
   and cancellation clawback (which also unlocks the Recovery report).
7. **Small invoice polish items:** the real BeyondSure logo (documents
   currently carry a text wordmark), and the two confirmations under ask 7.
8. **The new invoice template (received 21 July).** We have studied
   `Beyond_Sure_Invoice_new.docx`. It is a blank template in which Beyond
   Sure is the *service provider* billing a "Client" for support services
   (proposal/KYC/claims/MIS assistance) - the opposite direction from both
   the partner-raised bill agreed at the 14 July demo and the payout
   invoice the platform generates today. Useful signals regardless: it
   confirms inter-state GST is in scope (CGST, SGST/UTGST and IGST all
   appear) and it carries fields the platform does not hold yet (HSN/SAC,
   agreement references, bank details, advance adjustment, payment terms).
   Nothing will be built on it until ask 8 below is answered.

---

## 3. What we NEED FROM YOU

**For Finance (Pooja):**

1. **Rounding rule - the single decision blocking the engine lock.** We hold
   two conflicting instructions: round each figure to paise (13 July) vs
   round only at the end, as the Master Payout sheet itself does (15 July
   review). They differ by one paisa per row. Pick one:
   `[ (a) round only at the end / (b) round each figure to paise ]`
2. **Which motor grid book is the currently approved version?** Name the
   book + date, or put the four diverging cells on a meeting agenda. Motor
   stays safely on hold until then.
3. **Premium match tolerance for reconciliation:** `[ exact / Rs. ____ ]`
   Today we require an exact match; any tolerance you choose becomes a
   visible, changeable setting.
4. **The Partner Data sheet** (partner name -> type / slab / GST / TDS), or
   any export of it. Re-requested from 10 July.

**For whoever owns the vendor system:**

5. **One real sample export** of the vendor partner list (the
   `/api/vendors/list` response saved as a JSON file - even a handful of
   records is enough).

**For BeyondSure management:**

6. **Priority order for the demo scope** (item 6 above): which of partner
   billing / partner portal + KYC / accounting ledger / cancellation
   clawback should come first once the engine is locked?
7. **Two invoice confirmations:** (a) GST split for out-of-state partners -
   today every invoice assumes intra-state CGST+SGST 9%+9%; if any partner
   is in another state we need their state on record to raise IGST 18%
   instead. (b) The correct name of the instrument we generate on the
   partner's behalf: tax invoice, payout advice, or credit note?
   Plus the brand assets (logo file) when convenient.

**For whoever shared the new invoice template:**

8. **What role does `Beyond_Sure_Invoice_new.docx` play?** It shows Beyond
   Sure billing a client for support services, which matches neither of the
   two invoice flows agreed so far. Please pick one:
   `[ (a) the format partners should use when billing Beyond Sure (roles
   swapped) / (b) a third document type - Beyond Sure billing
   insurers/clients - the platform should also generate / (c) a
   look-and-feel reference only ]` - and either way, please share one
   FILLED sample: the blank template shows no numbering scheme, GST rates,
   or which fields are actually used in practice.

**Reply-block - copy, fill, send back:**

```
1. Rounding:                [ (a) end-only / (b) per-figure ]
2. Approved motor grid:     [ book/date: ____ / discuss in meeting ]
3. Premium tolerance:       [ exact / Rs. ____ ]
4. Partner Data sheet:      [ attached / to follow on ____ ]
5. Vendor list sample:      [ attached / forwarded to ____ ]
6. Next-phase priority:     [ billing / portal+KYC / ledger / clawback ]
7. GST split + instrument:  [ all intra-state / states attached ] +
                            [ tax invoice / payout advice / credit note ]
8. Invoice template role:   [ partner-bill format / new BS-to-client doc /
                              reference only ] + filled sample
                            [ attached / to follow on ____ ]
```

**Once items 1-4 land**, the sequence is: load and prove the real grids
cell-by-cell -> freeze the calculation -> load real partner data -> run a
full month in parallel against the manual working and compare to the paisa ->
then, and only then, real payouts through the platform.

Thanks & regards,
TANISH
