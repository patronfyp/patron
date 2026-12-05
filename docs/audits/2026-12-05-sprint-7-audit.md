# Sprint 7 audit - 5 Dec 2026

Scope: backend and frontend on `develop` at `94194ea` (after Sprint 7: AI,
recommendations, match score, company view).
Method: the full test suites, `ruff`, `pip-audit`, `npm audit`, a scan of the
OpenAPI document for routes without sign-in, reading the new modules, and a
bundle build. No live attack run this time: the permission rules are covered by
tests (listed below). Nothing was changed; this is the list of what to fix.

## Verdict

The new work holds up. Every new endpoint needs sign-in, outsiders get a 404,
nothing private reaches the AI, and the list endpoints run a fixed number of
queries. The gaps are **dependencies, process and housekeeping**, not holes in
the design.

## What was checked and held

| Check | Result |
|---|---|
| Routes without sign-in | 77 operations, 11 open, all deliberate: register, login, refresh, LinkedIn start and callback, password reset (2), profile photos, company logos, invite preview, `/health` |
| Recommendations: an outsider, the wrong side, another company | 404 (tests in `tests/endorsements`) |
| A decline reason | only ever returned to whoever declined (tests) |
| The candidate's CV | readable by the endorser only while a request waits; closes after (tests) |
| What a company sees | submitted recommendations only; never the candidate's note, a decline reason or a status; interviewers read, others get 404 (tests) |
| What goes to the AI | no name, email or phone; asserted in the three AI test files (`test_job_ai`, `test_recommendation_ai`, `test_job_match`) |
| Prompt injection | user text is fenced in `<data>` tags; the answer must pass a Pydantic schema or it is retried once, then refused |
| AI cost control | cache first (a hit costs nothing), 30 a hour per user, 20 second timeout, no key gives a clean 503 |
| Query counts | tests assert the same number of queries whatever the size, on the recommendations list and on both company pages (recommendations and jobs) |
| Speed | the jobs board with scores is 21.7 ms against 24.5 ms before, on 50,000 jobs (ADR 0029) |
| Duplicates under a race | a partial unique index; two identical starts give one 409 |
| Raw SQL, secrets in logs | none new; the Groq key is read from settings and never logged |
| Backend | `ruff` clean; `pip-audit` reports no known vulnerabilities; 392 tests, all passing in CI on develop (`94194ea`) |
| Frontend | 352 tests, 348 pass (4 `authStore.test.js` failures only where jsdom has no `localStorage`; they pass in CI); `npm run build` passes |

## Findings, most important first

### High
1. **`react-router` has six advisories** (`npm audit`, high; `react-router-dom` moderate).
   Installed 7.18.2; a fix is available. Most are about server-side rendering, which
   we do not use, but the open redirect (GHSA-7m2v-44vx-v55w) and the `matchPath`
   ReDoS (GHSA-x8j4-g9rr-8j87) apply to a client app. Fix: `npm audit fix`, then lint,
   build and tests, in a small PR.

### Medium
2. **Two green PRs can break develop together** (it happened: #152 + #156, fixed by
   #157). Branch protection does not require a branch to be up to date. Fix: Sir turns
   on "Require branches to be up to date before merging" (admin setting). Until then,
   merge develop into the PR and rerun CI before merging.
3. **The AI cache grows without end** (`ai_results`). Every different input is stored
   for good. Harmless at this size (known and accepted in ADR 0027), but add a cleanup
   (for example, delete rows older than 30 days) before real traffic.
4. **The frontend is one 1.46 MB script (451 KB gzipped).** Vite warns about it. Split the
   routes with `React.lazy` in Sprint 15 (performance pass). The CV Builder will add
   a large editor, so split that one from the start.
5. **AI tool names in commits and PRs** (five times from the frontend: #153–#156,
   #162), against CLAUDE.md. The squash messages were rewritten each time; one
   co-author line remains in the history of `c8929b2` (#156), which we do not rewrite.
   Fixed going forward by GIT_WORKFLOW rule 11 and the Definition of Done item.
6. **One Groq key, in a local `.env`.** Fine for development (decision: Rafay), but it
   must be replaced before the demo or any deploy, and a different key used for each
   environment.

### Low
7. **Inline `style={{}}`: 24 uses** (14 at the last audit). Most in `SelectRolePage` (5)
   and `SettingsPage` (4). Move to CSS modules when those pages are next touched.
8. **Review follow-ups not yet done** (none blocks anything):
   - My recommendations lists only the first 20 (no Load more).
   - antd `Alert` `message` is renamed `title`.
   - `JobPicker` imports from `features/jobs`, and `jobs` imports from
     `features/recommendations`: an import cycle against the one-way rule.
   - "Write with AI" overwrites text the user already typed.
   - "Sent for their consent" says "Backend Engineer's company" (should be "the company").
   - `MatchInsightCard` keeps its answer when the route goes from one job to another
     (add `key={job.id}`); its 429 text says "today's" but the limit is per hour.
   - `saveCv` revokes its object URL too early; `role="listbox"` semantics on the pickers.
9. **Referral and pipeline rules are future work:** withdraw will stop once the company
   has acted (Sprint 12); decline is final for a job with no time window (ADR 0028 says
   this may be relaxed).
10. **Open from earlier audits, still true:** uploads on local disk (#112), emails sent in
    the request (#113), access tokens not revocable for 15 minutes, no end-to-end test.

## Suggested order

1. Finding 1 (dependency fix), 15 minutes, own PR.
2. Finding 2: ask Sir (one setting); finding 6 before any demo.
3. Findings 7 and 8 folded into Sprint 8 work that touches those files.
4. Finding 3 with the first deploy card; finding 4 in Sprint 15, and in the CV Builder
   from its first page.
