# fastapi-app

A FastAPI starter template wired up with a database (SQLAlchemy 2.0), migrations
(Alembic), background jobs (Celery + Redis), and tests (pytest + httpx) — structured
around **domain separation** so the codebase stays organized as it grows.

It ships with one example domain, `items`, implementing a full CRUD resource end to
end (router → service → repository → models → tests). Treat it as a worked example:
copy its shape when you add your own domains, then delete it once you no longer need
the reference.

---

## Table of contents

- [Quick start](#quick-start)
- [Architecture — domain separation](#architecture--domain-separation)
- [Anatomy of a domain](#anatomy-of-a-domain)
- [Global (`src/`) files](#global-src-files)
- [Naming conventions](#naming-conventions)
- [Adding a new domain — step by step](#adding-a-new-domain--step-by-step)
- [Database & migrations](#database--migrations)
- [Background jobs (Celery)](#background-jobs-celery)
- [Testing](#testing)
- [Docker](#docker)
- [Linting](#linting)
- [Environment variables](#environment-variables)
- [Common mistakes to avoid](#common-mistakes-to-avoid)

---

## Quick start

**Prerequisites:** Python 3.13, Redis 7+ running locally on its default port
(`6379`). Redis is required even just to try the example `items` API — creating
an item dispatches a Celery task via `.delay()`, which needs a broker to publish
to. If you're stripping Celery out of your own project, see
[Background jobs (Celery)](#background-jobs-celery) for what to remove.

1. Create a virtual environment and install dependencies
    ```sh
    python -m venv .venv
    source .venv/bin/activate       # Windows: .venv\Scripts\activate
    pip install -r requirements/dev.txt
    ```

2. Copy the example env file
    ```sh
    cp .env.example .env
    ```
   The defaults work out of the box with SQLite and a local Redis on
   `localhost:6379` — nothing else to fill in to get started.

3. Apply database migrations
    ```sh
    alembic upgrade head
    ```

4. Start the API server
    ```sh
    python -m src.main
    ```
   The API is now at `http://localhost:8000`, interactive docs at `/docs`.

5. (Optional) Start the Celery worker and beat scheduler in separate terminals
    ```sh
    celery -A src.celery_app worker --loglevel=info
    celery -A src.celery_app beat --loglevel=info
    ```
   Skip this if you're not using background tasks yet.

6. Run the tests
    ```sh
    pytest -q
    ```

---

## Architecture — domain separation

This template organizes code **by domain (bounded context), not by file type.**

The opposite — and far more common beginner mistake — is organizing by type:
one giant `routers/` folder, one giant `models/` folder, one giant `schemas/`
folder. That works for a toy app and falls apart as soon as you have more than a
handful of resources: every file import has to jump across three or four top-level
folders to follow one feature, and it's never obvious where a new piece of logic
should live.

Domain separation flips that: everything related to one concept — its database
table, its API endpoints, its business rules, its background tasks — lives together
in **one package**. A "domain" here just means a cohesive area of the product:
`users`, `billing`, `notifications`, `items`. If two pieces of code always change
together, they belong in the same domain package. If they rarely change together,
they probably don't.

```
src/
├── items/              ← one domain package (this template's example)
│   ├── router.py
│   ├── schemas.py
│   ├── models.py
│   ├── service.py
│   ├── repository.py
│   ├── dependencies.py
│   ├── config.py
│   ├── constants.py
│   ├── exceptions.py
│   ├── tasks.py
│   ├── utils.py
│   └── tests.py
├── core/                ← shared, domain-agnostic utilities (see below)
├── config.py            ← global settings
├── constants.py         ← global enums
├── database.py          ← engine + session factory + Base
├── dependencies.py       ← global Annotated dependency aliases
├── models.py            ← Alembic import aggregator (imports every domain's models)
├── routes.py            ← register_routes(app) — wires every domain's router
├── celery_app.py        ← Celery app + beat schedule
└── main.py              ← create_app() factory + app instance
```

When you outgrow `items` and add, say, a `billing` domain, you add a sibling
`src/billing/` package with the same shape. Nothing in `items/` needs to change,
and nothing in `billing/` needs to know `items/` exists unless it explicitly imports
from it.

---

## Anatomy of a domain

Every domain package can contain any subset of these files. Not every domain needs
all of them — a domain with no background jobs has no `tasks.py`; a domain with no
custom settings has no `config.py`. The point is that *if* a domain needs one of
these concerns, it has exactly one obvious place to put it.

| File | Responsibility | Should NOT contain |
|---|---|---|
| `router.py` | FastAPI `APIRouter` + endpoint functions. Thin — parses the request, calls `service`, shapes the response. | Business logic, raw SQL |
| `schemas.py` | Pydantic models for request/response bodies. | SQLAlchemy models, business logic |
| `models.py` | SQLAlchemy ORM models (`Mapped` + `mapped_column`). | Anything that isn't a table/column definition |
| `service.py` | Business logic: validation rules, orchestration across repositories, deciding when to enqueue a Celery task. All methods are `async def`. | Raw SQL, FastAPI-specific code (`Request`, `HTTPException`) |
| `repository.py` | Database queries only — `select`, `insert`, `update`, `delete`. One class per aggregate, taking an `AsyncSession` in `__init__`. All methods are `async def`. | Business rules, commits (use `flush()`, let the caller `commit()`) |
| `dependencies.py` | FastAPI `Depends()` callables scoped to this domain (e.g. "load this row or raise 404"), exposed as `Annotated` aliases. | Logic that belongs in `service.py` |
| `config.py` | A `BaseSettings` subclass scoped to this domain only, with its own `env_prefix`. | Settings unrelated to this domain |
| `constants.py` | `StrEnum`s, error codes, literal values used across this domain's files. | Logic |
| `exceptions.py` | Plain `Exception` subclasses specific to this domain (e.g. `ItemNotFound`). Caught and translated to HTTP responses in `main.py` or the router. | `HTTPException` directly — keep domain logic HTTP-agnostic |
| `tasks.py` | `@celery_app.task` definitions for this domain's background work. | Anything not meant to run as a Celery task |
| `utils.py` | Small, pure helper functions (no I/O) used only within this domain. | Anything stateful or with side effects |
| `tests.py` | Tests for this domain, colocated with the code they test. | Tests for other domains |

See `src/items/*` for a complete, working reference implementation of every file
in this table.

### Why a `repository.py` *and* a `service.py`?

`repository.py` answers "how do I read/write this data." `service.py` answers
"what are the rules around doing that." Splitting them means you can change how
data is stored (add a cache, switch a query) without touching business rules, and
test business rules with a fake repository instead of a real database if you ever
need to. For a small domain this can feel like ceremony — that's fine, an empty
abstraction layer costs little, and you'll be glad it's there the day a query needs
to get more complex.

---

## Global (`src/`) files

These live directly under `src/` and are shared by every domain:

- **`main.py`** — builds the `FastAPI` app via a `create_app()` factory (not a
  bare module-level `FastAPI()` call). The factory pattern keeps test setup clean
  and makes conditional middleware/config easy.
- **`config.py`** — the *global* settings (app name, CORS, environment, database
  URL). Domain-specific settings belong in that domain's own `config.py`, not here.
- **`constants.py`** — enums shared across the whole app (e.g. `Environment`).
- **`database.py`** — the SQLAlchemy `Base`, async `engine`, and `AsyncSessionLocal`.
  Only one of these exists for the whole app — every domain's models inherit from
  this `Base`. Also exposes `get_session()`, an async context manager for DB access
  *outside* a request (Celery tasks, one-off scripts).
- **`dependencies.py`** — `Annotated` dependency aliases used by more than one
  domain, like `SessionDep` (an `AsyncSession`). Domain-specific dependencies go in
  that domain's own `dependencies.py` instead.
- **`models.py`** — does nothing but import every domain's `models.py` so Alembic's
  `env.py` can discover all tables through one entry point. **Every new domain with
  a model must be added to the import list here**, or `alembic revision --autogenerate`
  won't see its tables.
- **`routes.py`** — imports every domain's `router` and registers it on the app.
  **Every new domain with a router must be added to `all_routers` here.**
- **`celery_app.py`** — the single `Celery` app instance, its `include=[...]` list
  (so Celery discovers every domain's tasks), and the `beat_schedule` for periodic
  jobs.

---

## Naming conventions

**Files** — always the names in the table above (`router.py`, `service.py`, etc.),
never variations like `views.py`, `controllers.py`, or `helpers.py`. Consistency
here is what makes the codebase navigable without a map.

**Domain package names** — lowercase, singular-or-plural-as-natural
(`items`, `billing`, `auth` — not `Items`, `item_domain`).

**Database tables** — singular, `lower_snake_case` (`item`, `user`, `post_like`,
not `Items` or `items`). Group related tables behind a common prefix
(`payment_account`, `payment_bill`).

**Columns**:
- `_at` suffix for `datetime` columns (`created_at`, `archived_at`).
- `_date` suffix for plain `date` columns.
- Foreign key columns use the **same name everywhere they appear** — if one table
  calls it `author_id`, every table referencing that entity calls it `author_id`,
  never `user_id` in one place and `author_id` in another.

**Cross-domain imports** — always import the module, never reach into a deep path:

```python
# DO
from src.items import service as items_service
from src.items.constants import ItemStatus

# DON'T — tight coupling, breaks the moment items/ is refactored internally
from src.items.service.create import create_item
```

If you find yourself importing deeply from another domain often, that's a sign the
two domains are coupled enough that the logic should either move into a shared
`core/` utility or the domains should be merged.

---

## Adding a new domain — step by step

Say you're adding a `billing` domain.

1. Create `src/billing/` and add only the files you need from the
   [anatomy table](#anatomy-of-a-domain) — most domains start with just
   `router.py`, `schemas.py`, `models.py`, `service.py`, and `repository.py`.
2. Define your SQLAlchemy models in `src/billing/models.py`, inheriting from
   `src.database.Base`.
3. Add `from src.billing.models import Invoice` (etc.) to `src/models.py` so Alembic
   can see the new tables.
4. Build `repository.py` (queries), `service.py` (business logic), `schemas.py`
   (Pydantic request/response shapes), and `router.py` (endpoints) following the
   `items` domain as a template.
5. Add `from src.billing.router import router as billing_router` to `src/routes.py`
   and append it to `all_routers`.
6. Generate and review a migration:
   ```sh
   alembic revision --autogenerate -m "add billing tables"
   alembic upgrade head
   ```
7. If `billing` needs background jobs, add `tasks.py` and add
   `"src.billing.tasks"` to the `include` list in `src/celery_app.py`.
8. Write `tests.py` for the new domain, following the pattern in
   `src/items/tests.py`.

---

## Database & migrations

This template uses SQLAlchemy 2.0's typed `Mapped` / `mapped_column` API (not the
legacy `Column(...)` style) and an **async** engine/session end to end — FastAPI
routes `await` queries directly through `AsyncSession`, and even Alembic migrations
run through the async engine (see `alembic/env.py`).

```sh
# After changing any domain's models.py:
alembic revision --autogenerate -m "describe the change"

# Review the generated file in alembic/versions/ before applying — autogenerate
# is a starting point, not a guarantee.
alembic upgrade head

# Roll back the last migration
alembic downgrade -1
```

Migration files are named `YYYY-MM-DD_<slug>.py` (configured in `alembic.ini`) so
they sort chronologically. **Migrations must be static and reversible** — never
hard-code data inside one; use a separate seed script instead.

`DATABASE_URL` (in `.env`) defaults to SQLite for zero-setup local dev. Point it at
Postgres or MySQL for anything beyond local development — note these are the
**async** driver URLs, not the more commonly seen sync ones (no `psycopg2`/`pymysql`):

```
postgresql+asyncpg://user:pass@host:5432/db
mysql+aiomysql://user:pass@host:3306/db
```

If you'd rather use sync SQLAlchemy (simpler mental model, no `await` scattered
through repositories — perfectly fine for most apps that aren't I/O-bound), swap
`create_async_engine`/`async_sessionmaker`/`AsyncSession` in `src/database.py` back
to `create_engine`/`sessionmaker`/`Session`, drop the `await`s in `repository.py` /
`service.py`, and use the plain sync Alembic `env.py` template instead.

---

## Background jobs (Celery)

Use Celery for anything that takes more than ~1 second, needs retries, or needs
scheduling. For genuinely fire-and-forget, sub-second work where losing the task on
a crash is acceptable, FastAPI's own `BackgroundTasks` is fine — but don't reach for
it for anything you'd page someone about.

- One shared `Celery` app lives in `src/celery_app.py`.
- Each domain defines its own tasks in that domain's `tasks.py` and is added to the
  `include=[...]` list so Celery's worker discovers it.
- Periodic jobs go in the `beat_schedule` dict in `src/celery_app.py`.
- Tasks use `src.database.get_session()` (an async context manager), **not** the
  FastAPI `SessionDep` — tasks run outside the request lifecycle and have no
  request to depend-inject from.
- Celery workers are plain sync processes with no event loop of their own. Each
  task wraps its async body in `asyncio.run(...)` to bridge into it — write the
  actual logic as a small `async def` helper and call it from the sync
  `@celery_app.task` function. See `src/items/tasks.py` for the full pattern
  (including bind + retry), and the `items-nightly-cleanup` entry in
  `src/celery_app.py` for a scheduled job.

Run a worker and beat scheduler locally:

```sh
celery -A src.celery_app worker --loglevel=info
celery -A src.celery_app beat --loglevel=info
```

---

## Testing

- Tests live next to the code they test, in each domain's `tests.py`
  (`pytest.ini` is configured to discover `tests.py` and `test_*.py` under `src/`).
- The root `conftest.py` provides two fixtures:
  - `db_session` — a fresh, isolated in-memory SQLite database (`AsyncSession`)
    per test.
  - `client` — an `httpx.AsyncClient` wired to the app via `ASGITransport`, with
    `get_db_session` overridden to use `db_session`.
- An autouse fixture stubs out `task.delay(...)` calls so HTTP-level tests never
  need a running Celery worker or broker. **Test task bodies directly** — call the
  task function itself (see `test_process_item_task_marks_processing` in
  `src/items/tests.py`) rather than going through `.delay()`.
- Never mock the database in integration tests — mocked tests passing while the
  real schema/queries diverge is how broken migrations reach production unnoticed.
  Use the real (in-memory) database and `app.dependency_overrides` for auth/external
  services instead.

```sh
pytest -q
```

---

## Docker

`dockerfile` builds the web image (Python 3.13 slim, installs `requirements/prod.txt`,
runs migrations then Uvicorn via `docker-entrypoint.sh`). `docker-compose.yml` wires
up the full local stack — Postgres, Redis, the web API, a Celery worker, and Celery
beat — for a one-command environment:

```sh
cp .env.example .env
docker compose up --build
```

The web image **only runs the API**; the worker and beat services in
`docker-compose.yml` reuse the same image with a different entrypoint. If you deploy
without Compose (e.g. separate containers/services in production), run those two
commands yourself with the same environment:

```sh
celery -A src.celery_app worker --loglevel=info
celery -A src.celery_app beat --loglevel=info
```

---

## Linting

```sh
ruff check --fix src conftest.py
ruff format src conftest.py
```

Ruff replaces black + isort + autoflake + most of flake8; configuration lives in
`pyproject.toml`. Wire this into a pre-commit hook or CI before merging real work.

---

## Environment variables

All variables are loaded from a `.env` file via `pydantic-settings`; matching is
case-insensitive. See `.env.example` for the full annotated list. Global settings
live in `src/config.py`; domain-specific settings (like `ITEMS_DEFAULT_PAGE_SIZE`)
live in that domain's own `config.py` with their own prefix — keep it that way as
you add domains rather than dumping every variable into one global settings class.

---

## Common mistakes to avoid

| Mistake | Why it hurts | Do this instead |
|---|---|---|
| Organizing by file type (`routers/`, `models/`, `schemas/` top-level folders) | Every feature change touches 3+ unrelated folders; no obvious home for new logic | Organize by domain (this template's layout) |
| Putting business logic in `router.py` | Untestable without spinning up HTTP; logic gets duplicated across endpoints | Keep routers thin, put logic in `service.py` |
| Committing inside `repository.py` | Leaks transaction control to the wrong layer | `session.flush()` in the repository, `session.commit()` in the service/route |
| One `BaseSettings` for the entire app | Every domain ends up reading every other domain's env vars | One `BaseSettings` subclass per domain, with its own `env_prefix` |
| Deep cross-domain imports (`from src.billing.service.invoices import ...`) | Tight coupling; refactoring one domain breaks imports everywhere | `from src.billing import service as billing_service` |
| Forgetting to add a new domain to `src/models.py` | Alembic autogenerate silently misses its tables | Always update the import aggregator when adding a domain with models |
| Forgetting to add a new domain's router to `src/routes.py` | The new endpoints 404 — they were never registered | Always add new routers to `all_routers` |
| Using `BackgroundTasks` for anything you'd page on | No retries; the task dies if the worker process dies | Use Celery for anything beyond trivial fire-and-forget work |
| Mocking the database in integration tests | Mock/prod divergence eventually breaks production | Use a real (in-memory, for tests) database |
| Calling `await session.execute(...)` directly inside a Celery task function | Celery tasks are plain sync functions with no event loop — this raises `RuntimeError` | Put the async logic in an `async def` helper, call it via `asyncio.run(...)` from the sync task (see `src/items/tasks.py`) |
| Using a sync `psycopg2`/`pymysql` URL in `DATABASE_URL` | The async engine needs an async-capable driver | Use `postgresql+asyncpg://...` or `mysql+aiomysql://...` |
