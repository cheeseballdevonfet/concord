# Demo script - 2026-09-16 (hosted)

Venue: the HOSTED instance, https://concord-81gy.onrender.com (D-01). The
first page load after an idle period takes a minute (free web tier) - open
it before the audience does. Supersedes `DEMO_SCRIPT_2026-08-11.md`.

Sign in as the person whose step you are showing:
`pooja.shedge` (Operations), `rashi.ops` (Operations), `deepak.choudhary`
(Finance), `finance.exec` (Finance), `tanish.ahire` (Admin).
Four DIFFERENT people must sign the four approval steps - the platform
refuses the same person twice in a row, and that is worth showing.

---

## 1. WHAT IS NEW SINCE THE 11-AUGUST DEMO - one line each

**Money**
1. Motor pays: 82 of 116 July motor policies price, on the OD or net basis finance signed off, per vehicle row and insurer category.
2. Every month prices on its own grid book - April, May-June and July are loaded separately (a June policy uses the June rates).
3. Grid books load from the screen: pick the file, see every cell it will write, then activate - no developer.
4. GST %, TDS %, partner tier % and thresholds are editable data with a full history, not code.
5. Partner adjustments: an extra amount for a partner, approved through the same four steps, printed as its own line on the payout advice.
6. Recoveries: a cancelled policy stops being paid, and what was already paid comes back automatically off the next payout.
7. A zero payout is never silent - it holds and says why.

**Reconciliation (all new since the demo)**
8. Insurer statements upload per insurer, in whatever format they send (.xlsx, .xls, .csv), read by that insurer's declared column layout.
9. Several files from one insurer (weekly ICICI/HDFC/Royal Sundaram) reconcile as ONE run, so a later file cannot undo an earlier one's result.
10. Three checks per policy: policy found, premium matches, insurer paid us more than we pay the partner.
11. Anything that fails goes to a hold queue and carries forward until Finance releases it, with who and why recorded.
12. Policy numbers that the insurer writes differently now match (Tata's short form, ICICI's 4225/.../00/0000, HDFC's spaced digits) - 23 more policies matched.
13. An insurer that sends no statement can be recorded as such; those records hold and Finance releases them - before this they blocked the partner's payout with no way out.
14. The reconciliation table shows every record's latest result for the month, not just the last file uploaded.

**Payout, documents, money out**
15. A payout cannot be generated until every record in it has been reconciled - the gate that stops paying on unchecked figures.
16. Generate produces the partner MIS and the payout advice, frozen at that moment, downloadable.
17. If the figures move after a batch is generated, the screen says so and refuses to stage it.
18. A record can be taken out of a generated batch, audited, without unpicking the rest.
19. Payment ledger: record each bank transfer with its UTR and date; part payments add up to the amount payable and never overwrite each other.
20. TDS deposit and GST period tracking per payout.

**Everything else**
21. Business closure upload: validation, duplicate detection, the exact reason for every rejected row, and a fix-and-re-upload loop.
22. Column layouts and date formats of a source file are declared in-app, so a new file format does not need a release.
23. Partner master: payability switch, commercial corrections, aliases and renames - all audited.
24. Every act anywhere writes to one compliance timeline, searchable and exportable.
25. Six reports plus the dashboard, all reading the same figures as the screens.
26. Notifications feed for holds, mismatches and runs - staged only; the platform sends nothing by itself.

---

## 2. THE DEMO, STEP BY STEP (about 12 minutes)

Say at the top: **"Every figure on every screen was computed by the
platform from the grid book, and can be explained down to the cell."**

1. **Dashboard** (`tanish.ahire`). "This is July: what was ingested, what
   is priced, what is held, what is payable." Point at the hold tiles.
2. **Business Closure** - open the July batch. "This is Pooja's file as it
   arrived. 276 rows. Every row that did not load says exactly why."
   Scroll to a rejected row and read its reason out loud.
3. **Master Payout** - open one policy's drawer. "Here is the whole
   calculation: the rate, where the rate came from in the grid book, the
   GST division, the TDS, the net." That drawer is the answer to "how did
   you get this number".
4. **Reconciliation** - "Insurer statements come in 14 different shapes.
   We upload each insurer's file as it is." Show the layout picker, then
   the table: matched / mismatch / pending for all 161 records.
   Then the two new pieces:
   - the insurers that sent no statement, and "Record no statement";
   - the hold queue below: "nothing here is paid until a Finance person
     releases it, and the release records who and why."
5. **Approvals** - sign one record as Pooja, log in as Rashi and sign it
   again. "Four steps, four different people. The platform refuses the
   same person signing twice in a row."
6. **Invoices / payouts** - pick a partner, press Generate. Show the
   partner MIS and the payout advice. "These two always agree with each
   other and with the records that footed them." Download one.
7. **Ledger** - record a payment against that payout with a UTR and date;
   record a second, smaller one. "Part payments add up; nothing is ever
   overwritten, and the history is on the record."
8. **Audit** - search the policy number you opened in step 3. "Every act
   by every person, in one timeline, exportable for a compliance ask."

Close with the one sentence that matters: **"No figure here is typed by a
human. If anything cannot be explained, it holds instead of paying."**

---

## 3. IF YOU WANT TO UPLOAD POOJA'S FILE LIVE

It works, and these are the honest limits:

- **A new month (August) is the clean demo.** Upload it on Business
  Closure, switch the cycle to August, run the calculation. Anything the
  platform cannot price holds with a reason - that is the product working.
- **Re-uploading the SAME July file** is safe but dull: every row comes
  back as a duplicate of a policy already loaded (that is the de-dup
  working, and worth one sentence if someone asks).
- **Insurer statements** can be uploaded live on Reconciliation for any
  insurer that has a declared layout (14 today). A brand-new insurer's
  file needs its layout declared first - doable in-app on Business
  Closure, but not mid-demo.
- **Generating a payout on real July data is a real act**: it creates the
  batch, freezes the documents and locks those records from re-pricing.
  It IS reversible (a record can be taken out of a batch, a batch can be
  withdrawn), so generate for ONE small partner if you want to show it,
  not for everybody.
- Nothing is ever emailed by the platform (seam (b)) - say so out loud
  when you show a staged document.
