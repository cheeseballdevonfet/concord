# Pooja, two mails - share the Grid API with Srinivas (Online Retail Journey)

Source: one email screenshot holding both mails, transcribed by Claude on
2026-12-08, shared by Tanish. Nothing was sent by the platform.

Subject: Request to Share Grid API for Beyond Platform - Online Retail Journey

## Mail 1 - Thu 2026-12-03, 14:25

From: Pooja Shedge. To: Tanish, Tanish's mailbox, Rashi, Srinivas, Deepak.

> Hi Tanish,
>
> Please share the Grid API from Concord with Srinivas to enable live
> commission display for policies on the Beyond platform as part of the
> Online Retail Journey.
>
> Kindly let me know if you have any questions or require further
> clarification regarding this requirement.
>
> Regards,

## Mail 2 - Tue 2026-12-08, 09:54

From: Pooja Shedge. Same recipients.

> Hi Tanish,
> Please look into the above mail and share the required details with the
> IT team.
> Regards,

## Read (Claude, 2026-12-08, checked in the code)

- Concord has no Grid API to share. The nearest is `GET /api/grids/resolve/
  ?policy=<id>` (`views.RateResolvePreviewView`): it needs a policy already
  loaded in Concord, so it cannot price a quote, and it accepts a signed-in
  session only (`DEFAULT_AUTHENTICATION_CLASSES` = SessionAuthentication; no
  API keys).
- Live display needs a new read-only endpoint: quote inputs in, the rate from
  the active grid out, or "not available" where the run would hold. Plus a
  key for their server. It reads the resolver; it changes no rate.
- The shown figure can differ from what pays: the engine runs gates before
  the resolver (motor OD/TP basis, transaction type, renewal hold), per
  `grids.resolve_rate_preview`'s docstring. So it must be labelled
  indicative.
