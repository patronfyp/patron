# Sprint 7 — AI + Recommendation Engine · 7–20 Dec 2026 (closed early, 5 Dec)

**Goal:** a candidate can ask a connection for a recommendation, anyone can
recommend a connection with their consent, and a company sees the
recommendations submitted for its jobs. AI helps with writing, and every job
shows how well it fits.

## Delivered
Backend (Rafay):
- #140 AI foundation: one LLM interface with a cache, a per-user limit and
  prompt safety (ADR 0027; Modules 10.1, 10.6)
- #143 Candidates ask a connection for a recommendation (5A; ADR 0028)
- #144 Anyone recommends a connection, with the candidate's consent (5B)
- #142 A match score on every job card, and why on request (ADR 0029)
- #147 Companies see the recommendations submitted for their jobs (5C.1)
- #164 The default Groq model is `openai/gpt-oss-120b` (the old default
  returned 404 on our account; found when testing against the real API)

Frontend (Umair):
- #141 Recruiters write a job description with AI
- #145 Recommendation screens: ask (#153) and recommend someone with the
  candidate's consent (#162)
- #146 Recommenders draft a recommendation with AI
- #161 Companies see recommendations: count column and job overview page
- #158 Match pill, ring and AI insight on jobs
- #148 AGILE_PLAN updated for Sprint 7

Every card in the milestone is closed (11 of 11). AI was checked against the
real Groq API once (a job description came back in the right shape).

## Not delivered
- **#149 AI feedback on the CV** — the planned stretch item; moved to Sprint 8
  with the CV Builder, where it fits better (it needs a CV worth reviewing).
- Nothing else slipped.

## Beyond the plan
- **develop broke for a short time** after #152 and #156 merged (each was green
  alone; together a renamed helper was missing). Fixed by #157. The lesson went
  into the process (see Retro).
- **Audit** of the sprint: [2026-12-05-sprint-7-audit.md](../audits/2026-12-05-sprint-7-audit.md).
- **Sprint 8 planned early:** the CV Builder moved up from Sprint 13 (#165–#176),
  and a rule against naming an AI tool in commit or PR text (GIT_WORKFLOW rule 11).

## Numbers
- Backend tests: 392, all passing in CI on develop. Frontend tests: 352 (348 pass; the 4
  `authStore.test.js` failures happen only on machines where jsdom has no
  `localStorage`, and pass in CI).
- The jobs board with scores: 21.7 ms against 24.5 ms before, on 50,000 jobs
  (ADR 0029).
- API: 77 operations in all, 11 without sign-in, every one deliberate (see the audit).

## Capacity
Planned for ~84 person-hours (AGILE_PLAN §3). Work started on 29 Nov, once
Sprints 5 and 6 closed, so the sprint closed 15 days before its end date. The
backend came first and the frontend followed it card by card; the slowest part
was merging, not writing (the same lesson as Sprint 3).

## Retro
- **Went well:**
  - The backend came first with its rules written down (ADR 0027–0029), so the
    frontend built against a settled API and nothing had to be redone.
  - Real checks, not only tests: the AI call against Groq found a dead default
    model, and a 50,000-job benchmark showed the match score costs nothing.
  - Review found a real gap before merge: withdraw did not yet cover a
    recommendation waiting for consent (#162).
- **Did not:**
  - Two green PRs broke develop together (#152 + #156). Branch protection does
    not yet require a branch to be up to date.
  - Commits and PR texts from the frontend carried an AI co-author line and
    footer five times (#153–#156, #162), against CLAUDE.md. The squash message
    was rewritten each time, but one co-author line stays in the history of
    `c8929b2` (#156).
  - No Figma access for the Claude sessions, so the company pages and the match
    UI were built from the issue text.
- **Change (one, with an owner):** before merging, a PR is brought up to date
  with develop and its checks rerun; Sir turns on "Require branches to be up to
  date before merging". Owner: Rafay (asks Sir).
