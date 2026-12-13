# ADR 0036: A recommendation shows on a profile only when its subject turns it on

- **Status:** accepted
- **Date:** 2026-12-13
- **Decision by:** Rafay

## Context

The profile review (#261) asked for the recommendations behind a person to be visible on their profile: they are what Patron is for. But a recommendation is one person's words about another, written for one job and read until now only by the two of them and that company (ADR 0030 lets the candidate choose which appear on a CV).

## Decision

1. **Off by default.** `endorsements.show_on_profile` is false for every row, old and new.
2. **Only the person it is about** can turn it on or off, and only for a submitted recommendation. A withdrawn one leaves the profile at once, whatever the switch says, because only submitted ones are ever listed.
3. **Counts are public, words are not.** The trust strip shows how many recommendations and referrals a person has received and how many connections; referral text is never shown on a profile.
4. **"Open to" follows the onboarding promise.** It is shown only while the person lets referrers find them, never to someone with a verified email at the same employer, and never includes salary.

## Consequences

- A new profile shows no recommendation text until its owner acts, so it looks emptier than it could.
- The writer is not asked again before their words become public on a profile; they agreed to write for the candidate, who already decides where it is shown (CV, company). If writers object, their consent can be added to the same switch.
- An employer check by verified email domain can be avoided by someone who has not verified their work email; the promise is as strong as verification.

## Alternatives considered
- **Show all submitted ones** - rejected: publishes text nobody chose to publish.
- **Reuse the CV's chosen list** - rejected: a CV is for one application and is private; a profile is public.
