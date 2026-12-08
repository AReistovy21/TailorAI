#!/usr/bin/env bash
# Run on the server as root: update the code, migrate, build the client, restart.
# First time: see deploy/README.md (user, folders, env file, uv, node, pi).
set -euo pipefail
cd /opt/tailorai
sudo -H -u tailorai git pull --ff-only
cd backend
sudo -H -u tailorai /home/tailorai/.local/bin/uv sync --extra prod --frozen
grep -qE '^(SIGNUP_ALLOWED_EMAILS=.+|SIGNUP_REQUIRES_APPROVAL=(1|true|yes))' /etc/tailorai/backend.env || { echo "Set SIGNUP_REQUIRES_APPROVAL=true or SIGNUP_ALLOWED_EMAILS: sign-up would be open to everyone"; exit 1; }
for db in core lab; do
  sudo -H -u tailorai bash -c "set -a; . /etc/tailorai/backend.env; set +a; exec .venv/bin/alembic -n $db upgrade head"
done
docker build -q -t tailorai-sandbox:latest sandbox
cd ../frontend
# Same pnpm as the lockfile was made with; the container runs as the repo owner.
docker run --rm --user "$(id -u tailorai):$(id -g tailorai)" -e HOME=/tmp -v "$PWD":/app -w /app node:24 \
  sh -c "npx --yes pnpm@12.18.0 install --frozen-lockfile --config.strict-dep-builds=false && npx --yes pnpm@12.18.0 build"
rm -rf /var/www/tailorai/* && cp -r dist/. /var/www/tailorai/
systemctl restart tailorai-backend
cd ../deploy && docker compose up -d
