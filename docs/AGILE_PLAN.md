# Agile Plan — Patron

How we plan, split and track work between now and submission.

**Timeline:** 8 September 2026 → **15 May 2027** (~36 weeks)
**Method:** Scrum, trimmed for a three-person part-time team
**Scope:** Phase 1 MVP — Modules 1–11 (the core loop) from the feature
specification. Updated 15 Oct 2026, Sprint 3: Module 10 (AI) and 11
(Notifications) are in; Reputation moved out, alongside Module 16
(LinkedIn research), fraud ML, a PWA, and a full admin console — none are
part of Phase 1. See §9's MoSCoW table.
*(Module numbers match `PATRON_Features.docx`; updated 29 Nov 2026, Sprint 7 —
AI and Notifications had drifted to 9 and 10 in this file.)*

---

## Start here

Everything you need day to day, on one page.

### Who does what

| | Rafay | Umair | Rohan |
|---|---|---|---|
| **Primary** | Tech lead · reviews every PR · architecture · release | Documentation owner · feature code | Feature code · reviews |
| Writes code | yes | yes | yes |
| Writes docs | yes | **owns** SRS, ADRs, API docs, user manual | yes (feature-level docs) |
| Reviews PRs | **every PR** | Umair reviews Rohan's + Rafay's | Rohan reviews Umair's + Rafay's |
| Merges to `main` | yes | — | — |

Nobody is only-docs or only-code. All three write both.

### The rhythm

| When | What | How long |
|---|---|---|
| Every day | Standup — post 3 lines in the group chat | 5 min |
| Every other Monday | Sprint planning — pick the sprint's issues | 60 min |
| Every other Sunday | Sprint review + retro — demo, then what to change | 45 min |
| Continuously | PRs raised, reviewed, merged | — |

Sprints are **2 weeks**, Monday → Sunday.

### Daily standup format

Post this in the group chat every day. No meeting needed.

```
Yesterday: finished the login form validation
Today:     wiring the refresh-token interceptor
Blocked:   need the /auth/refresh endpoint merged first (PR #23)
```

If you are blocked, say so the same day. A blocker sitting quietly for three
days is the most expensive thing that can happen to a 36-week project.

### Where the work lives

| Thing | Where |
|---|---|
| Every task | a GitHub **Issue** |
| Sprint contents | a GitHub **Milestone** (`Sprint 1`, `Sprint 2`, …) |
| Current state of work | the **Project board** (Backlog → Ready → In progress → In review → Done) |
| The code | a PR linked to its issue |

One issue = one PR = one branch. If an issue needs three PRs, it was too big —
split it.

### The sprint at a glance

| Sprint | Dates | Focus |
|---|---|---|
| 0 | 26 Aug – 13 Sep | Setup, tooling, docs ✅ **done** |
| 1 | 14 – 27 Sep | Auth foundation — the reference module |
| 2 | 28 Sep – 11 Oct | Profile & account lifecycle |
| 3 | 12 Oct – 20 Nov | University/employer verification + notification core + recruiter onboarding *(ran long — see below)* |
| 4 | 21 – 23 Nov | Connection system + type tagging + people search |
| 5 + 6 | 24 Nov – 6 Dec | Job posting + job discovery ✅ **done** *(merged — see below)* |
| 7 | 7 – 20 Dec | ⭐ AI + Recommendation Engine |
| 8 | 21 Dec – 3 Jan | CV Builder (moved up from Sprint 13), mid-evaluation, docs catch-up |
| 9 | 7 – 20 Dec | ⭐ Employee Referral Engine + the company's response *(moved up from 4 – 17 Jan)* |
| 10 | 18 – 31 Jan | ⭐ Alumni Network & directory |
| 11 | 1 – 14 Feb | ⭐ Alumni Referral + Double-Verified flag |
| 12 | 15 – 28 Feb | Company / Recruiter dashboard |
| 13 | 1 – 14 Mar | CV Builder polish + buffer *(the builder itself moved to Sprint 8)* |
| 14 | 15 – 28 Mar | Notifications completion + integration hardening |
| 15 | 29 Mar – 11 Apr | Testing, accessibility, bug fixing |
| 16 | 12 – 25 Apr | UX polish + deployment + buffer |
| — | 26 Apr – 15 May | **Code freeze** — final docs, dry runs, defence |

⭐ = the three core differentiators. These cannot be cut.

---

## 1. Why Scrum, and which parts we actually use

### Why Agile at all

The specification has 15 modules and 100+ features. Nobody on this team has
built something this size before, so any estimate made today for March is
fiction. Agile's answer is to plan in two-week slices, show something working at
the end of each, and re-plan with what we learned.

The alternative — Waterfall — needs the whole design fixed up front. That only
works when requirements do not move. Ours already moved once: Module 7 (Alumni
Network) was added mid-way on the supervisor's request. Waterfall would have
meant redoing the plan; Agile means adding it to the backlog.

### What we keep and what we drop

Textbook Scrum assumes a full-time team of 5–9. We are three part-time students.
Copying it exactly would mean spending more time on ceremony than on code.

| Scrum practice | Us | Why |
|---|---|---|
| Sprints | ✅ 2 weeks | short enough to correct course, long enough to finish something |
| Product backlog | ✅ GitHub Issues | one list, prioritised |
| Sprint backlog | ✅ GitHub Milestone | what we committed to this sprint |
| Daily standup | ✅ **written**, in chat | a 15-min call every day costs 12 hours a sprint |
| Sprint planning | ✅ 60 min | |
| Sprint review | ✅ 45 min, includes demo | |
| Retrospective | ✅ folded into review | separate meeting is overkill at this size |
| Story points / velocity | ❌ | three people cannot calibrate points reliably; we size in days |
| Product Owner / Scrum Master roles | ❌ separate people | Rafay carries both — normal in a student team |
| Burndown charts | ❌ | the Project board already shows what is left |

> **For the viva:** if asked "did you follow Scrum?", the honest and stronger
> answer is: *"We followed Scrum's cadence and artefacts — sprints, backlog,
> planning, review, retrospective — and deliberately dropped story points and
> separate ceremonies because a three-person part-time team cannot support them.
> Here is what we did instead."* Claiming textbook Scrum you did not follow is
> the easier answer to attack.

---

## 2. Roles and responsibilities

### Rafay — Tech Lead

| Owns | Detail |
|---|---|
| Architecture | decides structure; keeps `STANDARDS.md` current |
| **Code review** | reviews every PR before it reaches `develop` |
| Release | merges `develop` → `main`, tags releases, runs the demo build |
| Backlog | writes and prioritises issues, runs sprint planning |
| Supervisor liaison | brings the plan and the demo to each meeting |
| Code | auth, cross-cutting concerns, anything that unblocks the others |

Reviewing every PR is the job that matters most here. It is how three different
styles stay one codebase, and how the other two learn fastest.

### Umair — Documentation Owner + Developer

| Owns | Detail |
|---|---|
| **SRS** | Features.pdf → a formal requirements document |
| **ADRs** | `docs/adr/` — one file per architectural decision |
| **API documentation** | FastAPI generates the OpenAPI schema; Umair writes the descriptions and examples that make it usable |
| **User manual** | screenshots + walkthrough, written as features land |
| Sprint reports | what was planned, what shipped, what slipped |
| Code | assigned feature modules, same as everyone |

Documentation is written **alongside** the feature, in the same sprint — never
saved for the end. A feature is not done until its documentation exists (see
Definition of Done).

### Rohan — Developer

| Owns | Detail |
|---|---|
| Feature modules | assigned per sprint |
| Reviews | reviews Umair's and Rafay's PRs |
| Test coverage | tests for the business rules in his modules |
| Feature docs | docstrings, endpoint descriptions, PR write-ups |

### Review pairing

Nobody approves their own PR. Rafay reviews everything; the other two cover each
other and Rafay.

| PR author | Reviewer |
|---|---|
| Rohan | Rafay (+ Umair if it touches shared code) |
| Umair | Rafay (+ Rohan if it touches shared code) |
| Rafay | Umair or Rohan |

---

## 3. Ceremonies

### Sprint planning — every other Monday, 60 minutes

1. Close the finished sprint's milestone; move anything unfinished back to the
   backlog (do **not** silently roll it forward)
2. Agree the **sprint goal** — one sentence
3. Pull issues from the backlog into the new milestone until the team is full
4. Assign an owner to each issue
5. Confirm every issue meets the Definition of Ready

**Capacity assumption:** roughly 12–15 focused hours per person per week, so
~75–90 person-hours per sprint. This is a guess until Sprint 1 finishes —
recalibrate at the Sprint 1 review using what actually got done.

### Daily standup — written, in the group chat

Three lines: yesterday / today / blocked. No call. If something is blocked,
whoever can unblock it replies the same day.

### Sprint review + retrospective — every other Sunday, 45 minutes

**Review (25 min)** — demo what works in a browser. Not slides, not
screenshots — the running app. If it cannot be demoed, it is not done.

**Retro (20 min)** — three questions:

| Question | Purpose |
|---|---|
| What went well? | keep doing it |
| What did not? | one concrete change, not a complaint |
| What will we change next sprint? | exactly one thing, with an owner |

Write the answers in `docs/sprints/sprint-<n>.md`. That file *is* the sprint
report the supervisor will ask for, and it takes ten minutes if written the same
day.

---

## 4. Sprint plan

Dependencies drive the order. Auth first, because nothing works without
identity. The endorsement engines need connections and jobs to exist first.

```
Auth (M1) ──┬──► Connections (M3) ──┬──► Recommendation (M5) ⭐
            │                       │
            ├──► Companies + Jobs ──┼──► Referral (M6) ⭐
            │         (M4/M8)       │
            └──► Verification ──────┴──► Alumni Referral (M7) ⭐
                 (1.10, 1.11)                    │
                                                 ▼
                                    Recruiter dashboard (M8)
```

### Sprint 1 — Auth foundation · 14–27 Sep

**Goal:** a user can register, log in, and reach a protected page.

| Item | Spec |
|---|---|
| `User` model + first Alembic migration | — |
| Register with email/password | 1.2 |
| Login, JWT access + refresh tokens | 1.13 |
| `get_current_user` dependency | — |
| Frontend: `features/auth/` — login and register pages | — |
| Frontend: protected routes, auth store, token refresh interceptor | 1.13 |
| Role selection at signup (Candidate / Company / Both) | 1.3 |

**Why this sprint matters most:** it creates the first real backend module and
the first real frontend feature. Whatever shape they take becomes the template
everyone copies for the next fifteen sprints. Rafay leads it; the other two
review closely and ask questions.

Also this sprint: create the ESLint boundary rules once `features/` and
`shared/` exist (STANDARDS.md §2.6).

### Sprint 2 — Profile & account · 28 Sep – 11 Oct

**Goal:** a user has a complete, editable profile.

| Item | Spec |
|---|---|
| Institutional profile fields (university, degree, year, employer) | 1.4 |
| Public profile page | 1.6 |
| Profile edit | 1.7 |
| Account settings — password change, preferences | 1.8 |
| Email verification (OTP or magic link) | 1.9 |
| Password reset via emailed token | 1.12 |
| Profile completion wizard | 1.5 |

### Sprint 3 — Verification + notification core · 12 Oct – 20 Nov

> **Re-planned 21 Nov.** Planned for 12–25 Oct; it ran to 20 Nov with the
> carry-overs, the Sprint 3 review follow-ups (#92, #93), recruiter onboarding
> (#69) and the Redis / email groundwork (#110, #111). Sprint 4 starts 21 Nov,
> and Sprints 5 and 6 are merged so Sprint 7 onwards keeps its dates.

**Goal:** a user can prove a university or employer affiliation.

| Item | Spec | Status (15 Oct) |
|---|---|---|
| University verification — email domain or document upload | 1.10, 7.2 | done — #64 |
| Employer verification — corporate domain or document upload | 1.11, 6.1 | done — #64 |
| File upload handling (type, size, storage) | — | done — #64 |
| Notification core — bell, unread count, mark read | 11.1, 11.2, 11.6 | done — #78, #81 |
| Onboarding wizard finished — remaining fields, "All set" screen | 1.5 | done — #65 |
| **Carried over from Sprint 2:** public profile page, profile edit | 1.6, 1.7 | done — #88 |
| **Carried over from Sprint 2:** account settings — password change | 1.8 | done — #83 |
| Referrer onboarding (own wizard) | — | done — #87 |
| Sign-in and create-account forms match Figma field by field | 1.2, 1.13 | done — #91 |

Verification gates Referral and Alumni Referral eligibility, so it has to exist
before those engines. Manual admin review of documents is deferred (Module 13);
for now verification is by email domain, with uploads stored and marked pending.
Everything above except the two carry-over rows and referrer onboarding landed
in the first three days of the sprint, ahead of schedule — see the Sprint 2
report for why it slipped from there instead of Sprint 2.

**Recruiter onboarding** (own wizard), first planned here, landed later in
the extended sprint: companies (#103), invites (#108), jobs and the 4-step
wizard (#109), Team step (#115), Hiring step (#116) — #69 is done. The Sprint 3
review follow-ups landed too: job title on the public profile (#92) and
referrer fields on Edit profile (#93).

### Sprint 4 — Connections · 21 – 23 Nov

**Goal:** users have a network, and the system knows what kind of relationship
each connection is.

| Item | Spec | Card |
|---|---|---|
| Send / accept / decline connection requests | 3.1, 3.2 | #119 (backend), #122 (UI) |
| Connections list — paginated, searchable | 3.4 | #119, #122 |
| Remove connection, connection count | 3.7, 3.8 | #119, #122 |
| **Connection type tagging** — Professional / Alumni / Both | **3.9** | #119 (ADR 0023) |
| Mutual connections | 3.5 | #119, #122 |
| People search — name, job title, company, university | 3 | #120 (backend, ADR 0024), #123 (UI, should) |
| App shell — sidebar, top navigation, simple home | — | #121 |

3.9 is the critical one — it decides which endorsement types are possible
between any two people. Everything in Sprints 7, 9 and 11 reads it.

Three days is short because Sprint 3 ran long; the backend (#119, #120) was
built first so the frontend cards had a real API from day one. If #123 doesn't
fit, it moves to Sprint 5 + 6.

### Sprint 5 + 6 — Job posting + job discovery · 24 Nov – 6 Dec ✅ **done**

**Goal:** a verified company can post a job, and a candidate can find a
relevant job and see who could vouch for them.

Two planned sprints merged into one so the endorsement engines keep their
dates. That worked because part of the job-posting half already existed from
recruiter onboarding (#69): the company model and its domain verification, and
draft jobs. Job discovery fit too, so nothing overflowed into Sprint 8.

**Job posting** (planned as Sprint 5)

| Item | Spec | Status |
|---|---|---|
| Company model | 8.1 | done — #103 (ADR 0020) |
| Company profile page | 8.1 | done — #133 |
| Companies post, close and expire a job (backend) | 4.1, 4.7 | done — #129 |
| Post a job — full form, company job dashboard (frontend) | 4.1, 4.10 | done — #131 |

**Job discovery** (planned as Sprint 6)

| Item | Spec | Status |
|---|---|---|
| Search, filter and save jobs (backend) | 4.2, 4.3, 4.4, 4.6 | done — #130 |
| Job listing feed, detail page, save a job (frontend) | 4.2, 4.5, 4.6 | done — #132 |

Full-text search and the multi-filter (location, salary, type, level, skills)
landed as part of #130, not as their own cards.

### Sprint 7 — ⭐ AI + Recommendation Engine · 7–20 Dec

> **Renamed 29 Nov.** Module 10 (AI) landed in this sprint alongside the
> Recommendation Engine, not its own sprint — the AI foundation (#140) exists
> so the job-description and recommendation-draft features have something to
> call, and both depend on this sprint's own features (a job, a
> recommendation) existing first.

**Goal:** anyone in a candidate's network can vouch for them, both
directions, and an AI draft helps start a job posting or a recommendation.

| Item | Spec | Issue |
|---|---|---|
| AI foundation — one LLM interface, cache, limits, prompt safety (backend) | Module 10 | done — #140 (ADR 0027) |
| Candidates ask a connection for a recommendation (backend) | 5A, 5C.4, 5C.5 | done — #143 (ADR 0028) |
| Anyone recommends a connection, with the candidate's consent (backend) | 5B | #144 |
| Recommendation screens — ask, recommend, review, consent, track | 5A, 5B, 5C.2 | #145 |
| Recommenders draft a recommendation with AI | 10.3 | #146 (depends on #140, #145) |
| Companies see the recommendations submitted for their jobs | 5C.1 | #147 |
| Recruiters write a job description with AI | 10.5 | #141 (depends on #140) |
| Candidates see how well they match each job | 10.2 | #142 |
| Candidates get AI feedback on their CV and suggested skills | 10.1, 10.6 | #149 — stretch; moves to Sprint 8 if it doesn't fit |
| This plan kept current | — | #148 |

The full status pipeline after "submitted" (5C.2's later states) and 5C.3 are
out of scope here — see "Deferred past this sprint" below.

**Deferred past this sprint**, to keep Sprint 7 to what the dependency chain
above actually needs this sprint:

| Spec | Moves to |
|---|---|
| 5C.3 | Sprint 12 (recruiter dashboard — with #147's later statuses) |
| 10.4 | Sprint 9 (its own engine — Employee Referral) |
| 10.9 | Sprint 11 (its own engine — Alumni Referral) |
| 10.7 | Sprint 13 (with CV Builder) |
| 10.8 | Sprint 8, if time allows |

### Sprint 8 — CV Builder + mid-evaluation · 21 Dec – 3 Jan

**Goal:** a candidate builds a CV from a template, keeps up to five versions,
downloads a PDF, and can show verified marks and recommendations on it.

The CV Builder moved here from Sprint 13 (decision by Rafay, 4 Dec): the AI and
Recommendation work already depends on a real CV, and the match score and the
recommendation review (5A.4) are better with one. University finals and
holidays still fall in this sprint, so the order inside it is by MoSCoW.

| Item | Spec | Priority |
|---|---|---|
| ADR 0030, CV data model, PDF approach (#165) | 2 | must |
| CV table, versions, auto-save and conflict check (#166) | 2.3, 2.6, 2.8 | must |
| Templates, editor and live preview (#172) | 2.1-2.4 | must |
| Auto-save, conflict, versions list, undo (#173) | 2.6, 2.8 | must |
| PDF export (#169) | 2.7 | must |
| Prefill from the profile, verified marks (#167) | 2.5, 2.11 | must |
| Recommendations on the CV (#168) | 5 | should |
| Builder CV when asking for a recommendation (#170) | 5A.4 | should |
| AI improve and tailor (#171) | 10.1, 10.6 | should |
| Skills autocomplete, verified marks, recommendations block (#174) | 2.10, 2.11 | should |
| PDF download, CV picker, AI buttons (#175) | 2.7 | should |
| Mid-year evaluation demo prep, documentation catch-up | — | must |

Closed early (see `docs/sprints/sprint-8.md`). #149 (AI feedback on the CV,
could) moved to Sprint 13; #176 (real data) is separate work outside the sprints;
the mid-year evaluation prep is still to be planned.

Anything not done moves to Sprint 13, which is kept for CV polish and buffer.
Sprint 7 leftovers (#158) are fixed first.

### Sprint 9 — ⭐ Employee Referral Engine · 7–20 Dec

Moved up from 4-17 Jan (decision by Rafay, 7 Dec): finals start on 21 Dec, so
the code freezes on **18 Dec**. The company's response (part of 8.2) comes
forward from Sprint 12, so that something submitted to a company gets an
answer. Rules: ADR 0032.

| Card | Priority |
|---|---|
| Referral rules, ADR 0032 (#201) | must |
| Referral backend (#202), screens (#203) | must |
| Company response, backend (#204) | must |
| Company referral cards and response buttons (#205), My referrals tracker (#206) | must |
| Demo data and demo script for the mid-year evaluation (#207) | must |
| Phone layouts, trial deployment | if time |

**Goal:** a verified employee can refer a candidate into their own company.

| Item | Spec |
|---|---|
| "Refer to My Company" CTA, gated on verified employment | 6.2 |
| Select candidate, write justification | 6.3, 6.4 |
| Candidate consent | 6.5 |
| Referral ID + tracking, separate from recommendations | 6.6 |
| Referral card with verified-employment badge | 6.7 |
| Referral status tracker | 6.8 |
| Bonus-eligibility flag | 6.9 |
| One-per-pair-per-job, withdrawal | 6.11, 6.12 |

Referrals are **structurally separate** from Recommendations in their rules and
lifecycle, but share the same `endorsements` table with a `type` column
(ADR 0019, which supersedes ADR 0007's original three-table design) — the
separation that matters to the product is in the status machine and
permission checks, not the schema.

### Sprint 10 — ⭐ Alumni Network · 18–31 Jan

**Goal:** verified alumni can find each other.

| Item | Spec |
|---|---|
| University/institution selection | 7.1 |
| Alumni directory with filters | 7.3 |
| University community page | 7.4 |
| Batch / department groups | 7.5 |

### Sprint 11 — ⭐ Alumni Referral + Double-Verified · 1–14 Feb

**Goal:** the third trust tier, and the platform's highest-trust signal.

| Item | Spec |
|---|---|
| Alumni Referral flow, gated on shared university | 7.7 |
| **Double-Verified flag** — alumnus *and* employee | **7.8** |
| Alumni referral history, tracked separately | 7.12 |
| "Employees Who Could Refer You" panel | 4.11 |
| "Alumni at This Company" panel | 4.12, 7.6 |

After this sprint the three-tier trust model is complete and demoable
end-to-end. This is the single most important demo in the project.

### Sprint 12 — Recruiter dashboard · 15–28 Feb

**Goal:** a recruiter can act on endorsements.

| Item | Spec |
|---|---|
| Kanban hiring pipeline | 8.2 |
| Candidate cards with source badges | 8.3 |
| Notes and tags | 8.7 |
| Mark as hired | 8.8 |
| Per-job analytics split by endorsement type | 8.5 |
| Team members on one company account | 8.9 |

### Sprint 13 — CV Builder · 1–14 Mar

| Item | Spec |
|---|---|
| Template gallery + preview | 2.1, 2.2 |
| Structured editor with live preview | 2.3, 2.4 |
| Multiple saved CV versions | 2.6 |
| PDF export | 2.7 |
| Auto-save | 2.8 |
| Skill tags with autocomplete | 2.10 |
| Education-to-Alumni link | 2.11 |

Scheduled late on purpose: a CV is needed for the *review* step of an
endorsement (5A.4), and until then a profile is enough.

### Sprint 14 — Notifications + integration hardening · 15–28 Mar

| Item | Spec |
|---|---|
| Transactional email notifications | 11.3 |
| Real-time updates over WebSocket | 11.4 |
| Per-category notification preferences | 11.5 |
| End-to-end pass over all three endorsement flows | — |
| Fix every seam found between modules | — |

### Sprint 15 — Testing, accessibility, bugs · 29 Mar – 11 Apr

| Item |
|---|
| Tests for every business rule and permission check |
| Full keyboard and screen-reader pass (WCAG 2.1 AA) |
| Performance — N+1 queries, missing indexes, bundle size |
| Bug bash: all three members try to break each other's features |
| Fix everything found |

### Sprint 16 — Polish, deployment, buffer · 12–25 Apr

| Item | Spec |
|---|---|
| Landing page explaining the three trust tiers | 15.1 |
| Dark mode | 15.2 |
| Responsive pass — mobile and tablet | 15.3 |
| Skeleton loaders, graceful error states | 15.4, 15.5 |
| Deploy somewhere with a public URL | — |
| Seed realistic demo data | — |
| Remaining buffer | — |

### Code freeze — 26 Apr – 15 May

| Week | Focus |
|---|---|
| 26 Apr – 2 May | **Freeze.** Critical bug fixes only, nothing new |
| 3 – 9 May | Final SRS, user manual, complete ADR set, thesis chapters |
| 10 – 15 May | Three full dry-run demos · viva prep · submission |

Nothing new gets built after 26 April. Every project that ignores its freeze
date demos something broken.

---

## 5. Definition of Ready

An issue may not enter a sprint until all of this is true. This is what stops a
sprint stalling on day three.

- [ ] Title states the outcome, not the task
- [ ] Links to the module/feature ID from the spec (e.g. "Module 6.4")
- [ ] Acceptance criteria written as a checklist
- [ ] Dependencies identified and either done or in the same sprint
- [ ] Small enough for one person to finish inside the sprint — split it if not
- [ ] Owner assigned
- [ ] Design/UX decided, if it has a UI

### Issue template

```markdown
## Outcome
As a verified employee, I can refer a connection into a job at my company.

## Spec
Module 6.2, 6.3, 6.4

## Acceptance criteria
- [ ] "Refer to My Company" appears only on jobs at a company where I have
      verified employment
- [ ] I can pick any connection and write a justification (min 50 chars)
- [ ] The candidate receives a notification and must consent before it proceeds
- [ ] A unique Referral ID is generated
- [ ] I cannot refer the same person twice for the same job (409)

## Depends on
- #14 Employer verification
- #22 Job detail page

## Notes
Referrals are a separate table from recommendations - see STANDARDS.md §2.3.
```

---

## 6. Definition of Done

Full checklist in [STANDARDS.md §11](STANDARDS.md#11-definition-of-done). The
short version:

| | |
|---|---|
| Code | layers respected, input validated, authorisation checked |
| Frontend | loading / error / empty / success all handled, keyboard-usable |
| Database | model change ships with its migration, same PR |
| Tests | business rules and permissions covered |
| Checks | lint, format, build, tests all clean |
| **Docs** | endpoint descriptions written, user manual section updated |
| Review | approved by another member, merged via squash |
| Demo | works in a browser, including one failure case |

The **Docs** row is what keeps documentation from piling up into an
impossible final week.

---

## 7. Tracking on GitHub

No Jira, no Trello. Everything lives next to the code.

### Labels

| Label | Meaning |
|---|---|
| `module:auth` … `module:referrals` | which domain |
| `area:frontend` / `area:backend` / `area:database` / `area:docs` | which layer |
| `type:feature` / `type:bug` / `type:chore` / `type:docs` | what kind |
| `priority:must` / `priority:should` / `priority:could` | MoSCoW — what gets cut first |
| `blocked` | waiting on something; needs a comment saying what |
| `good-first-issue` | small and self-contained |

### Milestones

One per sprint: `Sprint 1`, `Sprint 2`, … with the sprint's end date. GitHub then
shows completion percentage per sprint for free — that is the progress report.

### Project board

Columns: **Backlog → Ready → In progress → In review → Done**

| Rule | Why |
|---|---|
| Max 2 items per person in "In progress" | half-finished work is worth nothing |
| Move the card when the work moves | a stale board is worse than no board |
| Link every PR to its issue (`Closes #14`) | the issue closes itself on merge |

### Sprint reports

`docs/sprints/sprint-<n>.md`, written on review day:

```markdown
# Sprint 3 — 12–25 Oct 2026

**Goal:** a user can prove a university or employer affiliation.

## Delivered
- #18 University verification by email domain
- #19 Document upload with type and size validation
- #21 Notification bell with unread count

## Not delivered
- #20 Employer document review queue — moved to Sprint 4.
  Reason: file storage took two days longer than estimated.

## Retro
- Went well: reviews turned around within a day all sprint.
- Did not: two issues had no acceptance criteria and got reworked twice.
- Change: Rafay checks Definition of Ready before planning closes. Owner: Rafay.
```

Fifteen of these files are the project's development history. Written the same
day, each takes ten minutes. Reconstructed in May, they take a week and are
wrong.

---

## 8. What we measure

Two numbers, both free from GitHub.

| Metric | Where | What it tells us |
|---|---|---|
| Issues closed vs committed per sprint | Milestone page | are we planning realistically |
| PR open → merged time | Pull requests | are reviews becoming a bottleneck |

That is all. No burndown charts, no velocity graphs — at this size they cost
more to maintain than they reveal.

**Target:** a PR reviewed within 24 hours. Beyond that, work stalls and people
start branching off unmerged branches.

---

## 9. Risks

| Risk | Likelihood | Impact | What we do |
|---|---|---|---|
| Exams and other courses eat sprint capacity | high | high | Sprint 8 carries the CV Builder by MoSCoW, with Sprint 13 as its overflow; buffer in Sprint 16; scope by MoSCoW |
| **Schedule slip — Sprint 3 ran to 20 Nov (happened)** | — | high | Sprint 4 shortened to 21–23 Nov; Sprints 5 and 6 merged (24 Nov – 6 Dec) so Sprint 7 onwards keeps its dates; any job-discovery overflow goes to Sprint 8 |
| Scope creep — more supervisor-requested modules | medium | high | Phase 2 list stays explicit; new asks go to the backlog, not the sprint |
| A member falls behind or drops out | low | high | no single-person module knowledge; Rafay reviews everything; docs stay current |
| Endorsement logic turns out harder than estimated | medium | high | the three engines get their own sprints, in dependency order, with Sprint 8 as slack |
| Documentation left to the end | **medium** | high | docs are in the Definition of Done; Umair owns them; sprint reports written same-day |
| Reviews become a bottleneck | medium | medium | 24-hour review target; two reviewers per person |
| Deployment discovered to be hard in the last week | medium | medium | deploy in Sprint 16, not the freeze |
| Free-tier limits (email sending, hosting) | low | medium | identify providers by Sprint 13 |

### Scope control — MoSCoW

If we fall behind, this is the order things go:

| Priority | Contents | Cuttable? |
|---|---|---|
| **Must** | Modules 1, 3, 4, **5, 6, 7**, 8, 10, 11 | no — 5/6/7 *are* the product |
| **Should** | Module 2 (CV Builder), most of 15 (polish) | reduce scope, don't cut |
| **Could** | 4.8 similar jobs, 3.6 suggestions, 7.10 events | cut first |
| **Won't (Phase 1)** | Reputation, 12, 13 (full admin console), 14, 16 (LinkedIn research); fraud ML; a PWA | already out of scope |

Modules 5, 6 and 7 are non-negotiable. A demo with two of the three trust tiers
does not demonstrate the product.

---

## 10. Assumptions to confirm

These dates are **estimates based on a typical academic calendar** — none of
them are confirmed. Rafay to check with the supervisor and the department at the
next meeting, then update this file:

- [ ] Final submission date — assumed **15 May 2027**
- [ ] Mid-year / interim evaluation date — assumed late December, which is why
      Sprint 8 is a buffer
- [ ] Final defence / viva date
- [ ] University exam periods that will cut into sprint capacity
- [ ] Required deliverable formats — SRS template, thesis format, demo length
- [ ] Whether the repository must be private at submission

If any of these move, the sprint calendar in §4 moves with them. Update this
document through a PR, like everything else.

---

## 11. Immediate next steps

Before Sprint 1 starts on 14 September:

| # | Task | Owner |
|---|---|---|
| 1 | Create the GitHub labels listed in §7 | Rafay |
| 2 | Create Milestones `Sprint 1` … `Sprint 16` with end dates | Rafay |
| 3 | Create the Project board with the five columns | Rafay |
| 4 | Write Sprint 1 issues to the Definition of Ready standard | Rafay |
| 5 | Set up GitHub Actions CI — lint, build, test on every PR | Rafay |
| 6 | Start the SRS: Module 1 section, as the template for the rest | Umair |
| 7 | Write ADRs 0001–0004 for the decisions already made | Umair |
| 8 | Read STANDARDS.md "Start here" and GIT_WORKFLOW.md "Start here" | Umair, Rohan |
| 9 | Confirm the dates in §10 with the supervisor | Rafay |
