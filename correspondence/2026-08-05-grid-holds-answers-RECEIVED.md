# Grid-hold answers RECEIVED - Pooja mail (2026-08-05, 12:07 PM)

> To Tanish; cc Rashi, Deepak, Kunal, Srinivas. Pooja replies to the HOLDS
> enumeration in Tanish's outbound ("Anything unreadable or unresolvable is
> HELD, never guessed - a travel insurer not on the grid's list, a Life PPT
> of 1-4 ..., or an SME line we cannot classify"). Four clarifications +
> a request for a call. Verbatim below, then what each settles and which
> act applies it. NOTHING is applied by this mail alone - the rate-affecting
> items are grid DATA changes on the real July table (seam (a), gated acts
> with this mail as the written basis).

## Verbatim

> Hi Tanish,
>
> I would like to clarify a few points regarding the section below:
>
> "Anything unreadable or unresolvable is HELD, never guessed - a travel
> insurer not on the grid's list, a Life PPT of 1-4 (your grid has no band
> there), or an SME line we cannot classify. Each hold names its reason on
> screen."
>
> Super Top-up: For Super Top-up policies, the Fresh Policy payout rates
> will be applicable.
>
> Travel Grid: All the applicable travel insurers are already mentioned in
> Column C of the Travel Grid.
>
> Life (PPT 1-4): For policies with PPT 1-4, the payout rates should be
> considered the same as the PPT 5 slab. We are updating this in the August
> referral grids to avoid any confusion going forward.
>
> SME: Before holding or locking any SME calculations, please connect with
> me so I can better understand the specific scenario. We can review the
> case together. Please give me a call whenever you're available.
>
> Thanks & Regards,

## What each item settles + the applying act

1. SUPER TOP-UP - INSTRUCTION RECEIVED: Super Top-up policies pay the
   Fresh Policy payout rates. OPEN before applying (call agenda): (a) how a
   Super Top-up is recognised on the closure sheet (which column/value);
   (b) whether "fresh rates" applies even when the Super Top-up transaction
   is a RENEWAL - this interacts with the E7 50/50 renewal-hold rule and
   with the GAP-S1h transaction gate, so it must be pinned before any
   mapping lands. Applying = mapping/grid data under the gated acts.
2. TRAVEL - SOURCE CONFIRMED: the allowlist IS the grid's Column C list,
   exactly what grid_name_maps' travel_insurer_allowlist TODO assumed
   (author pairs from a `map_grid_names --list` read of the loaded table;
   never add an insurer the list omits). Nothing further owed by finance;
   the authoring is our gated act.
3. LIFE PPT 1-4 - RATE INSTRUCTION IN WRITING: PPT 1-4 rates = the PPT 5
   slab; August grids will state it explicitly. For JULY this is a grid
   DATA change on the real table (the loaded ppt_band starts at 5) -
   seam (a), gated act, this mail is the written basis. Confirm on the
   call that it applies to the July payout (the mail's "going forward"
   wording names August grids only).
4. SME - ANSWERS VIA CALL: she asks to be connected before SME
   calculations are "held or locked"; the sme_sub_line_map stays OWED and
   gets settled on the call (walk the actual held rows; Fire
   preferred-vs-decline; the CAR/EAR 500 Cr + CPM 10 Cr size figures).
   PLATFORM BEHAVIOR UNCHANGED: an unmappable SME line still HOLDs (NO
   SILENT WRONG PAYOUT - holding is what makes the review possible); her
   ask is met by taking the holds list TO the call, and the write-up after
   the call becomes the mapping data she confirms.

## Still open from the 2026-08-04 mapping questions (not touched by this mail)

- HDFC health: which closure-sheet column separates the five HDFC rows.
- Life: the real plan-name spellings on closure rows (vs the 24 book
  tokens).
- Jewellers Block: how to recognise one on the closure sheet.
- E7 release trigger (separate thread, with Rashi): fresh-must-be-health /
  portability / quarter-bound.
