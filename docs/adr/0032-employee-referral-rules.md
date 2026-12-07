# ADR 0032: Employee referral rules, and the company's response

- **Status:** accepted
- **Date:** 2026-12-07
- **Decision by:** Rafay

## Context

An Employee Referral is the second trust mechanism: someone who works at the
hiring company puts their name to a candidate. It shares the `endorsements`
table and state machine with recommendations (ADR 0019, ADR 0028). What makes
it a referral, and worth more to a company, is *who* may give one. This ADR
records those rules, and the company's answer to anything submitted, which is
brought forward from Sprint 12 so that sending something to a company leads
somewhere.

## Decision

1. **One table.** `type = 'employee_referral'`, with the same states
   (`requested`, `awaiting_consent`, `submitted`, `declined`, `withdrawn`,
   `expired`), the same 7-day expiry worked out on read, a final decline, and
   one live endorsement per pair, job **and type** (the existing index). A
   referral and a recommendation for the same job can both exist.
2. **Who can refer.** All of these, checked when it starts and again when the
   referrer submits or the candidate consents, since jobs change and so do
   employers:
   - the referrer has a **verified work email on the hiring company's domain**
     (subdomains count). An uploaded employment letter is not enough: nobody
     reviews letters yet;
   - the company allows employee referrals (`employees_can_refer`);
   - the job is open;
   - the two are connected, and it is not yourself.
3. **Both directions**, as with recommendations. A candidate asks and the
   employee writes; or the employee offers and the candidate must consent
   before the company sees anything.
4. **What is written:** a justification of 50 to 3,000 characters.
5. **Monthly limit.** The referrer's own `monthly_referral_limit` (5 by
   default, none if cleared). It counts the referrals they have written this
   calendar month (UTC), including ones later withdrawn, so withdrawing does
   not buy another. A new column `vouched_at` records when the referrer wrote.
6. **Reference code.** A short unique code such as `REF-7K3QF2`, given when the
   referrer writes, shown to the three parties (spec 6.6).
7. **Bonus eligibility (spec 6.9).** A recruiter marks a job as paying a
   referral bonus. A referral submitted to such a job is marked eligible at
   that moment and stays so if the job's setting changes later. Patron records
   the flag; it pays nothing.
8. **The company's response** applies to submitted referrals and
   recommendations: `company_status` is empty, `reviewed`, `shortlisted` or
   `rejected`.
   - Owners and recruiters set it; interviewers read. Another company gets 404.
   - It can move between the three (a mistake can be corrected), never back to
     empty.
   - The candidate and the referrer are told, in the app. No reason is
     recorded.
   - Once a company has responded, **neither side can withdraw** (ADR 0028,
     decision 8).
9. **CV.** As for recommendations: the referrer reads the candidate's CV only
   while a request waits for them.
10. **API.** `/api/v1/referrals`, mirroring `/api/v1/recommendations`; the
    company's list for a job returns both, each with its type.

## Consequences

**Positive**
- A referral means one thing: a person who verifiably works there vouched.
- The flows, notifications, privacy rules and tests of recommendations carry
  over.
- Something submitted now gets an answer, which is why people would come back.

**Negative**
- **A candidate needs a connection at the company.** Finding employees you do
  not know yet (the referrer settings for that already exist) is left for
  later, and the platform is harder to use while it is small.
- Companies are matched by one domain, so employees with a different email
  domain (subsidiaries, contractors) cannot refer.
- Someone who has left but still holds the old verification passes until the
  verification is renewed; there is no expiry on it yet.
- The bonus flag is only a record; disputes happen outside Patron.

## Alternatives considered
- **Accepting employment letters** - rejected until there is a review step:
  an unchecked upload would make a referral worth nothing.
- **Open requests to any employee of the company** - left for later: it needs
  its own consent and spam rules.
- **A separate referrals table** - rejected in ADR 0019.
- **Waiting for the full recruiter pipeline (Sprint 12) before any response** -
  rejected: until a company can answer, the product's loop does not close.
- **Counting only submitted referrals toward the limit** - rejected: offers
  and withdrawals would get around it.
