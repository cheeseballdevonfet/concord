#!/usr/bin/env bash
# Render BUILD step - runs on Render's Linux build image only (never on the
# Windows dev box). Installs backend deps, builds the React SPA (Render's
# Python runtime also ships Node; versions pinned via PYTHON_VERSION /
# NODE_VERSION in render.yaml), and collects static files for WhiteNoise.
# migrate + bootstrap_users deliberately run in the START command instead
# (render.yaml): the runtime network guarantees the database is reachable.
# HOSTED-REAL (s67): seed_dev_data is OFF the boot path for good - a wake
# must never reset real passwords or re-create demo fixtures; recreating a
# synthetic demo on an empty DB is a manual act (docs/HOSTED_REAL_RUNBOOK.md).
#
# LAUNCH-BLOCKERS (s71): the build also stamps WHICH COMMIT it built into
# backend/build_stamp.txt, which /api/health/ then serves. Every hosted act
# this week ends with "is the new build actually live?" and a 200 alone proves
# nothing. Render's own commit env var is preferred when present; `git
# rev-parse` is the fallback (Render checks the repo out with git), and
# 'unknown' is printed rather than guessed if neither is available.
set -o errexit
pip install -r backend/requirements.txt
(cd frontend && npm ci && npm run build)
printf 'commit=%s\n' "${RENDER_GIT_COMMIT:-$(git rev-parse HEAD 2>/dev/null || echo unknown)}" > backend/build_stamp.txt
(cd backend && python manage.py collectstatic --noinput)
