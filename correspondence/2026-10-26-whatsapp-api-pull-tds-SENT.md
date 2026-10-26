# WhatsApp to Pooja - the partner API pull: 19 new names, all with TDS 0 - DRAFT

> **STATUS: SENT by Tanish, 2026-10-26 (his word in chat: "video both parts
> and mail sent.. partener api pull message sent").** Was: DRAFT. Tanish sends it; the platform sends nothing
> (seam (b)). It answers her "take a fresh pull for API as new names have
> been added to the list" (relayed by Tanish in chat, 2026-10-26).
>
> **Facts (2026-10-26):** pulled 93 partners
> (`client_data/partner_api_2026-10-26/all_pages.json`; the pull first
> failed - the server began refusing Python's default user-agent - fixed in
> `scripts/partner_api_pull.py`). Sync dry run on local (85 partners) and
> hosted (88): 0 to create, 0 aliases, 0 fields filled - nothing to apply.
> The 19 new names (AGS, BSFIN, DHRITI, FINPICK, HOOG, INSURAJA, KAVAACH,
> MIGHTY, POLICYE, QNIQUE, QUORPUZ, RUDRPAY, Shubham, Tractor, VARTH,
> iNSUREPI, nEXT, pAY, test) all carry tds_percentage_rate 0, which under
> finance's rule (2% = a firm, 1% = an individual) says nothing, so they
> are not created (vendor_sync, never guessed). 12 differences with the
> master (7 TDS, 4 GST, 1 code) and 2 errors are as before.
>
> It tells; it asks nothing - no ask_check needed. The way through is
> hers either way: set the TDS on the portal, or create the partner on
> Business Closure ("Create partner", with type, GST and TDS).

## The message

Pulled the partner list again: the new names are there (BS Finance, FINPICK, HOOG, Insuraja, Shubham and 14 more), but all of them have TDS % set to 0 on the portal, so Concord cannot create them - it needs 1% (individual) or 2% (firm).
Two ways:
1. Set the TDS % on the portal and tell me - I pull again.
2. Or on Business Closure, press "Create partner" next to the name and fill type, GST and TDS. Then Re-check batch and Consolidate.
