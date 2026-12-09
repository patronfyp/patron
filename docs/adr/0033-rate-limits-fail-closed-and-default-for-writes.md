# ADR 0033: Rate limits that refuse when Redis is down, and a default for every write

- **Status:** accepted. Amends ADR 0021, whose "fail open" rule now applies only to limits that are not `strict`.
- **Date:** 2026-12-09
- **Decision by:** Rafay

## Context

A review of the whole application on 9 December (#220) found two gaps in the rate limits of ADR 0021.

- **Several writes had no limit at all:** company invites (each sends an email to a stranger), company creation, job creation and publishing, photo, CV, logo and verification-document uploads, profile saves, password change (where the current password can be guessed with a stolen access token), session refresh, and the invite-link endpoints. A script could send email in our name, fill the disk, or flood the database.
- **Every limit failed open.** If Redis went down, all of them silently stopped, including the ones that stop password guessing. Nobody would notice.

## Decision

1. **A `strict` flag on `Limit`.** When Redis cannot be reached, a strict limit answers 503 ("Please try again in a moment") and logs an error. Every other limit still lets the request through with a warning, as ADR 0021 decided. Strict limits are the ones that guard a password or make us do something for someone else: login, sign-up, password reset and change, verification codes, invites, company creation and uploads.
2. **One default for every write.** `get_current_user` counts each `POST`, `PUT`, `PATCH` and `DELETE` against `write-user` (300 a minute). It is above the busiest real action (CV auto-save, 120 a minute) and only stops a script. A new endpoint is limited without anyone remembering to; a specific limit makes it tighter.
3. **A test keeps it that way.** Every write route must be behind `get_current_user`, or be a listed public route that limits by address itself.
4. **No `REDIS_URL` still means limits are off**, for development and tests. Production must refuse to start that way (#221).
5. The limits and their numbers are in `docs/STANDARDS.md` 6.1.

## Consequences

**Positive**
- A Redis outage can no longer remove password-guessing protection unnoticed.
- Email, disk and database use by one account has a ceiling, whatever the client sends.
- A forgotten limit on a new endpoint is caught by the default, and by the test.

**Negative**
- **During a Redis outage nobody can log in or register** (503), until it is back. We accept this: the other choice is to allow unlimited guessing for as long as the outage lasts. Redis must therefore be kept running and watched once we deploy (#113, #114).
- Every write costs one more Redis round trip (about a millisecond).
- An upload limit is counted after the file has arrived, because the framework reads the body first. It protects storage and CPU, not bandwidth.
- The default of 300 a minute is generous. A very busy legitimate integration would need its own route.

## Alternatives considered
- **Fail open everywhere (ADR 0021)** - rejected for the strict limits: the failure is invisible and lasts as long as the outage.
- **Fail closed everywhere** - rejected: a Redis outage would then also stop searching and AI drafts, which cost nothing if skipped for a while.
- **A per-process fallback counter when Redis is down** - rejected: with several server processes each counts alone, so the real limit is a multiple and hard to reason about.
- **Counting in PostgreSQL** - rejected in ADR 0021: write load on the main database for every request.
