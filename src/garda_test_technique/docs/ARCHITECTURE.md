# API Architecture

## Stack

- FastAPI + Uvicorn; Python type hints throughout.
- Pydantic v2 for request/response schemas and JSON file validation; Pydantic Settings for configuration.
- PostgreSQL + SQLAlchemy 2.x (async) + asyncpg; Alembic for migrations.
- uv for dependency management; pytest + HTTPX for testing; Ruff + Pyright (strict) for code quality.

## Project structure

```text
app/
  main.py           # Application entry point and router registration
  routers/          # HTTP endpoints
  services/         # Business logic and transaction boundaries
  repositories/     # Data access and reusable queries, when needed
    models/         # Shared Pydantic persistence models and query results, one per file
    scheduling_protocol.py # Scheduling repository contract
    json/
      scheduling.py # JSON repository implementation
    postgres/
      base.py       # Shared SQLAlchemy declarative base
      scheduling.py # PostgreSQL scheduling queries and booking lock
      models/       # SQLAlchemy entity tables, one per file
      relations/    # Qualification association tables, one per file
  domain/           # Domain types, including service results
  schemas/          # Pydantic request/response DTOs
  core/
    config.py       # Environment-based settings
    database.py     # Engine and session factory
    dependencies.py # Dependency providers
scripts/
  __init__.py
  drop_tables/      # Explicit local database table reset; preview by default
    __init__.py
    __main__.py
  import_json/      # One-time JSON-to-PostgreSQL import tooling
    __init__.py
    __main__.py     # Command entry point
    import_scheduling.py # Import logic and transaction boundary
tests/              # API integration and business logic tests
alembic/            # Database migrations
pyproject.toml
uv.lock
.env.example
Dockerfile
```

## Architectural rules

- Dependency flow: routers → services → repositories → storage.
- Keep routers thin: handle HTTP concerns, validation, status codes and response schemas. Use `APIRouter` to group related endpoints.
- Keep business logic independent of HTTP and FastAPI. Services may use SQLAlchemy directly for simple CRUD; introduce repositories when they provide meaningful abstraction.
- Keep storage implementations in their own folders under `repositories/`: `json/` and `postgres/`. Keep each persistence model and query result model in its own file.
- Keep shared Pydantic persistence models and query results in `repositories/models/`. Both repository implementations, their protocol, services, and import tooling consume these shared types rather than models owned by a specific storage implementation.
- Keep PostgreSQL entity tables in `repositories/postgres/models/` and qualification association tables in `repositories/postgres/relations/`. `Assignment` stays an entity because it has its own ID and represents a booking. Keep the shared declarative base in `repositories/postgres/base.py`.
- Services may consume repository models. Return domain models for business results. Routers map domain results to HTTP response schemas in `schemas/`.
- Use `Depends()` at the HTTP boundary and in dependency providers. Inject dependencies explicitly into services and repositories.
- Use one database session per request, closed by a yielding dependency. Services own commit/rollback boundaries; repositories do not commit independently.
- The default application uses PostgreSQL. An explicit `create_app(data_path)` selects JSON for tests. Both repositories return the existing typed `SchedulingData` snapshot; PostgreSQL maps its rows to those Pydantic models.
- The booking service owns the PostgreSQL transaction. The PostgreSQL repository locks the assignments table before loading booking data, holding that lock until service commit/rollback. This serializes bookings across API processes and protects capacity, overlap checks, and generated assignment IDs. Availability reads do not acquire this lock.
- Use async endpoints and async I/O. Never perform blocking I/O on the event loop.
- Keep API schemas separate from ORM entities. Define explicit response models and use appropriate HTTP status codes.
- Manage schema changes through Alembic. Store configuration in environment variables; never commit secrets.
- Keep one-time data transfer tools in `scripts/`, outside the application package. The JSON importer reuses application settings, validation, and PostgreSQL models and owns its import transaction. Run it from the project root with `uv run python -m scripts.import_json`. Keep ongoing schema migrations in `alembic/`.
- Prefer simple, typed, idiomatic Python. Avoid speculative abstractions, generic repositories and unnecessary interfaces.
- Define each `typing.Protocol` in its own module within the package it belongs to. Name the module with the `_protocol.py` suffix, for example `repositories/scheduling_protocol.py`.

## Quality and workflow

- Manage dependencies with `uv add`; commit `uv.lock`.
- Prioritize API integration tests and tests for nontrivial business logic. Use dependency overrides where appropriate.
- Run `uv run ruff format --check .`, `uv run ruff check .`, `uv run pyright` and `uv run pytest` before completing changes.
- Follow existing project conventions. Do not introduce new frameworks, architectural layers or dependencies without a concrete need.
