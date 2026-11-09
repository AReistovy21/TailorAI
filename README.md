# TailorAI
QuantLab (Jira project TAILOR), built by the software factory

## Backend (Flask)

```sh
cd backend
uv sync
uv run pytest
export FLASK_APP=quantlab QUANTLAB_SECRET_KEY=<random>   # QUANTLAB_DATABASE defaults to backend/instance/quantlab.db
uv run flask create-admin --email admin@quantlab.io --password 'Password123!'
uv run flask run
```

API: `POST /api/auth/login` (JSON `email`, `password`; sets an HttpOnly session cookie), `GET /api/auth/me`, `GET /api/catalog` (admin only: 401 when logged out, 403 for other roles).
Set `QUANTLAB_SESSION_COOKIE_SECURE=true` behind HTTPS.
