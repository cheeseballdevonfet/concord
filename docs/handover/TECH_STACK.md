# Concord - Technology Stack

Concord is one web application: a React single-page app served by a Django back end, on one
database. Version numbers below are the ones pinned in the repository.

## 1. Languages and runtimes

| Item | Version | Where it is set |
|---|---|---|
| Python | 3.12.1 | `render.yaml` (`PYTHON_VERSION`); CI uses 3.12 |
| Node.js | 22.13.1 | `render.yaml` (`NODE_VERSION`); CI uses 22 |
| TypeScript | ^5.6.2 | `frontend/package.json` |
| PowerShell, Bash | - | operator wrapper scripts (`scripts/*.ps1`); the build script and the git hook |

## 2. Back end framework and libraries

Runtime packages, pinned in `backend/requirements.txt`:

| Package | Version | Used for |
|---|---|---|
| Django | 5.2.15 | web framework, ORM, migrations, sessions, admin |
| djangorestframework | 3.17.1 | the JSON API under `/api/` |
| openpyxl | 3.1.5 | reading uploaded Excel files; writing .xlsx reports and documents |
| xlrd | 2.0.1 | reading insurer statements in the legacy binary `.xls` format |
| pyxlsb | 1.0.10 | reading insurer statements in the `.xlsb` format |
| dj-database-url | 3.1.2 | reading the database address from `DATABASE_URL` |
| psycopg[binary] | 3.3.4 | PostgreSQL driver |
| gunicorn | 26.0.0 | the web server process when hosted (Linux only) |
| whitenoise | 6.12.0 | serving static files and the built front end from Django |

Development only, in `backend/requirements-dev.txt` (which also installs the runtime list):

| Package | Version | Used for |
|---|---|---|
| tblib | 3.2.2 | lets the test suite run in parallel worker processes |

The Python standard library does the rest (csv, gzip, hashlib, json, decimal, urllib). There is
no other third-party Python package. pyxlsb is LGPL-3.0-or-later and xlrd is BSD; both are
used unmodified.

## 3. Front end framework, build and test tooling

From `frontend/package.json`. Versions are caret ranges; the exact installed versions are locked
in `frontend/package-lock.json` and installed with `npm ci`.

| Package | Version | Used for |
|---|---|---|
| react, react-dom | ^18.3.1 | the user interface |
| react-router-dom | ^6.26.2 | screen routing inside the single-page app |
| vite, @vitejs/plugin-react | ^5.4.8, ^4.3.2 | dev server and production build, with React support |
| typescript | ^5.6.2 | type checking (`tsc --noEmit`) |
| vitest | ^2.1.2 | unit tests |
| eslint, @eslint/js | ^9.11.1 | linting |
| typescript-eslint | ^8.8.0 | ESLint rules for TypeScript |
| eslint-plugin-react-hooks, eslint-plugin-react-refresh | ^5.1.0-rc.0, ^0.4.12 | React lint rules |
| globals | ^15.10.0 | global names for ESLint |
| @types/node, @types/react, @types/react-dom | ^22.7.4, ^18.3.11, ^18.3.0 | type definitions |

npm scripts: `dev`, `build` (type check, then Vite build), `typecheck`, `lint`, `test`,
`preview`. The dependency list has no UI component library and no charting library.

## 4. Databases and document storage

| Environment | Database | How it is chosen |
|---|---|---|
| Local development | SQLite, file `backend/db.sqlite3` | default when `DATABASE_URL` is not set |
| Hosted | PostgreSQL | `DATABASE_URL` is set (Render supplies it) |

- The schema is defined by Django migrations in `backend/core/migrations/` (0001 to 0052 at the
  time of writing).
- Hosted connections use a 10 second connect timeout and TCP keepalives.
- The app refuses to start if `DATABASE_URL` is set but empty, contains a placeholder, or parses
  without a name, host and user.
- Generated documents (payout advice, partner MIS, signed invoice) are stored as bytes in the
  database by default (`CONCORD_DOCUMENT_STORAGE=DB`). `FILESYSTEM` stores them under
  `backend/media/` instead. They are downloaded only through API routes that check the login.

## 5. Hosting and deployment

Defined by the Render blueprint `render.yaml`.

| Item | Value |
|---|---|
| Web service | one service named `concord`, runtime `python`, plan `free`. The free web service sleeps when idle; the first request after that takes about a minute |
| Build command | `bash scripts/render_build.sh` |
| Start command | `cd backend && python manage.py migrate --noinput && python manage.py bootstrap_users && gunicorn concord.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 120 --access-logfile -` |
| Database | `concord-db`, plan `basic-256mb` (256 MB RAM, 0.1 CPU, 1 GB storage, as noted in the file) |
| Database recovery | point-in-time restore over the past 3 days, and on-demand exports kept at least 7 days (as noted in the file) |

- Build script, in order: install `backend/requirements.txt`; `npm ci` and `npm run build` in
  `frontend/`; write the commit id to `backend/build_stamp.txt`; `collectstatic`.
- Start command, in order: apply migrations; run `bootstrap_users` (does nothing unless its
  variable is set); start gunicorn with 2 workers, 4 threads each, 120 second request timeout.
- One service serves both the API and the built front end from the same address.
- The database plan in `render.yaml` must equal the plan in the Render dashboard, because the
  blueprint manages that database.
- Continuous integration: `.github/workflows/ci.yml` (GitHub Actions) runs
  `python scripts/preship.py` on every push to `main` and on pull requests.

## 6. Authentication and security

| Item | How it works |
|---|---|
| Login | Django session cookie; HTTP Basic authentication is switched off |
| CSRF | Django CSRF cookie; the front end sends it back in the `X-CSRFToken` header on every write |
| Default API rule | every endpoint needs a signed-in internal user unless it says otherwise (`core.permissions.InternalSurface`) |
| Roles | Admin, Operations, Finance, Viewer, Partner (partner portal only) |
| Login throttle | 10 attempts per minute per address |
| Session length | 10 hours |
| HTTPS | when hosted on Render: redirect to HTTPS, secure cookies, debug forced off |
| Secret key | required whenever `DATABASE_URL` is set; local development has a fallback |
| Passwords | Django's four standard password validators and default hashing |
| Audit | every write goes to an append-only audit table |
| Django admin | at `/admin/`; view-only for money and state tables |

## 7. File formats handled

| Direction | File | Formats |
|---|---|---|
| In | monthly policy file | Excel `.xlsx`, read with openpyxl through a saved column layout |
| In | insurer statement | `.xlsx`; legacy binary `.xls`; `.xlsb`; CSV; tab-separated text (even when named `.xls`); any of these inside a gzip wrapper |
| In | rate book | Excel `.xlsx` (limit 8 MB) |
| In | partner list payload | JSON (file or request body) |
| In | signed payout advice | PDF only (limit 10 MB) |
| Out | reports, Master Payout export, partner MIS, payout advice | Excel `.xlsx` |
| Out | audit log export | CSV |

Refused, with a clear message: UTF-16 text; binary files; text with no tab or comma; a gzip
file that expands past 64 MB or is wrapped more than 3 times; an old Excel file that cannot be
read. The file type is read from the first bytes of the file, never from its name.

The two old Excel formats are read for insurer statements only, and give the same rows as the
same workbook saved as `.xlsx`. One limit: a date cell in an `.xlsb` arrives as Excel's serial
number, which no statement column Concord reads is.

## 8. Background work

There is none. No Celery, no Redis, no Docker, no message queue and no scheduler. Every action,
including the monthly calculation run, happens inside the web request that asked for it. The
hold-ageing sweep (`manage.py escalate_aged_holds`) is a command a person runs by hand.

## 9. External APIs and integrations

| Integration | Direction | How |
|---|---|---|
| Partner list API (`GET /api/vendors/list?page=N` on the client's own portal) | Concord reads it | a command-line script, `scripts/partner_api_pull.py`, using Python's `urllib`; the result is applied with `scripts/partner_api_sync.py` |
| Insurer commission statements | files in | uploaded by a person on the Reconciliation screen |

That is the only external API. The web application itself makes no outbound network calls. No
email back end is configured and no code sends email. There is no bank, payment gateway or SMS
integration. Notifications are shown inside the app only.

## 10. Developer tooling and quality gates

`python scripts/preship.py` runs every gate. Exit 0 means pass.

| Gate | What it checks |
|---|---|
| ascii | no new non-ASCII characters in authored files |
| syntax | every Python file compiles |
| freeze | the frozen calculation region of `engine.py` is unchanged (`scripts/freeze_region.py`) |
| audit_log | the stored audit-findings log is well formed (`scripts/audit_log.py`) |
| alias_declared | name mappings applied in the database are also declared in source |
| docs | the documentation set is consistent (`scripts/doc_consistency.py`) |
| behavior | the Django test suite passes (`scripts/behavior_gate.py`) |
| fix_proof | each changed source file is reverted in turn and the new tests must fail (`scripts/fix_proof.py`) |
| frontend | `npm run test`, `npm run typecheck`, `npm run lint` |
| audit | bug-class checks and count baselines (`scripts/audit.py`) |

Other tooling: a tracked git pre-commit hook (`scripts/git-hooks/pre-commit`, enabled with
`git config core.hooksPath scripts/git-hooks`) that runs the full gate and blocks a commit that
leaves tracked edits unstaged; ESLint; Vitest; the TypeScript compiler; the Django test runner.

## 11. Environment variables

Values are never stored in the repository.

| Variable | Read by | Meaning |
|---|---|---|
| `DATABASE_URL` | settings, scripts | address of the PostgreSQL database; unset means local SQLite |
| `CONCORD_SECRET_KEY` | settings | Django secret key; required when `DATABASE_URL` is set |
| `CONCORD_DEBUG` | settings | `1` turns debug on; forced off on Render |
| `CONCORD_ALLOWED_HOSTS` | settings | comma-separated list of allowed host names |
| `CONCORD_DOCUMENT_STORAGE` | settings | `DB` or `FILESYSTEM` (section 4) |
| `CONCORD_BOOTSTRAP_USERS` | `bootstrap_users` command | a JSON list of accounts to create at start; remove it after use |
| `CONCORD_BOOTSTRAP_FORCE` | `bootstrap_users` command | allows the command to reset accounts that already exist |
| `RENDER_EXTERNAL_HOSTNAME` | settings | set by Render; switches on the hosted security settings |
| `RENDER_GIT_COMMIT` | health endpoint, build script | set by Render; the commit the build came from |
| `PORT` | start command | set by Render; the port gunicorn listens on |
| `PYTHONUNBUFFERED` | start command | makes start-up output appear in the log at once |
| `PYTHON_VERSION`, `NODE_VERSION` | Render build | runtime versions |
| `DJANGO_SETTINGS_MODULE` | manage.py, scripts | always `concord.settings` |
| `PYTHONIOENCODING` | `scripts/db_backup.py` | set by the script itself so the dump is UTF-8 |
| `USERPROFILE` | hosted wrapper scripts | the Windows profile folder where the operator's database address file and backups are kept |

## Sources (for the maintainer)

- 1, 5: `render.yaml`, `scripts/render_build.sh`, `.github/workflows/ci.yml`.
- 2, 3: `backend/requirements.txt`, `backend/requirements-dev.txt`, `frontend/package.json`.
- 4: `backend/concord/settings.py`, `render.yaml`, `backend/core/migrations/`, `backend/core/documents.py`.
- 6: `backend/concord/settings.py`, `backend/core/permissions.py`, `backend/core/models.py`, `backend/core/admin.py`, `frontend/src/api/client.ts`.
- 7: `backend/core/misfile.py`, `recon.py`, `ingestion.py`, `grid_month_load.py`, `invoices.py`, `views.py`.
- 8: `backend/requirements.txt`, `render.yaml`, `backend/core/management/commands/escalate_aged_holds.py`.
- 9: `scripts/partner_api_pull.py`, `scripts/partner_api_sync.py`, `docs/PARTNER_DETAILS_API.md`, `backend/concord/settings.py`; a search of `backend/` for `requests`, `urllib`, `send_mail`, `smtplib` and `EMAIL_` found none.
- 10: `scripts/preship.py`, `scripts/git-hooks/pre-commit`, `.github/workflows/ci.yml`.
- 11: `backend/concord/settings.py`, `render.yaml`, `backend/core/views.py`, `backend/core/management/commands/bootstrap_users.py`, `scripts/db_backup.py`, `scripts/hosted_apply.ps1`.
