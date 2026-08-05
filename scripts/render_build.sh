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
set -o errexit
pip install -r backend/requirements.txt
(cd frontend && npm ci && npm run build)
(cd backend && python manage.py collectstatic --noinput)
