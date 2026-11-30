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
    models/         # Repository persistence models and query results, one per file
  domain/           # Domain types, including service results
  schemas/          # Pydantic request/response DTOs
  core/
    config.py       # Environment-based settings
    database.py     # Engine and session factory
    dependencies.py # Dependency providers
tests/              # API integration and business logic tests
alembic/            # Database migrations
pyproject.toml
uv.lock
.env.example
Dockerfile
```

## Architectural rules

- Dependency flow: routers → services → repositories → storage. Storage is the local JSON file in Feature 001 and a database in a later iteration.
- Keep routers thin: handle HTTP concerns, validation, status codes and response schemas. Use `APIRouter` to group related endpoints.
- Keep business logic independent of HTTP and FastAPI. Services may use SQLAlchemy directly for simple CRUD; introduce repositories when they provide meaningful abstraction.
- In Feature 001, treat the validated JSON data as the typed persistence store. Keep each persistence model and query result model in its own file in `repositories/models/`. The repository returns validated persistence models or query results such as `AssignedShiftWindow`.
- Services may consume repository models. Return domain models for business results. Routers map domain results to HTTP response schemas in `schemas/`.
- Use `Depends()` at the HTTP boundary and in dependency providers. Inject dependencies explicitly into services and repositories.
- Use one database session per request, closed by a yielding dependency. Services own commit/rollback boundaries; repositories do not commit independently.
- Use async endpoints and async I/O. Never perform blocking I/O on the event loop.
- Keep API schemas separate from ORM entities. Define explicit response models and use appropriate HTTP status codes.
- Manage schema changes through Alembic. Store configuration in environment variables; never commit secrets.
- Prefer simple, typed, idiomatic Python. Avoid speculative abstractions, generic repositories and unnecessary interfaces.
- Define each `typing.Protocol` in its own module within the package it belongs to. Name the module with the `_protocol.py` suffix, for example `repositories/scheduling_protocol.py`.

## Quality and workflow

- Manage dependencies with `uv add`; commit `uv.lock`.
- Prioritize API integration tests and tests for nontrivial business logic. Use dependency overrides where appropriate.
- Run `uv run ruff format --check .`, `uv run ruff check .`, `uv run pyright` and `uv run pytest` before completing changes.
- Follow existing project conventions. Do not introduce new frameworks, architectural layers or dependencies without a concrete need.
