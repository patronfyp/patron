# Patron

> **Vouched, Verified, Hired** — a hiring platform built on three structurally
> separate trust mechanisms: **Recommendations**, **Employee Referrals**, and
> **Alumni Referrals**.

There is no "Apply" button. A candidate gets into a company's pipeline only when
someone vouches for them — a connection (Recommendation), a verified employee of
that company (Employee Referral), or a verified alumnus of their university
(Alumni Referral).

---

## Documentation

| Document | Read it when |
|---|---|
| this README | setting the project up, or looking for a command |
| [docs/STANDARDS.md](docs/STANDARDS.md) | before writing your first feature — architecture, naming, API design, security, accessibility, Definition of Done |
| [docs/DEMO.md](docs/DEMO.md) | before a demo or evaluation — the 15-minute script, the demo accounts and how to load the demo data |
| [docs/SECURITY.md](docs/SECURITY.md) | what is protected and what is not — threat model, controls and where they live, known gaps, how to report a vulnerability |
| [docs/GIT_WORKFLOW.md](docs/GIT_WORKFLOW.md) | before your first branch — branching, commits, PRs, reviews, and fixes for common Git errors |
| [docs/AGILE_PLAN.md](docs/AGILE_PLAN.md) | who does what, the sprint calendar to May 2027, and how work is tracked on GitHub |
| [docs/DOCUMENTATION_GUIDE.md](docs/DOCUMENTATION_GUIDE.md) | what to write and when — SRS, ADRs, API descriptions, user manual, sprint reports |
| [docs/TESTING_GUIDE.md](docs/TESTING_GUIDE.md) | before writing your first test — how fixtures, mocking and queries work, with examples from this repo |

Each starts with a **"Start here"** page — the short version. Read that first;
the detail underneath is reference material for when you need it.

---

## Quick start

Already have Git, Node 20+, uv and PostgreSQL 18 installed, with `psql` on your
PATH? Then:

```powershell
git clone https://github.com/patronfyp/patron.git
cd patron
git checkout develop

# database
psql -U postgres -c "CREATE DATABASE patron;"

# frontend
cd frontend
npm install
Copy-Item .env.example .env.local
cd ..

# backend
cd backend
uv sync
Copy-Item .env.example .env
```

Then open `backend/.env` and fill in two values:

| Key | Value |
|---|---|
| `SECRET_KEY` | run `uv run python -c "import secrets; print(secrets.token_urlsafe(32))"` and paste the output |
| `DATABASE_URL` | replace `YOUR_PASSWORD` with your postgres password |

Create the tables, once and after every pull that adds a migration:

```powershell
cd backend ; uv run alembic upgrade head
```

Run it — **two terminals**:

```powershell
cd backend  ; uv run uvicorn app.main:app --reload    # → http://localhost:8000/docs
cd frontend ; npm run dev                          # → http://localhost:5173
```

Open `localhost:5173` and register. Verification codes and reset links are not
emailed in development: they are printed in the backend terminal.

Missing a tool, or something broke? Full walkthrough in
**[First-time setup](#first-time-setup)** below.

### Everyday commands

| Where | Command | What |
|---|---|---|
| `frontend/` | `npm run dev` | dev server |
| `frontend/` | `npm run lint` | find problems |
| `frontend/` | `npm run format` | format code |
| `backend/` | `uv run uvicorn app.main:app --reload` | dev server |
| `backend/` | `uv run ruff check .` | find problems |
| `backend/` | `uv run alembic upgrade head` | apply migrations |

Full list in [Everyday commands](#everyday-commands).

---

## Repository layout

```
patron/
├── frontend/     React 19 + Vite 8 (JavaScript) + Ant Design
├── backend/      FastAPI on Python 3.13, managed by uv
│   ├── app/
│   │   ├── main.py   app, middleware, routers, /health
│   │   ├── api/      shared dependencies (CurrentUser)
│   │   ├── core/     config, database, security, email, storage, AI, PDF, limits
│   │   └── modules/  auth, profiles, verification, companies, jobs, connections,
│   │                 endorsements, cvs, skills, notifications, ai
│   ├── migrations/   Alembic migration scripts
│   └── tests/        pytest suite, one folder per module
├── docs/         standards, git workflow, agile plan, documentation, testing
├── .github/
│   └── workflows/ci.yml   runs lint, build, migrations and tests on every PR
├── .editorconfig
├── .gitignore
└── README.md
```

Where every kind of file goes: [docs/STANDARDS.md §2](docs/STANDARDS.md#2-architecture).

## Tech stack

| Layer | Choice | Why |
|---|---|---|
| Frontend | React 19 + Vite 8 | Vite is the current standard; CRA is deprecated |
| UI | Ant Design 6 | Form-, table- and dashboard-heavy product; antd covers Steps, Upload, Timeline, Kanban cards out of the box |
| Routing | react-router-dom 7 | |
| Server state | @tanstack/react-query 5 | caching, refetching, loading/error states |
| Client state | zustand | auth user, theme — Redux was considered and judged redundant here |
| HTTP | axios | interceptors for JWT refresh |
| Backend | FastAPI | async, automatic OpenAPI docs, Pydantic validation |
| Server | uvicorn | |
| Config | pydantic-settings | typed settings from `.env` |
| Python tooling | uv | one tool for Python versions, venv, packages, and a lockfile |
| Lint + format (JS) | ESLint 9 + Prettier | ESLint pinned to 9.x — see note below |
| Lint + format (Py) | ruff | replaces flake8 + black + isort + pylint |
| Tests | Vitest + Testing Library / pytest + httpx | |
| Database | PostgreSQL 18 | |
| ORM | SQLAlchemy 2.0 (async) + asyncpg | typed models instead of hand-written SQL |
| Migrations | Alembic | schema changes become committed files, so every machine and production stay in sync |

> **Why ESLint 9 and not 10:** `eslint-plugin-jsx-a11y` and
> `eslint-plugin-import` do not support ESLint 10 yet. ESLint 10 removed
> internal APIs those plugins rely on, so installing it breaks `npm run lint`
> at runtime — not just a peer-dependency warning. We will upgrade once the
> plugins catch up.

---

## First-time setup

### 1. Prerequisites

| Tool | Get it from | Verify |
|---|---|---|
| Git | <https://git-scm.com/downloads> | `git --version` |
| Node.js LTS (20+) | <https://nodejs.org> | `node -v` |
| uv | command below | `uv --version` |
| PostgreSQL 18 | <https://www.postgresql.org/download/windows/> | `psql --version` |

#### Installing uv

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

You do **not** need to install Python yourself — uv downloads the version
pinned in `backend/.python-version` (3.13).

#### Installing PostgreSQL

In the installer:

- keep both **PostgreSQL Server** and **Command Line Tools** ticked
- **write down the password** you set for the `postgres` user — it is not
  shown again, and you need it for `DATABASE_URL`
- leave the port at `5432`
- click **Cancel** if Stack Builder opens at the end; it is not needed

The installer does **not** put `psql` on your PATH. Add it yourself:

```powershell
$pgBin = "C:\Program Files\PostgreSQL\18\bin"
$userPath = [Environment]::GetEnvironmentVariable("Path","User")
[Environment]::SetEnvironmentVariable("Path", $userPath.TrimEnd(';') + ";" + $pgBin, "User")
```

Adjust `18` if you installed a different major version — check which folders
exist under `C:\Program Files\PostgreSQL\`.

#### Then restart VS Code

After installing uv and PostgreSQL, **close VS Code completely and reopen it** —
not just the terminal. A PATH change only reaches newly started processes, and
VS Code copies its environment once at launch, so a new terminal inside the old
window still sees the old PATH.

Verify all four:

```powershell
git --version
node -v
uv --version
psql --version
```

### 2. Clone and identify yourself

```powershell
git clone https://github.com/patronfyp/patron.git
cd patron
git checkout develop
git config --local user.name "Your Name"
git config --local user.email "your-github-email@example.com"
```

Setting `user.name` / `user.email` is not optional — without it your commits are
attributed to the wrong identity and you get no credit on the contributor graph.

### 3. Frontend

```powershell
cd frontend
npm install
Copy-Item .env.example .env.local
npm run dev
```

Open <http://localhost:5173>.

### 4. Database

Create the database (it will ask for the `postgres` password you set during
installation):

```powershell
psql -U postgres -c "CREATE DATABASE patron;"
```

Verify it exists:

```powershell
psql -U postgres -l
```

`patron` should appear in the list.

> If you forgot the password, reset it — this asks for the old one, so if that
> is also gone you will need to reinstall PostgreSQL:
> ```powershell
> psql -U postgres -c "ALTER USER postgres WITH PASSWORD 'NewPassword123';"
> ```

### 5. Backend

```powershell
cd ..\backend
uv sync
Copy-Item .env.example .env
```

Now generate a real secret and put it in `.env`:

```powershell
uv run python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Paste the output as the value of `SECRET_KEY` in `backend/.env`.

Then set `DATABASE_URL` in the same file, using the `postgres` password from the
installation step:

```
DATABASE_URL=postgresql+asyncpg://postgres:YOUR_PASSWORD@localhost:5432/patron
```

> `SECRET_KEY` must be at least 32 characters, and the app also refuses the
> `replace-me...` placeholder from `.env.example`, so generate a real one as above.
>
> `SECRET_KEY` and `DATABASE_URL` have **no defaults** on purpose — the app
> refuses to start without them, rather than silently signing tokens with a
> well-known key or pointing at the wrong database.
>
> Note the `+asyncpg` in the URL. GUI tools like Navicat and pgAdmin give you a
> plain `postgresql://` string; SQLAlchemy needs the async driver named
> explicitly, so you always add that part by hand.
>
> If your password contains `@ : / #`, URL-encode it (`@` → `%40`).

Apply any pending database migrations:

```powershell
uv run alembic upgrade head
```

Set up the **test database** once. Tests empty their database (every account
included), so they run on their own, `patron_test`, and never on the one you
develop on:

```powershell
uv run python scripts/setup_test_db.py
```

Run it again after pulling a new migration. If you forget, `uv run pytest`
stops at once and tells you to.

Start Redis, which keeps the login and sign-up rate-limit counters (ADR 0021).
It needs [Docker Desktop](https://www.docker.com/products/docker-desktop/)
running; this is a one-time step, and it restarts with Docker after that:

```powershell
docker run -d --name patron-redis -p 6379:6379 --restart unless-stopped redis:7-alpine
docker exec patron-redis redis-cli ping    # → PONG
```

> Without Redis the API still runs - rate limits are just skipped, with a
> warning in the log. Tests never need it (they use an in-memory fake).

Then run the server:

```powershell
uv run uvicorn app.main:app --reload
```

| URL | What it is |
|---|---|
| <http://localhost:8000/health> | liveness check → `{"status":"ok"}`, or 503 when the database cannot be reached |
| <http://localhost:8000/docs> | auto-generated interactive API docs (Swagger UI) |

If it answers 503, the API is up but Postgres is not — check that the
`postgresql-x64-18` service is running and that `DATABASE_URL` is correct.

### 6. Recommended VS Code extensions

```powershell
code --install-extension EditorConfig.EditorConfig
code --install-extension dbaeumer.vscode-eslint
code --install-extension esbenp.prettier-vscode
code --install-extension ms-python.python
code --install-extension charliermarsh.ruff
```

EditorConfig is the important one — without it VS Code ignores
`.editorconfig`, and everyone's indentation and line endings drift apart.

---

## Everyday commands

**Frontend** — run inside `frontend/`:

| Command | What it does |
|---|---|
| `npm run dev` | dev server with hot reload |
| `npm run build` | production build |
| `npm run lint` | find problems |
| `npm run lint:fix` | fix what can be fixed automatically |
| `npm run format` | format all files |
| `npm test` | tests, watch mode |
| `npm run test:run` | tests once |

**Backend** — run inside `backend/`:

| Command | What it does |
|---|---|
| `uv run uvicorn app.main:app --reload` | dev server with hot reload |
| `uv run ruff check .` | find problems |
| `uv run ruff check . --fix` | fix what can be fixed automatically |
| `uv run ruff format .` | format all files |
| `uv run pytest` | tests (on `patron_test`, never your development database) |
| `uv run python scripts/setup_test_db.py` | create or update the test database |
| `uv add <package>` | add a dependency |
| `uv add --dev <package>` | add a dev-only dependency |
| `uv sync` | install exactly what the lockfile says |

Never run `pip install` here. It bypasses `uv.lock` and your environment will
silently drift from everyone else's.

**Database migrations** — run inside `backend/`:

| Command | What it does |
|---|---|
| `uv run alembic upgrade head` | apply all pending migrations |
| `uv run alembic revision --autogenerate -m "add jobs table"` | generate a migration from your model changes |
| `uv run alembic current` | which revision this database is on |
| `uv run alembic history` | list all migrations |
| `uv run alembic downgrade -1` | undo the last migration |

Rules:

1. **Never create or alter a table by hand** — not in Navicat, not in pgAdmin,
   not with raw SQL. A change made that way exists only on your machine, and
   nobody else's database (or production) will have it. Change the model, then
   generate a migration.
2. **Always read the generated migration before applying it.** Autogenerate is
   good, not perfect — it misses renames, and it will happily write a column
   drop you did not intend.
3. **Commit the migration file** along with the model change, in the same PR.
4. After pulling, run `uv run alembic upgrade head` — the same habit as running
   `npm install` / `uv sync` after a dependency change.

Use Navicat, pgAdmin or DBeaver freely for *reading* data. Just never let them
change the schema.

---

## Environment files

| File | Committed? | Purpose |
|---|---|---|
| `frontend/.env.example` | yes | template |
| `frontend/.env.local` | **no** | your local values |
| `backend/.env.example` | yes | template |
| `backend/.env` | **no** | your local values, including `SECRET_KEY` and `DATABASE_URL` |

### Settings production insists on

With `APP_ENV=production` the API refuses to start, and lists every problem
at once, unless:

| Setting | Must be |
|---|---|
| `DEBUG` | off |
| `CORS_ORIGINS`, `FRONTEND_URL` | `https` and not `localhost` |
| `REDIS_URL` | set (without it rate limits are off, ADR 0033) |
| `EMAIL_BACKEND` | `resend`, not `console` |
| `LINKEDIN_REDIRECT_URI` | `https`, when LinkedIn sign-in is used |
| `SECRET_KEY` | 32+ characters, not the placeholder (every environment) |

Production also hides `/docs`, `/redoc` and `/openapi.json`. `APP_ENV` is
`development`, `test` or `production`; any other spelling stops the app.

Rule: templates are committed, real values never are. If you add a new setting,
add it to the `.env.example` too — otherwise the next person's app breaks with
no explanation.

### After every `git pull` — check your `.env`

`git pull` updates `.env.example`. It does **not** touch your `.env`, because
that file is yours and is not tracked. So a setting someone else added is
missing on your machine until you add it by hand.

Symptom — the app or Alembic crashes on startup with a Pydantic error like:

```
pydantic_core._pydantic_core.ValidationError: 1 validation error for Settings
database_url
  Field required [type=missing, ...]
```

`Field required [type=missing]` means the setting is absent from your `.env`.
It is **not** a wrong password — a bad password fails later, with
`password authentication failed`.

Compare the two files and copy across anything missing:

```powershell
cd backend
Compare-Object (Get-Content .env.example) (Get-Content .env)
```

Lines marked `<=` exist in `.env.example` but not in your `.env`. Add them with
your own values, then save. Same command works in `frontend/` with
`.env.example` and `.env.local`.

Make this a habit alongside the other post-pull steps:

```powershell
git pull
npm install                        # in frontend/ - if package.json changed
uv sync                            # in backend/  - if pyproject.toml changed
uv run alembic upgrade head        # in backend/  - if migrations were added
# and check .env against .env.example
```

> Every `VITE_*` variable is bundled into the browser build and is publicly
> readable. Secrets belong in `backend/.env` only.

---

## Branching and workflow

> **Full guide: [docs/GIT_WORKFLOW.md](docs/GIT_WORKFLOW.md)** — every step as
> both a terminal command and its SourceTree equivalent, plus PR and review
> instructions and fixes for the errors you will actually hit. Read that once
> before your first branch; the summary below is just the shape of it.

```
feature/<name>  →  PR  →  develop  →  PR  →  main
```

| Branch | Rule |
|---|---|
| `main` | always demo-able. Direct push blocked. PR + 1 approval, squash only, linear history. |
| `develop` | integration branch. All feature work merges here. |
| `feature/*` | your working branch. Push freely. |

Day-to-day:

```powershell
git checkout develop
git pull
git checkout -b feature/job-listing
# ...work, commit...
git push -u origin feature/job-listing
# open a PR on GitHub with base = develop
```

**Direct pushes to `main` and `develop` are not allowed** — for everyone,
including the repository owner. Every change arrives through a pull request and
is reviewed by another team member.

### Commit messages — Conventional Commits

```
<type>(<scope>): <short description in the imperative>
```

| Type | Use for |
|---|---|
| `feat` | a new feature |
| `fix` | a bug fix |
| `chore` | config, tooling, dependencies |
| `docs` | documentation |
| `refactor` | restructuring with no behaviour change |
| `test` | tests |
| `style` | formatting only |

Examples:

```
feat(jobs): add job detail page with context-aware CTAs
fix(auth): refresh token before it expires instead of after
chore(backend): scaffold FastAPI app with uv, ruff and pytest
docs: add local setup steps to README
```

Merges into `develop` and `main` use **Squash and merge**, so a feature branch
becomes a single readable commit.

---

## Team

| Member | Focus |
|---|---|
| Abdul Rafay | project lead, architecture, frontend + backend |
| Umair Rizwan | documentation, SRS, API docs |
| Rohan Zubair | development |

---

## Project status

As of December 2026 (end of Sprint 9). Everything below runs locally; Patron is
not deployed yet.

| Area | State |
|---|---|
| Accounts: email and LinkedIn sign-in, four roles, onboarding | done |
| University and work email verification | done |
| Profiles, photo and CV upload, AI feedback on the CV | done |
| Companies, team invites, job posting, job board, match score | done |
| Connections and people search | done |
| **Recommendations** (ask, offer, consent, company's answer) | done |
| **Employee Referrals** (verified employees, reference code, bonus flag) | done |
| CV Builder: templates, versions, verified marks, PDF, AI help | done |
| In-app notifications | done |
| **Alumni Referrals** | Sprints 10-11 |
| Recruiter dashboard | Sprint 12 |
| Cloud uploads, email delivery, deployment | not started |

Phase 1 (MVP) scope is Modules 1–10 (the core loop) from the feature
specification — see `docs/AGILE_PLAN.md`'s MoSCoW table for the full
breakdown. Modules 5, 6 and 7 — Recommendation, Employee Referral, Alumni
Referral — are the product's core differentiator and cannot be cut.
