# Mail to Srinivas (reply all) - Concord project details - SENT

> **STATUS: SENT by Tanish, 2026-11-02, on his word ("i sent the other ones
> now"). The sent mail itself was not seen, so whether the zip went by Drive
> link is not on record.** Reply-all to Pooja's mail of 2026-11-02 5:15 PM
> (Srinivas, Rashi). The platform sent nothing.
>
> **ATTACH:** `docs/handover/TECH_STACK.md`.
>
> **SHARE BY DRIVE LINK, NOT ATTACHED:** `client_data/outbox/Concord source copy
> 2026-11-02.zip`, 9 MB. It holds .js files, which mail services commonly block
> inside a zip. Paste the link where marked.
>
> Tanish has no login to `insurance4life/beyondsure-concod`, so the zip is how
> the code reaches it. Built by `scripts/export_source_copy.py`.
>
> **What each line rests on:** `render.yaml`, `backend/requirements.txt`,
> `frontend/package.json`, `docs/handover/TECH_STACK.md`. Same code as the live
> build: `git diff 0d376b3 HEAD -- backend frontend render.yaml` empty apart from
> the export's own test; `/api/health/` read 2026-11-02. Tests run from a fresh
> unzip, 2026-11-02: 3,159 back end, 11 skipped (10 need rate books that are not
> in the copy, 1 reads an internal doc), 487 front end, typecheck, lint and build
> clean. It asks nothing, so no ask_check.

## Subject

Reply on Pooja's mail. The screenshot does not show the subject.

## Body

Hi Srinivas,

Here are the Concord details Pooja asked for. The full stack list is attached.

Tech stack
- Back end: Python 3.12, Django 5.2, Django REST Framework 3.17
- Front end: React 18, TypeScript 5, Vite 5
- Database: PostgreSQL when hosted, SQLite for local development
- Excel reading and writing: openpyxl
- Web server: gunicorn, with WhiteNoise for static files

Services
- Hosting: Render. One web service serves the API and the front end. It is on the free plan, so it sleeps when idle.
- Database: Render PostgreSQL, Basic-256mb plan, 1 GB storage, point-in-time restore over 3 days.
- Code and checks: GitHub, with GitHub Actions running the tests on each push to main.
- Integrations: one, the partner list API on your portal, read by a script. The app itself makes no outbound calls.
- Not used: email, SMS, payment or bank services, Docker, Redis, Celery or any scheduled job.

Code
- I do not have access to insurance4life/beyondsure-concod, so here is a copy of the code to push to it: [Drive link]
- The README inside has the two commands. The repository needs to be empty.
- It is the same code as the live build, 0d376b3 of 31 Oct 2026, and all tests pass on a fresh unzip: 3,159 back end with 11 skipped, and 487 front end.
- It starts as one commit. Earlier history, live data, passwords and internal notes are not in it.
- Database changes are Django migrations 0001 to 0052.
- The live app stays on its current hosting until we move it.

Regards,
Tanish
