# Mail to Srinivas (reply all) - Concord project details - DRAFT

> **STATUS: DRAFT, NOT SENT.** Tanish sends it, reply-all to Pooja's mail of
> 2026-11-02 5:15 PM (Srinivas, Rashi). The platform sends nothing (seam (b)).
>
> **ATTACH:** `docs/handover/TECH_STACK.md`.
>
> **BEFORE SENDING:** open `github.com/insurance4life/beyondsure-concod` on the
> login that can see it and confirm it holds commit 0d376b3. Our login cannot
> see it, and the Code section below describes the repository Render deploys
> from. The commit lines also go stale on the next push.
>
> **What each line rests on:** `render.yaml`, `backend/requirements.txt`,
> `frontend/package.json`, `docs/handover/TECH_STACK.md`, `git rev-list`, and
> `/api/health/` read 2026-11-02. It asks nothing, so no ask_check.

## Subject

Reply on Pooja's mail. The screenshot does not show the subject.

## Body

Hi Srinivas,

Here are the Concord details Pooja asked for. The full list is attached.

Tech stack
- Back end: Python 3.12, Django 5.2, Django REST Framework 3.17
- Front end: React 18, TypeScript 5, Vite 5
- Database: PostgreSQL when hosted, SQLite for local development
- Excel reading and writing: openpyxl
- Web server: gunicorn, with WhiteNoise for static files

Services
- Hosting: Render. One web service serves the API and the front end. It is on the free plan, so it sleeps when idle.
- Database: Render PostgreSQL, Basic-256mb plan, 1 GB storage, point-in-time restore over 3 days.
- Code and checks: GitHub, with GitHub Actions running the checks on each push to main.
- Integrations: one, the partner list API on your portal, read by a script. The app itself makes no outbound calls.
- Not used: email, SMS, payment or bank services, Docker, Redis, Celery or any scheduled job.

Code
- Branch: main. Render deploys it on each push.
- Live build: commit 0d376b3, 31 Oct 2026.
- History: 616 commits since 3 Jul 2026, one author.
- Database changes: Django migrations 0001 to 0052.

Regards,
Tanish
