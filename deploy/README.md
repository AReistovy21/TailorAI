# Deploy on one Linux server (AWS EC2 + RDS)

One origin, no cross-site cookies: Caddy serves the built client and proxies `/api` to the backend (gunicorn, systemd, port 5000 on localhost). Redis and Caddy run with `docker compose`. PostgreSQL is RDS (databases `core` and `lab`). The backend runs on the host so it can start the D3 sandbox containers with the host Docker.

## First time (as root on the server)
1. Packages: `docker.io docker-compose-v2 git postgresql-client` (the EC2 user-data installs them).
2. User and folders: `useradd -m -s /bin/bash -G docker tailorai`; `mkdir -p /opt/tailorai /var/lib/tailorai /var/www/tailorai /etc/tailorai /opt/pi`; `chown -R tailorai:tailorai /opt/tailorai /var/lib/tailorai /opt/pi`.
3. Code: a read-only deploy key of the repository, then `sudo -u tailorai git clone <repo> /opt/tailorai`.
4. `uv` for the `tailorai` user: `curl -LsSf https://astral.sh/uv/install.sh | sudo -u tailorai sh`.
5. Node 24 and the pinned pi: install Node (nodesource), then `cd /opt/pi && npm install @earendil-works/pi-coding-agent@1.8.0`.
6. Env file: copy `deploy/backend.env.example` to `/etc/tailorai/backend.env` (`root:tailorai`, mode 640) and fill it (DB password from Secrets Manager, a new `HF_TOKEN_KEY`, the invite list). `TRUSTED_PROXY_HOPS` must equal the number of proxies in front of the backend exactly (Caddy alone = 1): one too many lets a client fake its IP through `X-Forwarded-For` and dodge the per-IP limits (login, agent tokens); one too few puts every client behind the proxy's IP.
7. Service: `cp deploy/tailorai-backend.service /etc/systemd/system/ && systemctl daemon-reload && systemctl enable tailorai-backend`.
8. `cp deploy/Caddyfile` stays in `deploy/` (compose mounts it); then run `deploy/deploy.sh`.

## Every update
`sudo /opt/tailorai/deploy/deploy.sh` (pull, `uv sync --extra prod`, Alembic core and lab, build the sandbox image and the client, restart).

## Known limits
- Sign-up is closed to the emails in `SIGNUP_ALLOWED_EMAILS`; leave it empty only on a private network. The sign-up code goes to the log until `SMTP_*` is set (`journalctl -u tailorai-backend`).
- Over plain HTTP the cookies are not `Secure`: put a domain in the `Caddyfile` for TLS before real use.
- The `tailorai` user is in the `docker` group, which is root-equivalent on the host: the box must hold nothing else and be reachable only by SSM.

## Approving accounts

With `SIGNUP_REQUIRES_APPROVAL=true` every new account waits for you. On the server, as `tailorai` with the env loaded: `python -m scripts.approve_user` lists them, `python -m scripts.approve_user <email>` approves one. Turn the flag on in the same deploy as migration 0009: users who signed up before it have no approval, and a live session of theirs keeps working until it expires.
