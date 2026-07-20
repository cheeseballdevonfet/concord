#!/usr/bin/env bash
# Render BUILD step - runs on Render's Linux build image only (never on the
# Windows dev box). Installs backend deps, builds the React SPA (Render's
# Python runtime also ships Node; versions pinned via PYTHON_VERSION /
# NODE_VERSION in render.yaml), and collects static files for WhiteNoise.
# migrate + seed_dev_data deliberately run in the START command instead
# (render.yaml): the runtime network guarantees the database is reachable,
# and both are idempotent so every wake-from-sleep boot is safe.
set -o errexit
pip install -r backend/requirements.txt
(cd frontend && npm ci && npm run build)
(cd backend && python manage.py collectstatic --noinput)
