# WhatsApp to the group - production logins - DRAFT

> **STATUS: DRAFT, NOT SENT.** Tanish sends it in the group (seam (b)).
> Copy ONLY the lines under the heading below, not the heading.
>
> **What each line rests on:**
> `2026-11-20-pooja-whatsapp-it-was-production-RAW.md` (it was production);
> `2026-11-19-pooja-whatsapp-credentials-not-working-RAW.md` (measured on
> live 2026-11-19, read-only: 15 logins, 5 switched on, 1 of them an Admin;
> the migration package carries the same and replaces production's own).
> `changepassword` is Django's own command; new logins are section 11.5 of
> the technical documentation in the code. Whether the file was loaded on
> production is NOT known - hence ask 1.
>
> **ask_check, run 2026-11-20: 2 asks vs 503 recorded answers, 1 flagged
> (ask 1), exit 1. Both cited lines were read and the ask kept:**
> - 2026-11-17-srinivas-migration-package-RELAYED.md:9 says functional data
>   alone is acceptable; its own remainder records that which file they
>   will load is not said. Ask 1 asks exactly that, and whether it is done.
> - 2026-08-07-engine-lock-pooja-approved-RECEIVED.md:57 ("Take june file
>   for now") is about the June test file in August. Unrelated.
> Ask 2 matched nothing; it repeats the unanswered ask 2 of 19 Nov.

## The message

Thanks Pooja. On production the logins depend on whether the migration file is loaded, so:

**1. Loaded:** @Srinivas, has the migration file been loaded on production, and which one, complete or selective?

If yes, production now has the same logins as the current Concord:
- The logins made on production before, such as System Admin, no longer exist.
- Only the 5 logins that are active on the current Concord work, each with its current Concord user name and password.
- A forgotten password: from backend/, run python manage.py changepassword <username>
- A new login: section 11.5 of docs/handover/TECHNICAL_AND_FUNCTIONAL_DOCUMENTATION.md

Pooja, please try your current Concord user name and password on production.

**2. Message:** if it still fails, what does the sign-in page say after you press Sign in? A screenshot is best.
