# Security

What Patron protects, how, where in the code, and what it does **not** protect yet. Everything in the controls table was checked against the code on 11 December 2026 (Sprint 9); anything we could not honestly claim is in [Known gaps](#4-known-gaps).

Patron holds personal data (CVs, phone numbers, employment documents) and opinions about named people (Recommendations), so the stakes are higher than in a typical student project. The design rule behind most decisions: **a control must hold even if the browser, the frontend or a user is hostile; hiding a button is not security** ([STANDARDS §6](STANDARDS.md#6-security)).

Contents: [1 Threat model](#1-threat-model) · [2 Controls](#2-controls-and-where-they-live) · [3 Data we keep](#3-personal-data-and-leaving-patron) · [4 Known gaps](#4-known-gaps) · [5 Reporting a vulnerability](#5-reporting-a-vulnerability) · [6 Secrets and rotation](#6-secrets-and-rotation) · [7 Where the decisions are recorded](#7-where-the-decisions-are-recorded)

---

## 1. Threat model

Who could attack what, and what stops each.

| # | Threat | What an attacker wants | What stops it |
|---|---|---|---|
| T1 | **Account takeover** by guessing or stealing credentials | Sign in as someone, read their CV, send recommendations in their name | bcrypt passwords; login limited per email (5 / 15 min) and per IP; refusal when Redis is down for the limits that guard passwords; one uniform "Invalid email or password"; 15-minute access token in memory only; refresh token in an `httpOnly` cookie, used once, reuse ends the whole sign-in; "log out everywhere"; password change/reset ends all sessions |
| T2 | **Stolen session** (script on the page, leaked cookie, copied token) | Keep acting after the user left | Access token is never stored in the browser; the refresh cookie cannot be read by scripts; a replayed refresh token is detected and the family ends (ADR 0034); sensitive actions (password change, account deletion) ask for the password again |
| T3 | **Cross-site request forgery** | Make a logged-in browser call the API from another site | Cookie endpoints need `X-Requested-With: patron` and an allowed `Origin`; everything else uses a bearer token that a foreign site cannot attach; CORS allows only our origins |
| T4 | **Spam and fake content** (fake companies, mass requests, junk job posts) | Flood people with connection, recommendation or referral requests; fake employers | Every write is rate limited per user (a default for all of them, plus tighter limits on the abusive ones); company creation 3 / day; email invites 3 / day per address; job posting rules reject spam, duplicates and nonsense and cap open jobs and drafts; employment claims need a verified work email at the company's domain, or an uploaded employment letter (see the gap on letters in section 4) |
| T5 | **Abuse of authorisation** (reading or changing another user's or company's data) | See someone's CV, act for a company they are not in | The user comes from the token, never from the request; each service checks the person's company role or their part in the endorsement; CVs are readable only by the owner, or by an endorser while that person's request waits |
| T6 | **Data leaks** | Read personal data in bulk or by accident | No password, hash, token or code in any response (schemas have no such fields); responses are shaped by schemas, not models; uploaded files are served only through endpoints that check access (photos are public by design, under random names); logs never hold query strings, tokens or request bodies; the export contains only the person's own data |
| T7 | **Malicious upload** | Host or run a file, fill the disk | Type from the file's first bytes, not its name; only PDF, DOCX, JPEG, PNG; 5 MB cap; random stored names; uploads limited to 30 / hour; files are stored and returned as bytes with a fixed content type, never executed |
| T8 | **Abuse of the AI** (prompt injection, cost, leaking data to the model) | Make the model obey text inside a CV or job post; burn the API quota; send personal data to a third party | User text is fenced as data with ground rules; the answer must match a schema or is rejected; answers are cached; AI use is limited per user (30 / hour); only what the model needs is sent, never email, phone or full name (ADR 0027); nothing an AI drafts is submitted without the person saving it |
| T9 | **Injection** (SQL, script) | Run their own query or script | SQLAlchemy with bound parameters throughout; Pydantic validation on every input; React escapes output and the code never uses `dangerouslySetInnerHTML`; ruff's bandit rules (`S`) run in CI |
| T10 | **Unsafe deployment** (laptop settings on a real server) | Debug mode, open docs, plain-HTTP cookies, no limits in production | With `APP_ENV=production` the app refuses to start on unsafe settings; API docs are off; `/health` shows only `ok` |

## 2. Controls and where they live

| Area | Control | Where |
|---|---|---|
| **Passwords** | bcrypt with a per-password salt; 8–72 characters (bcrypt's limit); never logged or returned | `backend/app/core/security.py`, `backend/app/modules/auth/schemas.py` |
| **Access token** | JWT, HS256, 15 minutes, `type` claim checked so no other signed token works; tokens issued before a password change are refused | `backend/app/core/security.py`, `backend/app/api/deps.py` |
| **Refresh token** | Random 256-bit string, only its SHA-256 stored; `httpOnly` cookie scoped to `/api/v1/auth`; `Secure` in production; rotated on every use; reuse after 10 s ends the family; `logout` and `logout-all` | `backend/app/modules/auth/service.py`, `backend/app/modules/auth/cookies.py`, ADR 0034 |
| **CSRF** | `X-Requested-With: patron` plus `Origin` check on the cookie endpoints; CORS limited to listed origins and the headers we use | `backend/app/modules/auth/router.py`, `backend/app/main.py` |
| **Rate limits** | Redis counters per IP, email or user; limits that guard passwords refuse (503) when Redis is down, others allow; a default limit on every signed-in write; a test fails if a write route has neither | `backend/app/core/rate_limit.py`, `backend/app/api/deps.py`, `backend/tests/core/test_write_limits.py`, ADR 0021, ADR 0033, [STANDARDS §6.1](STANDARDS.md) |
| **Security headers** | `X-Content-Type-Options`, `X-Frame-Options: DENY`, HSTS, `Referrer-Policy: no-referrer`, `Permissions-Policy`, and a CSP of `default-src 'none'` on every API response | `backend/app/core/security_headers.py` |
| **Production guards** | Refuses to start with debug on, local or non-https origins, no Redis, console email, a short or placeholder `SECRET_KEY`; docs and OpenAPI off | `backend/app/core/config.py`, `backend/tests/core/test_production_settings.py` |
| **Email verification and reset** | 6-digit codes, HMAC-hashed with the secret key, expire, 5 attempts then dead; reset tokens single use; reset always answers 202, whether or not the email exists | `backend/app/modules/verification/service.py`, `backend/app/modules/auth/service.py` |
| **LinkedIn sign-in** | OAuth `state` is a signed, short-lived token also held in a cookie and compared on return; accounts are matched on LinkedIn's id, never on email | `backend/app/modules/auth/linkedin.py` |
| **Permissions** | Company roles (owner, recruiter, hiring manager, interviewer) checked in the service layer for every company and job action; endorsement parts (candidate, endorser, company) checked on every read and answer | `backend/app/modules/companies/service.py`, `backend/app/modules/jobs/service.py`, `backend/app/modules/endorsements/service.py` |
| **Verification of employment** | Work email at a company's domain confirmed with a code, or an employment letter (see gaps); invites are single use, random, stored hashed, and expire | `backend/app/modules/verification/`, `backend/app/modules/companies/service.py` |
| **Uploads** | Type from magic bytes, allow-list per use, 5 MB, empty files refused, random names, limited per user | `backend/app/core/uploads.py`, `backend/app/core/storage.py` |
| **Input rules** | Pydantic schemas with lengths and formats on every body; job text rules (spam, duplicates, caps) | `backend/app/modules/*/schemas.py`, `backend/app/modules/jobs/text_rules.py` |
| **AI safety** | One interface for every AI call: data fenced, schema-checked answers, cache, per-user limit, no personal identifiers sent | `backend/app/modules/ai/service.py`, ADR 0027 |
| **Account deletion and export** | Password asked again; one transaction removes the user and, by database cascade, everything that refers to it; files removed after; every session ended; a test walks the schema so a new table cannot be forgotten | `backend/app/modules/profiles/account_data.py`, `backend/tests/profiles/test_account_deletion.py`, ADR 0035 |
| **Logging** | Request id on every line; path only, never the query string (it can hold OAuth codes and reset tokens); no bodies | `backend/app/core/logging.py` |
| **Secrets in the repository** | `.env` files are git-ignored; `.env.example` has placeholders only; the app will not start with the placeholder key | `.gitignore`, `backend/.env.example`, `backend/app/core/config.py` |
| **Static analysis and tests** | ruff with bandit rules, a full test suite against a real PostgreSQL on every pull request, one review before merge, no direct pushes to `main` or `develop` | `.github/workflows/ci.yml`, [GIT_WORKFLOW.md](GIT_WORKFLOW.md) |
| **Code scanning** | CodeQL reads the Python and the JavaScript for dangerous patterns on every pull request, on pushes to `develop` and `main`, and weekly; results are in the repository's Security tab | `.github/workflows/codeql.yml` |
| **Dependency updates** | Dependabot checks npm, uv and the GitHub Actions weekly and opens one pull request for the minor and patch updates, and one for each major | `.github/dependabot.yml` |
| **Least-privilege CI** | The CI token can only read the repository; every action is pinned to a commit, not a tag, so a moved tag cannot change what runs | `.github/workflows/ci.yml`, `.github/workflows/codeql.yml` |

On 11 December 2026 `npm audit` and `uv audit` both reported no known vulnerabilities, after moving `vitest` (and its coverage plugin) to 4.1.12 and `mako` to 1.4.3. These were the three moderate advisories in the test tool and the Mako path-traversal advisory, which only affects Windows; all four are fixed, not accepted.

On 12 December 2026 the repository settings were switched on: Dependabot alerts and security updates, malware alerts, secret scanning with push protection, and private vulnerability reporting (section 5). Dependabot alerts: none open. CodeQL's first scan reported one finding, `js/xss-through-dom` in `frontend/src/features/onboarding/components/CompanyStep.jsx`. It is dismissed as a false positive: the value goes into an `<img src>` attribute (React does not turn it into HTML), it is a local `blob:` URL from the file the user chose or our own logo URL, and a `javascript:` URL does not run in an image.

Dependabot's major-version updates (vitest 5, eslint 10) and the Python group that includes SQLAlchemy 2.1 (which no longer installs `greenlet`, so the async database code fails) were postponed until after the 18 December code freeze.

## 3. Personal data and leaving Patron

- **Collected:** name, email, optional phone, profile, uploaded CV and CVs built in the app, photo, employment documents, connections, Recommendations and Referrals, saved jobs, notifications. The [Privacy page](legal/privacy.md) says the same in plain words.
- **Download:** `GET /profile/me/export` returns the person's own data as one JSON file, without password hash, tokens, codes, files or other people's contact details. A test fails if a new table holding a user id is neither exported nor explained.
- **Delete:** `DELETE /profile/me` deletes the account for good, including Recommendations on both sides (ADR 0035 explains why this departs from keeping an audit trail). A notification already sent to someone else may still contain the person's name.
- **Third parties that see data:** the AI provider (Groq) sees CV and job text with identifiers removed; the email provider will see addresses once real email is switched on (planned after the feature cards; today emails are printed to the console, which production refuses).

## 4. Known gaps

Honest list. Each has a reason and a plan; none is hidden.

| Gap | Why it is open | Plan |
|---|---|---|
| **No two-factor sign-in** | Needs an authenticator or SMS flow and recovery codes; out of scope for the FYP timeline | Documented here; TOTP is the first choice if the project continues |
| **No audit log** of who did what (sign-ins, role changes, deletions) | Application logs exist but are not a tamper-evident trail | Add an append-only `audit_events` table for sign-in, password change, role and company changes, deletion |
| **No virus scan on uploads** | Files are type-checked and stored as bytes, never executed, but not scanned | ClamAV (or a scanning API) before the file is stored, once deployed |
| **No backups or restore test** | No production database yet (deployment, #112–#114, is postponed) | Daily managed backups plus a restore drill when the database is hosted |
| **No monitoring or alerting** | Same: nothing is deployed | Error tracking and an uptime check at deployment; alert on a rise in 401, 429 and 5xx |
| **Email domain records** (SPF, DKIM, DMARC) | There is no domain and real email is not switched on yet | Set the records for the sending domain when the provider is configured |
| **Sign-up reveals whether an email is registered** (it answers "already exists") | A friendly message was chosen over anonymity; login and reset do not leak, and sign-up is limited to 5 / hour per IP | Replace with "check your email" once real email works |
| **Login of an unknown email is faster than a wrong password** (no hash is computed) | A small timing difference; mitigated by the login limits | Compute a dummy hash for unknown emails |
| **Employment letters count as proof while "pending", and nothing ever reviews them** | Referrer onboarding accepts a letter that has not been rejected, on the idea that a person reviews it later; no review screen exists, so none is ever rejected and anyone can upload any PDF as a letter | Build the admin review screen (the `admin` role exists), or stop counting pending letters and keep only the verified work email |
| **Photos are public by URL** | Deliberate, like a LinkedIn picture; names are random and unlisted | Keep, state in the Privacy page (done) |
| **Frontend security headers and CSP** | The static frontend host does not exist yet; the API already sends its headers | Set CSP and the same headers on the frontend host at deployment |
| **Access tokens already issued live up to 15 minutes after sign-out** | Stateless tokens cannot be recalled without a lookup on every request | Accepted; short lifetime is the control |
| **A script running on the page can still act while it is open** | `httpOnly` stops stealing the token, not acting in place | Strict CSP at deployment; keep dependencies updated |
| **Cookie assumes the app and API share a site** | No domain yet (ADR 0034 §6) | Own domain at deployment |
| **Local disk storage for uploads** | Fine for one server; not for several | Object storage at deployment, behind the same storage interface |

## 5. Reporting a vulnerability

Please do not open a public issue for a security problem.

1. **Preferred: GitHub's private vulnerability report** on this repository (Security tab → Report a vulnerability). It is switched on as part of #222; until then use email.
2. **Email** `privacy@patron.app` with the subject "Security". Say what you found, how to reproduce it, and what you think the impact is.

We will acknowledge within 3 days and tell you what we plan to do. This is a student project, so we cannot offer a bounty; we will credit you if you wish.

## 6. Secrets and rotation

| Secret | What it protects | If it leaks, or on rotation |
|---|---|---|
| `SECRET_KEY` | Signs access tokens, LinkedIn state, and keys verification-code hashes | Generate a new one (`python -c "import secrets; print(secrets.token_urlsafe(32))"`) and restart. Every access token and every pending email code stops working; people get a new access token from their refresh cookie, so most notice nothing. Do this at once if it was ever exposed |
| `DATABASE_URL` password | All data | Change the database password, update the setting, restart |
| `GROQ_API_KEY` | AI quota and spend | Revoke in the Groq console, create a new key, update the setting. The development key must be replaced before any demo or deployment |
| `LINKEDIN_CLIENT_SECRET` | LinkedIn sign-in | Regenerate in the LinkedIn developer portal, update the setting |
| `RESEND_API_KEY` (when email is on) | Sending email as Patron | Revoke and re-create in the provider, update the setting |
| Refresh tokens | A single sign-in | Stored hashed; "log out everywhere" or a password change ends them; to end every session for everyone, delete the rows in `refresh_tokens` |

Rules: secrets live only in environment variables or the local `.env` (git-ignored), never in code, issues, pull requests or chat. If a secret is committed by mistake, treat it as leaked: rotate it first, then remove it from the history.

## 7. Where the decisions are recorded

| Topic | Record |
|---|---|
| Security rules for contributors | [STANDARDS §6](STANDARDS.md#6-security) |
| Rate limits, and refusing when Redis is down | [ADR 0021](adr/0021-redis-for-rate-limiting.md), [ADR 0033](adr/0033-rate-limits-fail-closed-and-default-for-writes.md) |
| Sessions, refresh cookie, logout | [ADR 0034](adr/0034-refresh-token-cookie-rotation-and-logout.md) |
| AI safety | [ADR 0027](adr/0027-ai-behind-one-interface-with-cache-and-limits.md) |
| Leaving Patron | [ADR 0035](adr/0035-leaving-patron-delete-account-and-export.md) |
| Earlier reviews | [docs/audits/](audits/) |
