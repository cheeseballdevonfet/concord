# Mail to Pooja (reply all) - XLNC BRD review - SENT

> **STATUS: SENT by Tanish, 2026-11-02, on his word ("i sent the other ones
> now"). The sent mail itself was not seen.** Reply-all to her mail of
> 2026-10-31 16:36 (Srinivas, Rashi, Kunal, Deepak). The platform sent
> nothing. `docs/BRD_PARTNER_INTEGRATION_FEASIBILITY.md` stays
> internal: this mail carries what the team needs from it.
>
> **What each line rests on:** `2026-10-31-brd-xlnc-v1-RECEIVED.md` and the code,
> 2026-10-30 and 2026-11-02: no Employee, hierarchy or product table in Concord;
> no RM on a policy; session login only, no API keys; calculation runs by month
> and never sits in the booking path; the portal is read-only plus tickets; rates
> differ by policy (sum insured, age, vehicle, category, OD or net).
> The two contradictions quoted are in FR-1 / Business rules and in Objectives /
> FR-3 / Scope. The sections named in ask 5 are referred to in the BRD and are
> not in the file received.
>
> **ask_check, run 2026-11-02: 5 asks vs 493 recorded answers - no ask
> matched a recorded answer (exit 0).**

## Subject

Re: XLNC Hirarchichal Commission Disucssion Master thread.

## Body

Hi Pooja,

I have reviewed the BRD. It can be built in Concord, and what BeyondSure pays XLNC does not change: Concord works out the split after that calculation, and reports it.

Phase 1 in Concord, for XLNC only: the setup screen (levels, percentages, clone, cap check), the split on each policy, and RM and level detail in MIS.

Not in Concord: the booking API and RM validation at booking. That sits with IT, and Concord reads the RM code from the policy feed.

Changes I suggest to the BRD:
- Percentage: make each level a share of XLNC's commission, adding up to 100%. The BRD says both percent of premium and a 100% pool. Our rates differ policy by policy, so a percent of premium cannot be checked at setup.
- RM key: use the employee code, with mobile only as a check at booking. Concord then does not need to store mobiles.
- Chain: frozen on the policy when Concord first reads it, so later team changes move no old money.
- Add: a cancelled policy reverses its split, and a held policy's split stays held.
- Add: the split is an estimate until XLNC's payout is generated.
- Rounding: nearest paisa, with any remainder to XLNC admin.
- Audit: make maker-checker a requirement, as this is financial setup.
- APIs: the BRD says 2 and 3. Concord can read the Employee, Product and Lead APIs from IT. Serving them out of Concord to XLNC needs API keys it does not have, so I suggest MIS download in Phase 1.
- Remove the booking-latency line: Concord calculates by month, not at booking.

To close before build:

**1. Compliance:** can Shrigoda's compliance officer confirm this in writing first? The BRD rightly puts this first. Sections 40 and 42A of the Insurance Act are the ones to check.

**2. Who pays:** please confirm BeyondSure pays XLNC only, and Concord only calculates and reports the split.

**3. Base:** is each level's share taken on XLNC's commission before GST and TDS?

**4. Bad RM code:** the BRD says both reject the booking and map it to XLNC admin. I suggest map to admin, flag it and hold that split. Are you fine with that?

**5. Who sets it:** does XLNC set the structure on its own login, and who approves it? The BRD also refers to Open Questions and Next Steps that are not in the file, so please share those.

Regards,
Tanish
