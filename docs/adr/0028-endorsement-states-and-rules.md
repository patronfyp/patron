# ADR 0028: Endorsement states and rules, starting with recommendations

- **Status:** accepted
- **Date:** 2026-11-29
- **Decision by:** Rafay
- **Amended:** 2026-11-30, #144 - the second way in (recommend someone, with
  the candidate's consent)
- **Amended:** 2026-12-03, #147 - what a company sees (5C.1)

## Context

Recommendations, Employee Referrals and Alumni Referrals share one
`endorsements` table with a `type` column (ADR 0019). This ADR records the
table, the states and the rules for recommendations. A recommendation can
start in either of two ways:

- **5A (#143):** a candidate asks a connection to recommend them for an open
  job.
- **5B (#144):** someone recommends a connection for an open job, unasked.
  It reaches the company only if the candidate agrees.

The referral sprints reuse the same table.

Five questions had to be settled:
- what each side sees;
- what happens after a "no";
- how long anything waits;
- who can take one back;
- how to stop duplicates.

## Decision

1. **Table.** `endorsements` holds:
   - `type`;
   - `initiated_by` (`candidate` for 5A, `endorser` for 5B);
   - `status`;
   - the job, candidate and endorser;
   - the candidate's `request_note` (up to 1,000 characters);
   - the `recommendation` (50 to 3,000 characters);
   - a private `decline_reason` (up to 500 characters);
   - `withdrawn_by`;
   - `expires_at`, `responded_at` and timestamps.

   Types and statuses are plain strings, like the other enums, so a new
   value needs no migration. #144 added `awaiting_consent` with none.
2. **States.**

   ```
   5A: requested --submit (endorser)--------> submitted
   5B: awaiting_consent --accept (candidate)--> submitted
   while waiting:
       --decline (whoever it waits on)--> declined   (final for this pair and job)
       --withdraw (either side)---------> withdrawn  (also from submitted)
       --7 days-------------------------> expired    (worked out when read)
   ```

   - A waiting endorsement waits on one person: the endorser for a request
     (5A), the candidate for consent (5B). Only they can move it on.
   - The other side gets a 404 for trying, as an outsider would.
   - The service rejects any other move with a 409.
   - **Nothing reaches the company before `submitted`.** In 5B that means
     only after the candidate agrees (5B.4).
   - The company's pipeline states (reviewed, interview, hired, rejected)
     come after `submitted` in Sprint 12.
3. **Who can start one.** Only between connections (Module 3), only for an
   open, unexpired job, and never with yourself. A check constraint in the
   database also refuses `candidate_id = endorser_id`.
4. **One per pair per job (5C.4).** A partial unique index on
   `(type, job_id, candidate_id, endorser_id)`, for rows not `withdrawn` or
   `expired`. It covers both ways in.
   - **A decline is final for that job, whoever declined.** Neither side
     can start again for that job, so a "no" can't be worn down.
   - **A withdrawal or an expiry frees the place.** The pair may start again.
   - If the place is held by the other way in, the error says what to do
     instead: "They've already asked you about this job: answer their
     request instead", and the reverse.
   - Two identical starts at once hit the index, and the second gets a 409.
5. **Expiry (5A.7): 7 days, worked out when read**, like jobs (ADR 0025).
   - Both waiting states lapse: `requested` and `awaiting_consent`.
     Unanswered consent would otherwise hold the pair's place for good.
   - A waiting row past `expires_at` shows as `expired` everywhere, filters
     included.
   - No background job runs.
   - `expired` is stored only when a new one replaces the old one, so that
     the old row frees its place in the index.
6. **What each side sees.**
   - A decline shows as "declined" to the other side, so they can move on
     instead of waiting seven days.
   - **The reason is only ever returned to whoever declined.** It is not in
     the other side's view, in lists, or in notifications.
   - The other side sees only "withdrawn", not who withdrew it.
   - Anyone else gets a 404, so they can't tell an endorsement exists.
   - If either person deactivates, the endorsement drops out of view.
7. **The candidate's CV (5A.4).** CVs are otherwise private to their owner.
   - The endorser can download it through `GET /recommendations/{id}/cv`,
     and only while a *request* waits for their answer.
   - Once they answer, it closes to them again.
   - It is sent with `Cache-Control: private, no-store`.
   - Recommending someone unasked (5B) gives no CV access: the candidate
     never asked for it.
8. **Withdrawal (5C.5).** Either side can withdraw while the endorsement is
   live: waiting (unexpired) or `submitted`. When the company pipeline
   arrives (Sprint 12), withdrawing will stop once the company has acted.
9. **Notices.** An in-app notification goes to the other side on every
   move, linking to `/recommendations/{id}`:
   - request, submit, decline and withdraw (5A);
   - recommend, accept, decline and withdraw (5B).

   The person who has to answer is also emailed: the endorser for a request
   (5A.3), the candidate for consent (5B.3). Seven days is too long to rely
   on the bell alone.
   - The candidate's note is never put in an email.
   - A failed email is logged and never undoes the action.
10. **Limits** (ADR 0021): 20 requests and 20 unasked recommendations a day
    per user. The two are counted apart.
11. **Reads.**
    - A list page is three queries whatever its size: count, rows with job
      and company, and people (from the connections service).
    - Indexes:
      - `(endorser_id, status)`
      - `(candidate_id, created_at)`
      - `(job_id, status)` for the company view (#147)
      - `withdrawn_by`
12. **API.** `/api/v1/recommendations`:
    - `POST /requests` (5A)
    - `POST /` (5B)
    - `GET ?as=candidate|endorser&status=`
    - `GET /{id}`
    - `GET /{id}/cv`
    - `POST /{id}/submit` (5A, endorser)
    - `POST /{id}/accept` (5B, candidate)
    - `POST /{id}/decline` (whoever it waits on)
    - `POST /{id}/withdraw` (either side)

    The table is generic; the URL names what users see. Referrals will get
    their own routes on the same table.
13. **What a company sees (5C.1, #147).**
    `GET /companies/me/jobs/{id}/recommendations` lists the recommendations for
    one of the company's jobs.
    - **Submitted ones only.** Waiting, awaiting consent, declined, withdrawn
      and expired never show, so a candidate is only ever shown to a company
      after they agreed (5B.4) or asked (5A). A recommendation withdrawn
      after it was submitted leaves the list.
    - **Each one shows** the recommender, the candidate, how the two know
      each other (professional, alumni or both, from their verified emails,
      ADR 0023), what was written, and when it was submitted. It never shows
      the candidate's note to the endorser, a decline reason, or a status.
    - **Who can read:** any member of the company, interviewers included
      (they read and never edit). Anyone else, another company's member
      included, gets a 404.
    - **Any job status:** open, closed and expired jobs alike, since a team
      may look back after hiring.
    - **Newest first, paged** (20, at most 50). A page is three queries
      whatever its size: the count, the rows, and the people. How each pair
      knows each other comes from one query for all of them
      (`connections.pair_types`), not one per row.
    - **A count on the company's job list** (`recommendation_count`): one
      grouped query for the page, served by `ix_endorsements_job_id_status`.
    - The route lives with the company's jobs, which already decide who may
      see a job; the endorsements module only answers for a job it is given.

## Consequences

**Positive**
- The rules that matter most (no self-endorsement, one live endorsement per
  pair and job, whichever way it started) hold in the database even if a
  service has a bug.
- Expiry needs no scheduler, and a lapsed endorsement never blocks a new
  one.
- A "no" is respected either way round: it reaches the other side without
  its reason, and can't be retried for the same job.
- A candidate is never put forward without agreeing.
- The referral types extend this table and state machine instead of
  starting again.

**Negative**
- Rows marked `requested` or `awaiting_consent` can sit in the table after
  they have lapsed. Every read must use the shared status filter, never
  compare `status` directly.
- A decline blocks the pair for that job for good. If that proves too
  strict, a time window (like connections' 30 days) can be added.
- Who may answer depends on `initiated_by`, so it is enforced in the service
  only. Each answering endpoint has tests for the wrong side.
- Withdrawal is checked in the service only. The pipeline's "company has
  acted" limit is a Sprint 12 change.

## Alternatives considered
- **Hiding declines, as connections do (ADR 0023)** - rejected: a
  recommendation is for a specific job with a deadline. Leaving the other
  side waiting for an answer that never comes costs them time on the job.
- **Starting again after a decline** - rejected: it turns a "no" into
  pressure.
- **Letting unanswered consent wait for ever** - rejected: it would hold the
  pair's place for that job indefinitely.
- **Separate accept and decline endpoints per way in** - rejected: one
  `decline` that checks whom the endorsement waits on is smaller, and
  clearer for the frontend.
- **A scheduled job to mark endorsements expired** - rejected: another
  moving part, and the read-time rule already works for jobs.
- **Showing the company every status** - rejected: a waiting request or a
  declined one is between the two people, and a company should only ever see
  a candidate who agreed.
- **Showing the candidate's note to the company** - rejected: it was written
  for the endorser, not for the hiring team.
- **Sharing the CV whenever the two are connected** - rejected: connecting
  isn't consent to share a CV. A request for a specific job is.
- **Separate tables per mechanism (ADR 0007)** - superseded by ADR 0019.
