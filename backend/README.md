# Patron API

FastAPI on Python 3.13, PostgreSQL, SQLAlchemy (async) and Alembic, managed with
`uv`. Setup is in the [root README](../README.md#first-time-setup).

```powershell
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload   # http://localhost:8000/docs
uv run ruff check . ; uv run pytest    # before every pull request
```

- `app/modules/<feature>/`: router → service → repository → models, plus schemas
  ([STANDARDS.md §2.3](../docs/STANDARDS.md#23-anatomy-of-a-backend-module))
- `app/core/`: settings, database, security, email, storage, AI, PDF, rate limits
- `migrations/`: every database change
- `tests/`: run on their own database, `scripts/setup_test_db.py` creates it
