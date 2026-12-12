# ADR 0034: The refresh token in an httpOnly cookie, used once, ended by sign-out

- **Status:** accepted
- **Date:** 2026-12-10
- **Decision by:** Rafay
- **Supersedes:** ADR 0009. The access token still lives in memory only.

## Context

ADR 0009 kept the refresh token in `localStorage` because the backend returned it in JSON and had no cookies, and said to revisit once it did. The review of 9 December (#218) found the cost of that:

- The refresh token was a stateless 7-day JWT. Any script on the page could read it, and a copy worked for a week.
- There was **no logout on the server**. "Log out" only forgot the token in the browser; a copy kept working.
- The only way to end sessions was a password change.
- A token could be used again and again, so a stolen copy and the real one looked the same.

## Decision

1. **The refresh token is a random 256-bit string, not a JWT.** Only its SHA-256 is stored, in `refresh_tokens`. A database leak does not hand out sessions.
2. **It travels in one cookie, `patron_refresh`**: `HttpOnly`, `Path=/api/v1/auth` (sent only to the auth endpoints), `Secure` in production, `SameSite` from `REFRESH_COOKIE_SAMESITE` (default `lax`). It is never in a response body or an address. With "Keep me signed in" it lasts 7 days; without, it is a session cookie that goes when the browser closes, and refreshing keeps it so.
3. **A token works once.** Refreshing replaces it with the next one in the same *family* (one sign-in). A token shown again more than 10 seconds after it was replaced means a copy exists, so the whole family ends and the real user signs in again. Within 10 seconds it is two tabs refreshing at once: that request gets its own next token and nothing is ended. The row is locked while it is read, so concurrent requests are handled one after the other.
4. **Sign-out is real.** `POST /auth/logout` ends this browser's sign-in; `POST /auth/logout-all` ends every sign-in of the account. A password change or reset ends all of them in the same commit that changes the password.
5. **The cookie endpoints (`refresh`, `logout`) are for our app only.** They need the header `X-Requested-With: patron`, and an `Origin` that is in `CORS_ORIGINS` when one is sent. A form on another site can add neither.
6. **Where the app and the API live.** `SameSite=lax` works when both are on one *site*: `localhost` on two ports today, `app.example.pk` and `api.example.pk` later. If they were on different sites (two free hosting domains), the cookie needs `SameSite=none`, which is allowed only with `APP_ENV=production` (https), leaves the header and `Origin` checks as the only defence against forged requests, and is blocked by browsers that refuse third-party cookies. **Our own domain is therefore the plan**; until it exists, `lax` is right for development.
7. A user's expired rows are deleted when they sign in, so the table does not grow without end.

## Consequences

**Positive**
- A copy of the cookie cannot be read by a script, and a stolen copy that is used is noticed and ends.
- Logging out, and "log out everywhere", do what they say.
- A password change really ends every other session.
- The backend no longer depends on the frontend remembering to forget a token.

**Negative**
- **The frontend must change (#219):** send `credentials` and the header on `/auth/*`, stop keeping the refresh token, get the access token by calling `/auth/refresh` on load, and call `/auth/logout`. The API changed shape: login and password change return only the access token, and refresh takes no body. Backend and frontend must be merged together.
- **A script on the page can still act while the page is open** (it can call the API with the cookie attached). `HttpOnly` stops stealing the token and using it elsewhere, not acting in place. This is why the access token stays short (15 minutes) and the Content-Security-Policy work (#222 and deployment) still matters.
- One database read and write per refresh: once every 15 minutes for an active user.
- A browser that stays active never signs out by itself: the 7 days restart at each refresh. There is no absolute limit yet.
- "Log out everywhere" does not end access tokens already issued; they last up to 15 minutes.
- Two tabs refreshing together get separate tokens for a moment; one of them is never used and expires.

## Alternatives considered
- **Keep it in `localStorage` (ADR 0009)** - rejected: a script that runs on the page takes a credential that lasts a week.
- **A stateless JWT refresh token with a deny list** - rejected: it needs the database on every refresh anyway, and cannot notice a token being reused.
- **The refresh token in memory only** - rejected: every page reload would sign the user out.
- **Session cookies for everything (no access token)** - rejected: a much bigger change, and every request would then need forgery protection.
- **Storing the token as it is** - rejected: a database leak would be a list of live sessions.
