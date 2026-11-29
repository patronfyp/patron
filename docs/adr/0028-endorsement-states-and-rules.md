# ADR 0028: Endorsement states and rules, starting with recommendation requests

- **Status:** accepted
- **Date:** 2026-11-29
- **Decision by:** Rafay

## Context

Recommendations, Employee Referrals and Alumni Referrals share one
`endorsements` table with a `type` column (ADR 0019). This ADR records the
table, the states and the rules, starting with the first flow (#143,
Modules 5A, 5C.4, 5C.5): a candidate asks a connection to recommend them for
an open job. #144 adds the second path (5B, recommend someone with the
candidate's consent), and the referral sprints reuse the same table.

Five questions had to be settled:
- what each side sees;
- what happens after a "no";
- how long a request waits;
- who can take one back;
- how to stop duplicates.

## Decision

1. **Table.** `endorsements` holds:
   - `type`;
   - `initiated_by` (`candidate` for 5A, `endorser` for 5B), stored now so
     #144 needs no migration;
   - `status`;
   - the job, candidate and endorser;
   - the candidate's `request_note` (up to 1,000 characters);
   - the `recommendation` (50 to 3,000 characters);
   - a private `decline_reason` (up to 500 characters);
   - `withdrawn_by`;
   - `expires_at`, `responded_at` and timestamps.

   Types and statuses are plain strings, like the other enums, so a new
   value needs no migration.
2. **States** (5A):

   ```
   requested --submit--> submitted
       |--decline--> declined     (endorser; final for this pair and job)
       |--withdraw-> withdrawn    (either side; also from submitted)
       '--7 days---> expired      (worked out when read)
   ```

   - Only the endorser submits or declines.
   - The service rejects any other move with a 409.
   - The company's pipeline states (reviewed, interview, hired, rejected)
     come after `submitted` in Sprint 12.
3. **Who can ask.** Only a connection (Module 3), only for an open,
   unexpired job, and never yourself. A check constraint in the database
   also refuses `candidate_id = endorser_id`.
4. **One per pair per job (5C.4).** A partial unique index on
   `(type, job_id, candidate_id, endorser_id)`, for rows not `withdrawn` or
   `expired`.
   - **A decline is final for that job.** The candidate can't ask the same
     person again, so a "no" can't be worn down.
   - **A withdrawal or an expiry frees the place.** The pair may start again.
   - Two identical requests at once hit the index, and the second gets a 409.
5. **Expiry (5A.7): 7 days, worked out when read**, like jobs (ADR 0025).
   - A `requested` row past `expires_at` shows as `expired` everywhere,
     filters included.
   - No background job runs.
   - `expired` is stored only when a new request replaces the old one, so
     that the old row frees its place in the index.
6. **What each side sees.**
   - The candidate sees a decline as "declined", so they can ask someone
     else instead of waiting seven days.
   - **The reason is only ever returned to the endorser.** It is not in the
     candidate's view, in lists, or in notifications.
   - The other side sees only "withdrawn", not who withdrew it.
   - Anyone else gets a 404, so they can't tell an endorsement exists.
   - If either person deactivates, the endorsement drops out of view.
7. **The candidate's CV (5A.4).** CVs are otherwise private to their owner.
   - The endorser can download it through
     `GET /recommendations/{id}/cv`, and only while the request waits for an
     answer.
   - Once they answer, it closes to them again.
   - It is sent with `Cache-Control: private, no-store`.
8. **Withdrawal (5C.5).** Either side can withdraw while the endorsement is
   live: `requested` (unexpired) or `submitted`. When the company pipeline
   arrives (Sprint 12), withdrawing will stop once the company has acted.
9. **Notices.**
   - An in-app notification goes to the other side on request, submit,
     decline and withdraw, linking to `/recommendations/{id}`.
   - A request also emails the endorser (5A.3).
   - The candidate's note is never put in the email.
   - A failed email is logged and never undoes the request.
10. **Limit.** 20 requests a day per candidate (ADR 0021).
11. **Reads.**
    - A list page is three queries whatever its size: count, rows with job
      and company, and people (from the connections service).
    - Indexes:
      - `(endorser_id, status)`
      - `(candidate_id, created_at)`
      - `(job_id, status)` for the company view (#147)
      - `withdrawn_by`
12. **API.** `/api/v1/recommendations`:
    - `POST /requests`
    - `GET ?as=candidate|endorser&status=`
    - `GET /{id}`
    - `GET /{id}/cv`
    - `POST /{id}/submit`, `/decline` and `/withdraw`

    The table is generic; the URL names what users see. Referrals will get
    their own routes on the same table.

## Consequences

**Positive**
- The rules that matter most (no self-endorsement, one live endorsement per
  pair and job) hold in the database even if a service has a bug.
- Expiry needs no scheduler, and a lapsed request never blocks a new one.
- A "no" is respected: it reaches the candidate without its reason, and
  can't be retried for the same job.
- #144 and the referral types extend this table and state machine instead
  of starting again.

**Negative**
- Rows marked `requested` can sit in the table after they have lapsed.
  Every read must use the shared status filter, never compare `status`
  directly.
- A decline blocks the pair for that job for good. If that proves too
  strict, a time window (like connections' 30 days) can be added.
- Withdrawal is checked in the service only. The pipeline's "company has
  acted" limit is a Sprint 12 change.

## Alternatives considered
- **Hiding declines from the candidate, as connections do (ADR 0023)** -
  rejected: a recommendation is for a specific job with a deadline. Leaving
  the candidate waiting for an answer that never comes costs them the job.
- **Letting the candidate ask again after a decline** - rejected: it turns
  a "no" into pressure on the endorser.
- **A scheduled job to mark requests expired** - rejected: another moving
  part, and the read-time rule already works for jobs.
- **Sharing the CV whenever the two are connected** - rejected: connecting
  isn't consent to share a CV. A request for a specific job is.
- **Separate tables per mechanism (ADR 0007)** - superseded by ADR 0019.
