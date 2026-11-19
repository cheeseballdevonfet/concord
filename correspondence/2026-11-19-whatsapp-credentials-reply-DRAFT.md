# WhatsApp to the group - credentials not working - DRAFT

> **STATUS: DRAFT, NOT SENT.** Tanish sends it in the group (seam (b)).
>
> **What each line rests on:**
> `2026-11-19-pooja-whatsapp-credentials-not-working-RAW.md`. Read on live,
> read-only, on Tanish's go, 2026-11-19 23:18 IST, no names printed: 15
> logins, 5 switched on, one Operations login last signed in today at 14:48.
> The migration package (taken 2026-11-17) carries the same 15 and replaces
> whatever logins production had. `changepassword` is Django's own command;
> new logins are section 11.5 of the technical documentation in the code.
>
> **ask_check, run 2026-11-19 on this text: 2 asks vs 502 recorded
> answers - no ask matched a recorded answer (exit 0).**

## The message (copy from the next line to the end)

Hi Pooja, the current Concord is fine: sign-in works there, and one of the team signed in on it today at 2:48 pm. So this looks like production.

@Srinivas, if you have loaded the migration file, production now has the same logins as the current Concord:
- The logins made on production before, such as System Admin, no longer exist.
- Only the 5 logins that are active on the current Concord work, each with its current Concord password.
- A forgotten password: from backend/, run python manage.py changepassword <username>
- A new login: section 11.5 of docs/handover/TECHNICAL_AND_FUNCTIONAL_DOCUMENTATION.md

If it still fails after that:

**1. Link:** please confirm this is on production, not the current link.

**2. Message:** what does the sign-in page say after you press Sign in? A screenshot is best.
