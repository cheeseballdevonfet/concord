# Mail to Srinivas - the Grid API is ready - DRAFT

> **STATUS: DRAFT. NOT SENT.** Tanish sends it himself, from his own
> mailbox, on the Grid API thread. Attach `docs/GRID_API_SPEC.md` (or its
> text) and, if the demo does not happen, the clip
> `client_data/grid_api_demo/concord-grid-api-explainer.webm`.
> The API key is NOT sent by mail: hand it over directly.

**Subject:** Re: Request to Share Grid API for Beyond Platform - Online Retail Journey

Hello Srinivas,

Thank you for the lead and product APIs. The Grid API is built and tested
against them. The spec is attached: one POST per quote, a key in the
header, the answer is the partner's rate and commission, or "not
available" with a reason.

We ran 1,200 of your live leads through it. Every lead with a plan got a
clean answer: 182 priced, the rest refused with a named reason. To price
more of them we need four things from your side:

**1. Business type:** can the quote call send FRESH, RENEWAL or PORTABILITY as its own field? The lead code ending is not enough to tell.

**2. OD premium:** for cars, can the quote call send the OD premium? The lead API does not carry it.

**3. Premium paying term:** for life, can the quote call send the PPT?

**4. Partner code:** your leads carry INSJITO; the vendor list gives Insurance JITO the code VICTRY. Which code is right?

I will share the key with you directly once you are ready to call it.

Regards,
Tanish

---
ask_check stamp: run 2026-12-14 - 4 asks, no ask matched a recorded answer (exit 0).
