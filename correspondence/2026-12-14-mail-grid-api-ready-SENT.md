# Mail to Srinivas - the Grid API is ready - SENT

> **STATUS: SENT 2026-12-14 by Tanish** (his word: "mail and whatsapp
> message sent with appropriate attachments"). Attachments named in the
> draft: `docs/GRID_API_SPEC.md` and the clip
> `client_data/grid_api_demo/concord-grid-api-explainer.webm`. The sent
> copy itself is not on file; this is the text as drafted.
> The code is already on their repository (ac30e6d, pushed 2026-12-14).
> No key is sent: an Admin makes it on their own server.

**Subject:** Re: Request to Share Grid API for Beyond Platform - Online Retail Journey

Hello Srinivas,

Thank you for the lead and product APIs. The Grid API is built and tested
against them, and the code is on your repository (commit ac30e6d). The
spec and a short clip are attached: one POST per quote, a key in the
header, the answer is the partner's rate and commission, or "not
available" with a reason.

To switch it on:

1. Pull ac30e6d, run `python manage.py migrate`, rebuild the front end
   and restart. No new packages.
2. Set `BEYOND_API_TOKEN` on the server to your lead API token. Only the
   "Beyond leads" check screen needs it.
3. An Admin opens Grid API (left rail, under CONFIG), then the API keys
   tab, and makes the key your platform will call with.

We ran 1,200 of your live leads through it. Every lead with a plan got a
clean answer: 182 priced, the rest refused with a named reason. To price
more of them we need four things from your side:

**1. Business type:** can the quote call send FRESH, RENEWAL or PORTABILITY as its own field? The lead code ending is not enough to tell.

**2. OD premium:** for cars, can the quote call send the OD premium? The lead API does not carry it.

**3. Premium paying term:** for life, can the quote call send the PPT?

**4. Partner code:** your leads carry INSJITO; the vendor list gives Insurance JITO the code VICTRY. Which code is right?

Regards,
Tanish

---
ask_check stamp: run 2026-12-14 - 4 asks, no ask matched a recorded answer (exit 0).
