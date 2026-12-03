# ADR 0029: Match score from profile and job fields, explained by AI on request

- **Status:** accepted
- **Date:** 2026-12-02
- **Decision by:** Rafay

## Context

Module 10.2 asks for a score for how well a job fits a candidate, with an
explanation of why. The score has to appear on every job card, on the board,
Saved and a company's page, so it is worked out for a page of 20 jobs at a
time. The explanation is only wanted for one job at a time.

What decides the design:
- An AI call per card would be slow, cost quota on every page, and give a
  different number each time the same page is opened (ADR 0027).
- A candidate's profile has skills, work mode, preferred places and a salary
  range. It has **no experience level or work history** (work history, #99,
  is on hold), and the job's level has nothing to be compared with.
- The product rule is real data only: no score is better than a made-up one.

## Decision

1. **The score is plain arithmetic, not AI.** `jobs/matching.py` works it out
   from the profile and the job's own fields. It is a pure function with no
   queries of its own, so it is cheap and always gives the same answer for the
   same inputs.
2. **Four parts, by weight:**

   | Part | Weight | Fit |
   |---|---|---|
   | Skills | 60 | The share of the skills the job lists that the candidate has (any case) |
   | Location | 15 | A remote job is anywhere. Otherwise the candidate's preferred place (their city if they named none) is part of the job's location, or the other way round |
   | Work mode | 15 | The same mode is a full fit; hybrid against on-site or remote is half; on-site against remote is none |
   | Salary | 10 | The ranges overlap. A missing end is open, as on the board's filter (ADR 0026) |

   The score is the weighted share of the parts that count, 0 to 100, with
   halves rounded up.
3. **A part with no data on either side is left out, not counted as a miss.**
   A candidate who named no place isn't marked down for location. A job with
   no salary has no salary part.
4. **No score at all, never a 0,** when the candidate has no skills or the job
   lists none. The other parts alone would say too little, and the skills are
   what the onboarding's Skills step promised would power the score. This
   also means recruiters, who have no skills, see none.
5. **Experience is not scored yet.** The profile has nothing honest to compare
   with a job's level, and a guess from the graduation year would be wrong for
   many people. When work history lands (#99), it becomes a fifth part.
6. **Where it appears.** `match` (a number or null) is a field on every job
   card: the board, Saved, a company's page and a job's own page.
   - The candidate's profile is read **once per request**, so a page of cards
     is three queries whatever its size (count, rows, profile), not one more
     per card. A test checks it stays flat as the page grows.
   - It is read with `profiles.get_profile`, which never writes, so reading
     the board never creates a profile row.
7. **The explanation is separate and on request.** `GET /jobs/{id}/match`
   returns the score, the skills the candidate has and lacks, and a short AI
   explanation (a summary, up to three strengths and up to three gaps).
   - It goes through `ai.service.ask()` (ADR 0027), kind
     `match_explanation`, so it is cached by its inputs and counted against
     the user's 30 AI calls an hour. A changed profile or job is a new
     question, so a stale explanation is never shown.
   - The screen asks for it with a button, not on opening a job. Otherwise
     only looking at jobs would use up the hour's AI calls that drafts and
     descriptions share.
   - The model is told the percentage and the skills behind it, and not to
     change or invent them. It is given the job's title, level, mode,
     location and up to 2,000 characters each of description and
     requirements, and the candidate's headline, skills, mode and places.
     **No name, email or phone.**
8. **When the AI can't answer,** the score and the skills still come back,
   with no explanation: the score never needed the AI. Over the AI limit is a
   429 on this endpoint only; the cards keep their scores.
9. **Not used to sort or filter yet.** "Best match" sorting and a minimum
   match filter on the board would need the score in SQL or a stored score.
   That is a separate decision.

## Measured

50,000 jobs at 500 companies, the first board page of 20, through the
service (not just the SQL), 40 runs each after a warm-up, in a transaction
that was rolled back:

| What | Median | Best |
|---|---|---|
| The page before (rows and cards, no score) | 24.5 ms | 18.8 ms |
| The page now (plus the profile lookup and scores) | 21.7 ms | 18.7 ms |
| The profile lookup alone | 1.1 ms | 0.9 ms |
| Scoring the 20 cards alone | 0.3 ms | 0.2 ms |

The score adds about 1.3 ms of work to a page (the lookup and the scoring),
which is below the run-to-run noise: the two pages' best times are 18.8 and
18.7 ms. A page is dominated by the board's existing count query, not by this.

## Consequences

**Positive**
- Every card has a score at no AI cost, instantly, and the same inputs always
  give the same number.
- The weights and rules are written down and tested, so a score can be
  explained and changed in one file.
- The AI's explanation can't contradict the score, because it is given it.
- Nothing personal reaches the model.

**Negative**
- Without experience, a senior and a student with the same skills score the
  same. Skills are also compared by exact name ("JS" is not "JavaScript"),
  so a score can read low for someone who has the skill under another name.
- Sorting the board by score needs more work (see decision 9).
- The weights are a judgement. They are in constants at the top of
  `matching.py`, and changing them changes every score at once.

## Alternatives considered
- **An AI score on every card** - rejected: a call per card per page, an
  answer that can change between visits, and the free tier gone in a few
  searches.
- **Scoring in SQL, in the board query** - rejected: it can't use an index
  anyway, it needs the profile joined into every page query, and the rules
  are harder to read and test than in Python. Worth revisiting only if the
  board needs to sort by score.
- **Stored scores, one per candidate and job** - rejected: a table that grows
  with candidates times jobs, and stale as soon as a profile or job changes.
- **Embedding similarity of the CV and the posting** - rejected: another
  service to run, and a number that can't be explained to the candidate.
- **Estimating experience from the graduation year** - rejected: it would
  invent a fact about people, against the real-data-only rule.
- **Loading the explanation when a job opens** - rejected: see decision 7.
