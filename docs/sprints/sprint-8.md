# Sprint 8 — CV Builder · 5–7 Dec 2026 (planned 21 Dec – 3 Jan; closed early)

**Goal:** a candidate builds a CV from a template, keeps up to five versions,
downloads a PDF, and can show verified marks and recommendations on it.

**The goal is met.**

## Delivered
Backend and design (Rafay):
- #165 ADR 0030: the CV's data, versions, auto-save rule and PDF approach (#181)
- #166 CV table, up to 5 versions, auto-save with a conflict check (#182)
- #167 A new CV starts from the profile, with verified marks (#183)
- #168 Chosen recommendations on a CV (#184)
- #169 PDF export in three templates (#185)
- #170 A CV Builder CV attached to a recommendation request (#186)
- #171 AI: rewrite a passage, tailor a CV for a job (#187)

Frontend:
- #172 My CVs, template gallery, editor (#189) and the live A4 preview with
  section order and visibility (#193) — Rafay
- #173 Auto-save, undo, rename, duplicate, default and delete (#192) — Umair
- #174 Skills suggestions (backend #194, ADR 0031) and choosing
  recommendations (#195)
- #175 PDF download and the CV choice when asking (#196); Improve with AI and
  Tailor for a job (#197)
- #188 The Sprint 7 review follow-ups (#190, #191) — Umair

(#174 and #175 were Umair's cards; Rafay built them to keep the sprint moving.)

12 of 12 cards in the milestone are closed.

## Not delivered
- **#149 AI feedback on the uploaded CV** (could) — moved to Sprint 13. The
  CV Builder's "Tailor for a job" covers part of the need.
- **Mid-year evaluation demo prep and dry run** (planned here as a must) — not
  started. It has no card; it needs one, with a date.
- #176 (real skills, universities and companies data) is separate data work and
  was taken out of the sprint; nothing has been pushed for it yet.

## Beyond the plan
- **The tests were deleting real accounts.** They ran on the development
  database and start by emptying the users table, so signing in with LinkedIn
  brought onboarding back every day. Tests run on `patron_test` now (#198).
- A flaky test run turned `develop` red after a merge (antd timers firing after
  the test environment closed); fixed for all test files (#199).
- Downloads lost their file names because CORS hid `Content-Disposition`
  (#196).
- [Audit of the sprint](../audits/2026-12-07-sprint-8-audit.md).

## Numbers
- CI on `develop` at `52ab884`: 481 backend tests and 465 frontend tests, all
  passing.
- 88 API operations, 11 without sign-in (the same 11 as in Sprint 7).
- No known vulnerabilities (`pip-audit`, `npm audit`).

## Capacity
The sprint's cards were done in three days, almost all by Rafay with the
assistant; Umair delivered three PRs, Rohan none. The plan assumed about 84
person-hours spread across three people, so this pace says little about what
the team can do together, and the knowledge of the CV Builder sits mostly with
one person.

## Retro
- **Went well:**
  - The rules were written first (ADR 0030, 0031), so the frontend built
    against a settled API.
  - Trying features in a real browser found bugs the tests missed: a skills
    dropdown that never opened, downloads without names, a date range printed
    wrongly in the PDF.
  - Reviews found two real bugs in Umair's PRs before merge (#191, #192).
- **Did not:**
  - Stacked branches: five PRs built on each other conflicted one after another
    when squash-merged.
  - Tests on the shared development database destroyed data for days before
    anyone connected it to the onboarding.
  - Cards moved between people several times; one person did nearly all of it.
- **Change (one, with an owner):** every branch starts from `develop`, never
  from an unmerged PR. Owner: Rafay.
