# Mail to Pooja and Srinivas (reply all) - Grid API for the Online Retail Journey - SENT

> **STATUS: SENT by Tanish, 2026-12-08, on his word ("both sent"). The sent
> mail itself was not seen. Cut short before sending on his ask ("what to
> send?").** Reply-all to her mails of 2026-12-03 14:25 and
> 2026-12-08 09:54 (Tanish, Rashi, Srinivas, Deepak). Sent as a mail: she
> asks for details to go to the IT team, on this thread.
>
> **What each line rests on, checked in the code 2026-12-08:** the only rate
> lookup is `GET /api/grids/resolve/?policy=<id>`
> (`views.RateResolvePreviewView`), which needs a policy already in Concord;
> REST_FRAMEWORK auth is SessionAuthentication only, no API keys. The engine
> runs gates before the resolver (motor OD/TP basis, transaction type,
> renewal hold), per `grids.resolve_rate_preview`'s docstring, so a shown
> rate can differ from the paid one. D-89: partners see estimated commission
> on their own login, so "who sees it" is not asked. The rate depends on the
> partner's slab (D-11), hence ask 2. Nothing in this changes a rate (seam a
> untouched); building the endpoint is Tanish's call.
>
> **ask_check:** see the stamp at the bottom.

**Subject:** Re: Request to Share Grid API for Beyond Platform - Online Retail Journey

Hi Pooja, Srinivas,

Concord has no grid API yet. We will build one: your quote goes in, the partner's estimated rate comes back.

Srinivas, need from you:

**1. Fields:** a sample quote request with all its fields.

**2. Partner code:** does every quote carry one?

Regards,
Tanish

---
ask_check stamp: rerun 2026-12-08 on the short text - 2 asks, no ask matched a recorded answer (exit 0).
