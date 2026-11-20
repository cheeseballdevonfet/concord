# WhatsApp to the group - production logins - SENT

> **STATUS: SENT by Tanish in the group, 2026-11-20, before 12:03 pm
> (Pooja quotes its opening line then; the exact time and the full sent
> text were not seen). Srinivas, 12:04 pm: the statement was NOT run - he
> added a forgot-password feature instead
> (`2026-11-20-group-whatsapp-production-first-use-RAW.md`). The platform
> sent nothing.**
>
> **REWRITTEN 2026-11-20** on Tanish's word ("keep all ... logins ... they
> gotta test the entire ... system .. they configure logins by themselves
> later on"). The first version told them only 5 logins work and how to
> manage the rest; this one gives the one statement that switches all on.
>
> **What each line rests on:** read from the built package (local, no live
> read), 2026-11-20: it carries all 15 logins; 5 personal ones are on; 10 are
> off as on live - the seed's six test logins (admin, finance, deepak, ops,
> rashi, viewer; the passwords in `seed_dev_data.py` DEMO_USERS still open
> them) and four with no password. A switched-off login answers "Invalid
> username or password". The statement is standard SQL on the table and
> column the package's own CREATE TABLE shows; NOT run on MySQL here.
> No passwords are written in this message.
>
> **ask_check, run 2026-11-20 on this text: 1 ask vs 503 recorded
> answers - no ask matched a recorded answer (exit 0).**

## The message

Thanks Pooja. @Srinivas, to get every login working on production, please run this once on the production database:

UPDATE core_user SET is_active = 1;

That switches on all 15 logins. Six of them are test logins, enough to test every role and the full approval chain: admin, finance, deepak, ops, rashi and viewer. Their passwords are in the code, in backend/core/management/commands/seed_dev_data.py under DEMO_USERS. Everyone's own login also works, with the same password as on the current Concord.

From there the logins are yours to manage. Before go-live, please change those six passwords or switch those logins off, since they are written in the code.

**1. Message:** if sign-in still fails after that, what does the page say after you press Sign in? A screenshot is best.
