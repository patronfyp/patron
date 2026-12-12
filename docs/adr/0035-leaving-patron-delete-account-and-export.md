# ADR 0035: Leaving Patron - deleting an account and downloading your data

- **Status:** accepted
- **Date:** 2026-12-10
- **Decision by:** Rafay

## Context

Until now a user could not delete an account or get their data out; the Privacy page said to email us (#223). Patron's own model comment even said users are "deactivated, never deleted" so that endorsements keep pointing at them. A hiring platform holds personal data (CV, phone, documents, opinions about people), so a person must be able to leave and take their data (#224). The main question is what happens to what *other* people hold about the leaver: Recommendations and Referrals they wrote or received, connections, companies they own.

## Decision

1. **Deleting an account deletes the `users` row, in one transaction.** Every table that points at a user has `ON DELETE CASCADE` (sessions, roles, sign-in identities, profile, CVs, connections and requests, saved jobs, notifications, verification records, company membership, endorsements on both sides). Nothing about the person stays reachable. A test walks the database schema and fails if a table that references users still holds a row afterwards, so a table added later cannot be forgotten.
2. **Endorsements go on both sides.** A Recommendation or Referral the user wrote, and one written about them, is deleted. This departs from STANDARDS' preference for keeping an audit trail, on purpose: a Recommendation is the writer's personal statement about a named person and a Referral carries the candidate's CV choice and note; keeping either, "detached", would keep personal data of someone who asked for it to go. The other person loses that item from their account, and the Privacy page says so.
3. **Companies.** A member who is not the owner just leaves. If the user is an owner and another owner exists, nothing changes. If not, the member who joined first among recruiters and hiring managers becomes owner. If there is nobody, the company is deleted with its jobs (and the endorsements on those jobs), because a company nobody can run is not useful and keeping it would keep the leaver's name on it.
4. **Confirmation.** Deleting is permanent and a stolen access token lasts 15 minutes, so a session alone is not enough. An account with a password sends the password again; one with no password (LinkedIn only) types its own email. A wrong answer is `400`, not `401`, so the frontend does not take it for an expired session. The endpoint has its own strict limit, because it is also a way to guess the password.
5. **Order: database first, files after.** The row is deleted and committed, then the photo, CV, verification documents and (for a deleted company) the logo are removed from storage. If a file cannot be removed it is logged with its key and the request still succeeds: a stray file is better than an account that is half deleted. All sessions end because refresh tokens cascade; the response clears the refresh cookie.
6. **Export** is `GET /profile/me/export`, one JSON file of the person's own data: account, profile, CVs (with their content), connections (names and dates), endorsements written and received, verification records, saved jobs and notifications. It never includes the password hash, tokens, verification codes, uploaded files, or other people's email or phone. Limited to 3 an hour. A test lists every table that references users and requires each one to be exported or named in a list of "not exported, because ..." (credentials, sessions).

## Consequences

**Positive**
- The promise on the Privacy page is simple and true: delete means delete.
- One transaction, no soft-delete flags to forget in a query.

**Negative / limits**
- **Others lose records.** A candidate whose recommender leaves loses that recommendation; a company loses the referral and its history for a candidate who leaves. Accepted.
- **Notifications already sent to others may still contain the leaver's name** in their text (they are stored as written). Removing them would mean rewriting other people's notifications; we state the limit instead.
- A deleted company's jobs and the applications on them disappear, which affects other members who had only the interviewer role.
- There is no undo and no grace period; a "30 days to change your mind" window can be added later at the cost of keeping the data longer.
- The same email can sign up again afterwards as a new, empty account.

## Alternatives considered
- **Soft delete (`is_active = false`, scrub the profile), keeping endorsements detached** - rejected: personal text stays in the database, every query must remember to hide it, and it is not what "delete my data" means.
- **Keep endorsements, replace the name with "deleted user"** - rejected for the same reason: the recommendation text and the candidate's CV choice are the personal data.
- **Refuse deletion while the user owns a company** - rejected: it traps people. Handing over or closing the company is clearer.
- **Email-a-link confirmation instead of the password** - rejected for now: needs the real email provider (planned later); the password is something only the owner knows and works today.
