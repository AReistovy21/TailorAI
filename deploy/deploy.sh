#!/usr/bin/env bash
# Run on the server as root: update the code, migrate, build the client, restart.
# First time: see deploy/README.md (user, folders, env file, uv, node, pi).
set -euo pipefail
cd /opt/tailorai
sudo -u tailorai git pull --ff-only
cd backend
sudo -u tailorai /home/tailorai/.local/bin/uv sync --extra prod --frozen
set -a; . /etc/tailorai/backend.env; set +a
sudo -u tailorai --preserve-env /opt/tailorai/backend/.venv/bin/alembic -n core upgrade head
sudo -u tailorai --preserve-env /opt/tailorai/backend/.venv/bin/alembic -n lab upgrade head
docker build -q -t tailorai-sandbox:latest sandbox
cd ../frontend
docker run --rm -v "$PWD":/app -w /app node:24 sh -c "corepack enable && pnpm install --frozen-lockfile && pnpm build"
rm -rf /var/www/tailorai/* && cp -r dist/* /var/www/tailorai/
systemctl restart tailorai-backend
cd ../deploy && docker compose up -d
