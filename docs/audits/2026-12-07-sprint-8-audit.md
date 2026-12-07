# Sprint 8 audit - 7 Dec 2026

Scope: `develop` at `52ab884` (CV Builder, skills suggestions, test fixes).
Method: CI results on that commit, `ruff`, `pip-audit`, `npm audit`, the
OpenAPI document for routes without sign-in, and what the sprint's reviews and
browser checks found. No attack run this time.

## Verdict

The CV Builder holds up: only the owner can reach a CV, nothing a user types can
claim to be verified, user text is escaped in the PDF, and nothing personal in a
CV's basics reaches the AI. The weak points are **process, data and what is not
yet deployable**, not the design.

## What was checked and held

| Check | Result |
|---|---|
| Another user's CV: read, save, copy, delete, PDF, AI | 404 (tests) |
| A typed "verified" mark | 422; marks come only from confirmed emails (tests) |
| User text in the PDF | escaped; the renderer refuses every outside URL (tests) |
| Prompts for CV AI | no name, email, phone or links (test); prompts are on the server |
| Two tabs on one CV | 409 with the saved copy; one of two saves wins (tests) |
| Routes without sign-in | 11 of 88, all deliberate, unchanged |
| Dependencies | `pip-audit` and `npm audit --omit=dev`: nothing known |
| CI | 481 backend and 465 frontend tests pass; `ruff` clean |

## Findings, most important first

### High
1. **Nothing is deployed.** No one outside a developer's laptop can use the
   product, uploads are on local disk (#112), emails print to the console unless
   Resend is configured, and emails are sent inside the request (#113). The
   mid-year evaluation and any real user feedback depend on this (#114).

### Medium
2. **The vetted data is missing** (#176). Skills suggestions are empty on a fresh
   database until two people add the same skill, and universities for
   verification are a hard-coded list of six, so a student of any other
   university cannot get a verified mark by email.
3. **The Groq key is a development key** in a local `.env`. Replace it before a
   demo or deploy.
4. **Branch protection** still does not require a branch to be up to date with
   `develop` before merging (asked of Sir in Sprint 7).
5. **The frontend is one large script** (over 1 MB; Vite warns). Split by route,
   the CV editor first.
6. **Knowledge is concentrated.** Nearly all of the sprint was built by one
   person. Someone else should review and explain the CV Builder before the
   evaluation.

### Low
7. A failed auto-save is silent; only "Unsaved changes" stays. Auto-save also
   reads a stale "saving" flag, so in rare timing it can start a second save.
8. The skills box with suggestions is only in the CV editor, not yet on the
   profile or job forms.
9. Limits of the PDF, by design (ADR 0030): Urdu and other right-to-left text
   prints as boxes, and the preview's page breaks are estimates.
10. An offensive word added twice would be suggested as a skill (ADR 0031).
11. `JobPicker` imports from another feature with two `eslint-disable` lines.
12. On one developer laptop the frontend's default test pool does not start;
    CI is unaffected. The user manual has nothing on the CV Builder.

## Fixed during the sprint
- Tests emptied the development database (#198).
- A flaky run from timers after teardown (#199).
- Download file names hidden by CORS (#196).
- Pickers looping while loading, and an edit lost after Undo (#191, #192).

## Suggested order
1. Finding 1: a trial deployment, before building more.
2. Findings 3 and 4: a new key, and the branch setting.
3. Finding 2 as soon as #176's data arrives.
4. The rest with the work that touches those files.
