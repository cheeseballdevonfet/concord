# ANSWER LOG - Pooja's reply of 2026-10-30 13:45 (`2026-10-30-pooja-reply-5-8-RAW.md`)

Each row: what she answered, in her words, and what it does to Concord.
Nothing in this log is applied by the logging itself.

| # | Our ask | Her words | Complete? | What it means | To do |
|---|---|---|---|---|---|
| 1 | Old policies: which months do they go back to? | "The month will follow as per their Policy issue date." | PARTIAL | Each policy goes by its own issue date. That is how Concord prices it (D-43). It gives no earliest month, and it does not say which month's payout they sit in | Concord has no grid before April 2026 (the earliest book in `grid_parse_specs` is April), so anything older holds and says why. Ask only whether any are older |
| 2 | API details: sample, how we connect, can a policy change | "@Srinivas Mahindrakar  will share an API for this. -- Sample data is similar to this" | PARTIAL | Srinivas owes the API. The two sample rows answer the sample half | Still open: how we connect, can a policy change, how a cancellation shows. The sample lacks fields pricing needs (below) |
| 3 | Should partners see the estimated commission? | "Partner can See estimated Commission on their portal logins. And we can see all the partner details." | FULL | Partners see it on their own login, BeyondSure sees all partners: D-89 | Scope of LIVE-POLICY-API-1 |
| 4 | Type and GST: portal vs Concord | "Hoog is GST registered, I have raised this query with the IT team. HOOG, Technope--- SAAS, BS Finance - blocked right now. Finpick - Non GST. So only correction is (finpick)" | FULL for HOOG, Technope, FINPICK; PARTIAL for BS Finance | Concord is right on HOOG and Technope (IT corrects the portal). FINPICK moves to Non-GST: D-90 | FINPICK-GST-1. "BS Finance - blocked" does not say whether its payouts stop: asked |
| 5 | Rashi: September statements of five insurers | "This is raised to Rashi Ma'am." | DEFERRED | With Rashi | STMT-LAYOUTS-SEP-1 waits |
| 6 | Rashi: one sample insurer invoice | "Rashi Ma'am please share a sample invoice." | DEFERRED | With Rashi. Second chase, first was 2026-10-07 | INSURER-INVOICE-1 waits |
| 7 | PAN, address, GSTIN of 16 partners | "@Srinivas Mahindrakar  please share the POSP details in the partner API so that Tanish will get all the details in one API As discussed." | DEFERRED | The details will come by the partner API, not a sheet | PARTNER-POSP-API-1: `vendor_sync` reads no PAN or address today, so it needs a small build once the fields exist |

## The sample rows against what pricing reads

Her sample (26 columns, two motor rows) is the shape of the portal's
customer export. Checked against `source_templates.JULY_HEADERS` and the
resolver, 2026-10-30.

| Concord needs | In the sample? | Why it matters |
|---|---|---|
| Partner | Yes, Organization Name, "Name (CODE)" | Resolves today (PARTNER-CODE-NAME-1) |
| Policy number | Yes, with a leading backtick | Concord strips that marker |
| Segment, insurer, net premium, sum insured | Yes | |
| Plan type | Yes, Policy Type | |
| Vehicle type | Yes, Type | |
| Issue date | Policy Inception Date | Her closure file has Policy Issue Date. Are the two the same date? |
| GST | Derivable, Gross less Net | |
| OD and TP amounts | NO | Private car bundle and package pay on OD (D-03). Without it they hold |
| PPT | NO | Life bands on it. Life policies hold |
| Customer age | NO | The health PSU row at 10 lakh and above needs it (D-86). Those hold |
| Plan Name, Plan Sub Type, Type Of Policy | Partly, Product Name | Life plan aliases and the deductible rule (D-82) read them |
| Cancellation or change | Unknown | Policy Status shows "Service Completed"; the other values are not known |

Row 24's Renewal Date is two years after its inception with a Tenure of
"1 year OD". Noted, not asked: the sample may be illustrative.

## Still not answered

- How far back the old policies go.
- How we connect to the policy API; whether a policy can change after it
  is booked.
- What "BS Finance - blocked" means for its payouts.
- Rashi's statements and sample invoice; the POSP details from Srinivas.
