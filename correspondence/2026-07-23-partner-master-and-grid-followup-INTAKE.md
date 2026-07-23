# Intake - 2026-07-23: partner master + grid/blocker follow-ups

Four messages landed (pasted from `new_mails.md`). Two threads:

* **Thread A (Pooja -> Srinivas, Tanish cc'd)** - stand up the partner master
  keyed on Partner Code. Two mails.
* **Thread B (Deepak -> Tanish)** - a gentle "are we unblocked yet?" chase on
  the grids and the Section-1 engine blockers. Two mails.

Nothing here breaks anything or reverses a decision. These are follow-ups and
a new (welcome) data source. This file is a log, not an instruction: anything
touching the engine still needs a seam-(a) sign-off.

---

## Thread A - the partner master (Pooja)

**Mail A1 (22 Jul, 09:54) - to Srinivas, cc Tanish/Kunal/Deepak/Rashi.**
> Standardise on **Partner Code** as the primary key for partner identity.
> Please share the master list of all partners + POSPs with: Name, Code,
> GST status (Registered / Non-GST).

**Mail A2 (22 Jul, 10:22) - to Srinivas, cc same.**
> The **Partner Details API** has already been shared with Tanish and contains
> the required partner info. Also please share an **Excel** version of the
> partner master so Operations use the correct Partner Codes.

### What this means for us

* This is the real partner-data on-ramp we have been asking for since 10 July.
  It (partly) answers **ask 4** (Partner Data sheet) *and* **A-1** (vendor list
  sample) at once: the source is now an **API** (already shared with Tanish) plus
  a forthcoming **Excel** export from Srinivas.
* **Partner Code as primary key = exactly how we already built it.** vendor_sync
  matches on `partner_code` first; the D2 grid keys on partner type/slab. No
  model change implied.
* **Nothing is on disk yet.** `client_data/` is unchanged since 21 July. The API
  was "shared with Tanish" (likely in email / a portal), but no endpoint doc and
  no sample response is saved in the repo. Until one real sample lands we cannot
  finalise the field mapping (`vendor_sync.PAYLOAD_KEYS` is still PROVISIONAL)
  or load a single real partner.

### Owed off Thread A

1. ~~The **Partner Details API** sample~~ - **LANDED 2026-07-23.** Tanish ran the
   real call; captured to gitignored `client_data/partner_details_api_sample_2026-07-23.json`.
   72 partners, 5 pages of 15. Full shape + gap in `docs/PARTNER_DETAILS_API.md`.
   **Key finding:** the API carries partner IDENTITY (short_code=partner_code,
   organization_name, state, contact, Silver/Gold CRM tier) but **NO GST status,
   NO partner type/slab, NO TDS** - the three fields a partner cannot be rated
   without. So it seeds identity + state (helps IGST) but cannot alone create
   rateable partners. This CONTRADICTS Pooja's claim that the API has the GST
   info; GST/type/TDS still come from the owed Partner Data sheet (or a richer
   endpoint - the encrypted `id` hints at a per-partner detail call).
2. The **Excel partner master** (Srinivas -> ops); useful as a cross-check /
   fallback load source - and may carry the GST/type/TDS the API lacks.

---

## Thread B - grids + Section-1 blockers (Deepak)

**Mail B1 (~09:03) - to Tanish, cc Pooja/Rashi.** Following up to lock the calc
logic; still needs from us:
> * **Excel grids** - have you extracted the data, or do you still need the
>   grids in Excel so row labels + rate values align?
> * **Life Annuity rates (2.2)** - still under management review; confirmation
>   to follow (THEIR side).
> * **Remaining queries** - confirm whether Pooja's answers on partner types,
>   motor premium basis, and SME classification are enough to clear the
>   Section-1 blockers.
>
> Goal restated: the engine must reproduce the Master Payout figures exactly
> before the logic is frozen.

**Mail B2 (untimed) - to Tanish.** Hopes most blockers are resolved; offers a
call. Excel grids already shared - ask if more are needed. For partner
names + GST, use the **API** as the primary source to build the base master.

### Our honest status against B1's three points

| Deepak asks | Our position |
|---|---|
| Excel grids extracted, or need re-send? | **We have both real May-June books; they parse cell-by-cell in dry-run, checked by an independent oracle. No re-send needed** - EXCEPT (a) Kunal's new **BMS Pay** Health+Motor rates (owed), and (b) a decision on **which motor book is approved** (D-2). |
| Life Annuity 2.2 | Their side. We wait. Motor + Life stay on HOLD; nothing paid on a guess. |
| Section-1 blockers cleared? | **Mostly yes** - formula core confirmed 15 Jul; Type1/Type2 mapped; motor 1.3 basis matrix held; SME handled. **Two remain: D-1 rounding** (which Deepak himself re-opened on 22 Jul) and **D-2 motor grid version.** |

---

## The single thing still blocking the engine freeze: D-1 rounding

Unchanged from the 22 Jul answer log, restated because it is THE blocker:

| Source | Rule |
|---|---|
| Pooja, 13 Jul (in writing) | round **each figure** to paise - what the engine does today |
| Deepak, 22 Jul | round **only at the end**, "consistent with the Master Payout sheet reviewed 15 Jul" |

They differ by one paisa per row and the sign flips, so it never washes out.
Deepak's is later and grounded in the sheet, but it reverses a written Finance
approval and is a change to blessed calc logic. **Nothing changed.** Needs
Pooja's explicit concurrence + a seam-(a) sign-off, then the edit lands
RED->GREEN against the golden fixtures in one commit.

---

## What is owed, consolidated (after these mails)

* **Partner Details API sample** (JSON) + endpoint/auth - Tanish to capture.
* **Excel partner master** - Srinivas.
* **D-1 rounding** - one final answer, Pooja + Deepak agreeing.
* **D-2 motor grid** - which book is approved (meeting).
* **BMS Pay** updated Health + Motor rates - Kunal.
* **Life Annuity 2.2** rates - management (Deepak owns).
* Document-config values: BeyondSure GST state, HSN/SAC, payment terms, logo.

## Housekeeping note

`correspondence/2026-07-10-finance-blockers-and-clarifications-DRAFT.md` is
sitting with uncommitted edits (Decision-needed boxes added to an old draft) -
pre-existing, not from this intake. Left untouched; decide whether to keep,
finish, or discard it separately.
