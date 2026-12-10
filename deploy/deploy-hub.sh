#!/usr/bin/env bash
# Run on the server as root: deploy the hub-main branch (orphan: fetch + hard checkout, no pull).
# Core database only; no sandbox image, no lab database.
# RESET_CORE=1 drops and recreates the "core" database first (asks to type "reset").
set -euo pipefail
cd /opt/tailorai
sudo -H -u tailorai git fetch origin hub-main
sudo -H -u tailorai git checkout -B hub-main origin/hub-main
cd backend
sudo -H -u tailorai /home/tailorai/.local/bin/uv sync --extra prod --frozen
grep -qE '^(SIGNUP_ALLOWED_EMAILS=.+|SIGNUP_REQUIRES_APPROVAL=(1|true|yes))' /etc/tailorai/backend.env || { echo "Set SIGNUP_REQUIRES_APPROVAL=true or SIGNUP_ALLOWED_EMAILS: sign-up would be open to everyone"; exit 1; }
grep -qE '^CREDENTIALS_KEY=.+' /etc/tailorai/backend.env || { echo "Set CREDENTIALS_KEY in /etc/tailorai/backend.env"; exit 1; }
if grep -qE '^CLAUDE_CODE_ENABLED=(1|true|yes)' /etc/tailorai/backend.env; then echo "CLAUDE_CODE_ENABLED must be off on the public server"; exit 1; fi
run() { sudo -H -u tailorai bash -c "set -a; . /etc/tailorai/backend.env; set +a; $1"; }
if [ "${RESET_CORE:-}" = "1" ]; then
  read -r -p 'This DROPS the core database. Type "reset": ' ok
  [ "$ok" = "reset" ] || exit 1
  systemctl stop tailorai-backend || true
  # Wipes the public schema of the core DB (keeps the database and its owner).
  run 'exec .venv/bin/python /opt/tailorai/deploy/reset_core_db.py'
fi
run 'exec .venv/bin/alembic -n core upgrade head'
cd ../frontend
docker run --rm --user "$(id -u tailorai):$(id -g tailorai)" -e HOME=/tmp -v "$PWD":/app -w /app node:24 \
  sh -c "npx --yes pnpm@12.18.0 install --frozen-lockfile --config.strict-dep-builds=false && npx --yes pnpm@12.18.0 build"
rm -rf /var/www/tailorai/* && cp -r dist/. /var/www/tailorai/
systemctl restart tailorai-backend
cd ../deploy && docker compose up -d
# The Caddyfile is a single-file bind mount: a checkout swaps the file and the running container keeps the old copy.
docker compose up -d --force-recreate caddy
