# Step report: P1b.1 to P1b.3 Auth rework (backend)

- **Step:** P1b.1, P1b.2, P1b.3 (P1b.4, the screens, waits for the owner's Figma designs)
- **Owner:** Claude Code (lead, steps `C`); review by `revisore` run with Sonnet (owner asked for no Opus 5.5 this time)
- **Branch / commits:** `feat/P1b-auth` branched from `test/p1-integration` (P1 is not merged into `new-scope` yet). P1b.1 `8fc3980`; P1b.2 tests `bd5432e`, code `c8ceab7`; P1b.3 tests `68024fc`, code `315a716`
- **Date:** 2026-11-22

## 1. What the step does

Signup now needs a password with 8+ characters, an uppercase letter and a special character, and the account stays unverified until the user types the 6-digit code emailed to them. Users can also sign in with Google or GitHub (OAuth 2.0 code flow with state and PKCE); an existing account is linked only when the provider says the email is verified. SAML is out of scope.

## 2. Test plan (written before the code)

| # | Kind | Test name | What it proves |
|---|------|-----------|----------------|
| 1 | endpoint | `test_signup_given_weak_password_returns_422_and_creates_nothing` (4 cases) | too short, no uppercase, no special, too long are refused |
| 2 | endpoint | `test_login_given_legacy_weak_password_is_not_policed` | the policy applies to new passwords only |
| 3 | endpoint | `test_signup_given_valid_payload_returns_202_sends_code_and_no_session` | no session before the code, one mail to the right address |
| 4 | endpoint | `test_verify_given_correct_code_verifies_and_signs_in` | the code opens the session and marks the account verified |
| 5 | security | `test_verify_given_wrong_code...`, `..._5_wrong_codes_blocks_even_the_right_one`, `..._expired_code...`, `..._already_verified_email...` | wrong, blocked, expired and unknown accounts never get a session |
| 6 | security | `test_login_given_unverified_account_returns_403_only_with_right_password` | login gate without leaking which accounts exist |
| 7 | security | `test_signup_given_unverified_email_resets_password_and_resends` | re-signup replaces the password: a pre-registered password does not survive |
| 8 | endpoint | `test_resend_*` (3) | new code replaces the old one; unknown and verified emails answer 204 and send nothing; 3 mails per 15 minutes |
| 9 | adapter | `test_signup_given_mail_outage_returns_503`, `tests/test_mail.py` (5) | SMTP adapter (STARTTLS, login), log fallback, build from settings, no secret in `repr` |
| 10 | endpoint | `test_providers_*`, `test_start_*` | provider list, redirect with state, PKCE challenge and cookie, unknown provider 404 |
| 11 | security | `test_callback_given_state_not_matching_cookie...`, `..._no_state_cookie...`, `..._replayed_state...` | login CSRF and replay are refused before the provider is called |
| 12 | security | `test_callback_given_unverified_provider_email_creates_nothing`, `..._existing_verified_account_links_the_same_user`, `..._unverified_signup_verifies_it_and_voids_its_password`, `test_login_given_oauth_only_account_rejects_every_password` | account linking rules and takeover protection |
| 13 | adapter | `tests/test_oauth_providers.py` (12) | Google and GitHub URLs, token exchange, userinfo, GitHub email choice, secrets hidden |

**Red evidence:** before P1b.1, `test_signup_given_weak_password...[no_uppercase]` and `[no_special]` returned `201` instead of `422` (`2 failed, 11 passed`). Before P1b.2, `31 errors: TypeError: create_app() got an unexpected keyword argument 'mailer'` (the feature did not exist). Before P1b.3, `ModuleNotFoundError: No module named 'app.core.auth.oauth_providers'`. For P1b.2 and P1b.3 the red is a missing-feature error, not a wrong assertion.

## 3. Endpoints created or changed

All in `contracts/P01.0.openapi.json` (the auth contract; P1b edits it instead of adding a file). Written by the lead, not by `agy` (deviation from the model-roles table, to be redone by `agy` if the owner wants).

| Method | Path | Auth | Request | Response | Errors |
|--------|------|------|---------|----------|--------|
| POST | `/api/auth/signup` | CSRF | `SignupRequest` (password policy) | `202 SignupPendingRead` `{email, verificationRequired}` (was `201 UserRead` + session) | `403 csrf_invalid`, `409 email_taken`, `422`, `429 too_many_attempts`, `503 mail_unavailable` |
| POST | `/api/auth/verify-email` | CSRF | `{email, code}` (6 digits) | `200 UserRead` + session cookie | `422 invalid_code`, `429 too_many_attempts` |
| POST | `/api/auth/resend-code` | CSRF | `{email}` | `204` always for unknown or verified emails | `429 too_many_attempts`, `503 mail_unavailable` |
| POST | `/api/auth/login` | CSRF | unchanged | unchanged | new `403 email_not_verified` |
| GET | `/api/auth/providers` | none | none | `200 {providers: ["google","github"]}` (only configured ones) | none |
| GET | `/api/auth/oauth/{provider}/start` | none | none | `302` to the provider, sets `oauth_state` cookie | `404 provider_not_found` |
| GET | `/api/auth/oauth/{provider}/callback` | state cookie | `code`, `state`, `error` | `302` to `<origin>/` with session, or `<origin>/login?error=<code>` | `oauth_state_invalid`, `oauth_failed`, `oauth_email_unverified` |

## 4. Component diagram (C3)

```mermaid
C4Component
  title P1b Auth rework, components

  Container_Boundary(core, "Backend: core") {
    Component(router, "auth/router.py", "Flask blueprint", "Parses requests, sets cookies, redirects")
    Component(service, "auth/service.py", "Python", "Signup, verify, resend, login rules")
    Component(verification, "auth/verification.py", "Python", "6-digit code: hash, TTL, attempt and send limits")
    Component(oauthsvc, "auth/oauth_service.py", "Python", "State, PKCE, account linking")
    Component(providers, "auth/oauth_providers.py", "Protocol + adapters", "Google and GitHub")
    Component(mail, "mail.py", "Protocol + adapters", "SMTP or log mailer")
  }
  System_Ext(smtp, "SMTP server", "Gmail or other")
  System_Ext(idp, "Google / GitHub", "OAuth 2.0")
  ContainerDb(db, "Core database", "PostgreSQL", "users, identities")
  ContainerDb(redis, "Redis", "Redis", "sessions, codes, states, counters")

  Rel(router, service, "calls")
  Rel(router, oauthsvc, "calls")
  Rel(service, verification, "uses")
  Rel(service, mail, "sends code")
  Rel(oauthsvc, providers, "uses")
  Rel(mail, smtp, "STARTTLS")
  Rel(providers, idp, "HTTPS")
  Rel(service, db, "reads/writes")
  Rel(oauthsvc, db, "reads/writes")
  Rel(verification, redis, "reads/writes")
  Rel(oauthsvc, redis, "reads/writes")
```

## 5. Checks run

| Command | Result |
|---------|--------|
| `.venv/Scripts/python.exe -m ruff check .` and `ruff format --check .` | passed |
| `.venv/Scripts/python.exe -m mypy --strict app` | no issues, 205 files |
| `.venv/Scripts/python.exe -m pytest` (`TEST_CORE_DATABASE_URL` on `core_test_p1b`), after the review fixes | 915 passed, 9 skipped |
| frontend checks | not run: no frontend change (P1b.4 pending) |

## 6. Files touched

`backend/app/core/auth/` (`models.py`, `schemas.py`, `service.py`, `router.py`, new `stores.py`, `verification.py`, `oauth_providers.py`, `oauth_service.py`, tests), `backend/app/core/` (`mail.py`, `errors.py`, `settings.py`), `backend/app/main.py`, `backend/conftest.py`, `backend/tests/test_mail.py`, migrations `0003_users_email_verified.py` and `0004_identities.py`, `contracts/P01.0.openapi.json`, `ROADMAP.md`.

## 7. Open points

- Not tried with real services: no SMTP server, no Google or GitHub client keys. Mail, token exchange and userinfo are tested with fakes only.
- The existing frontend still expects `201` + session from signup: signup in the current UI is broken until P1b.4.
- New env variables: `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `MAIL_FROM`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`. Redirect URI to register: `<ALLOWED_ORIGIN>/api/auth/oauth/<provider>/callback`.
- Without `SMTP_HOST` the code is written to the backend log (development only).
- `get` then `delete` of the OAuth state is not atomic (marked `shortcut:`); the cookie ties the state to one browser.

## 8. Review (`revisore` with Sonnet, not Opus; it did not run the tests)

Fixed in commits `e256b2f` (red tests) and the one after it:
- **High:** a second signup with the same unverified email overwrote the password, so an attacker could take the account when the victim verified. Now the first password stays and only the code is resent.
- **Medium:** the wrong-code counter is now incremented before the compare (atomic); resend and re-signup no longer reset it.
- **Medium:** `/resend-code` always answers 204 (limit hit, unknown email, mail outage), and the send limit is counted per email address.
- Tests: the replayed-state test now re-sets the cookie so only the server-side single use is tested; the old-code test no longer hides behind an `if`.

Not fixed, for the owner to decide:
- `POST /signup` still answers `409 email_taken` for a verified email, so signup reveals which emails have an account (same as before P1b). Fix would be a 202 plus an email to the owner.
- Argon2 timing differs between new, unverified and verified emails (only matters if the 409 goes away).
- OAuth state get-then-delete is not atomic (needs `GETDEL` in the store protocol); the cookie limits the impact.
- `/oauth/<p>/start` has no per-IP limit; an existing session is not dropped when another user signs in with a provider.

Not checked by the reviewer: migrations 0003 and 0004, `mail.py`, the Redis store, `test_oauth_providers.py`, the contract against the routes, the password-policy commit. The test suite covers the migrations and the contract.
