# Feature 002 implementation plan

Add `POST /api/shifts/{id}/assignments` using the existing router -> service -> repository structure in `../../ARCHITECTURE.md`. Refactor existing code as needed; leave feature 001 documentation unchanged.

## 1. API contract

Accept `{"agentId": "agt_3"}`. On success, return `201` with `{"id": "asg_2", "shiftId": "shf_2", "agentId": "agt_3"}` for the original sample data.

Check in this order:

| Condition | Response |
| --- | --- |
| Shift or agent does not exist | `404` |
| Assignment count for the shift is at or above headcount | `409` |
| Agent fails existing availability rules | `422` |

Invalid request bodies return FastAPI's usual `422`. Rejections must leave the file unchanged.

## 2. File access and locking

Treat `data/data.json` as the source of truth. Keep one repository instance per application, retaining the configured path and one shared `asyncio.Lock`, with no cached dataset.

- **GET:** read and validate the file once, calculate availability from that snapshot, then discard it. No booking lock needed.
- **POST:** the service enters a small repository-provided async context that acquires the lock before loading one snapshot. All booking checks and the save use that snapshot. Exiting releases the lock, including on errors.
- **Save:** the service explicitly requests persistence after checks pass. The repository writes the complete updated JSON to a temporary file beside the original, then atomically replaces the original. Return success only after saving finishes; clean up temporary files on failure.

The service defines the booking boundary and business decisions; the repository owns locking and file operations. No separate transaction framework or generic unit-of-work abstraction is needed. Keep the lock held until any worker-thread write finishes, including during request cancellation.

Reuse current Pydantic validation and camelCase aliases. Offload blocking reads, validation, and writes to worker threads. File access or validation failures are server errors; never substitute an empty dataset or stale data.

This supports one API process and no concurrent external writers. Fresh requests see completed file changes. Database transactions, conditional writes, version tracking, and retries are outside this feature.

## 3. Service and endpoint

1. Adapt repository queries and their protocol to use the same operation snapshot. GET and POST must not reload the file for each query.
2. Reuse the existing availability logic for qualifications, inclusive expiry on the shift's UTC start date, and overlapping assignments. Allow booking to supply its snapshot to avoid a second read.
3. Add a booking service: check existence, capacity, and availability; generate an unused `asg_` ID above the highest existing numeric suffix; create and save the assignment. Return a domain result and use HTTP-independent errors.
4. Add request/response schemas and POST to the existing shifts router. Map domain results/errors to HTTP there. Wire the shared repository and services through dependency providers; remove the startup dataset cache.

After booking, subsequent GET requests reflect the saved assignment. The booked agent becomes unavailable on that shift and overlapping shifts; unrelated agents remain eligible. Preserve GET's current availability rules, without adding a capacity filter.

## 4. Verify and document

Use temporary datasets for all write tests. Cover:

- Marc's successful booking, exact response, persisted assignment, and immediate GET changes on both sample shifts.
- Missing resources, unavailable agents, full shifts, and invalid bodies; rejected bookings leave file bytes unchanged.
- Fresh file contents are used between requests, and saved bookings survive restart.
- Concurrent requests cannot exceed capacity or book the same agent onto overlapping shifts.
- A failed save preserves valid original data and releases the lock.

Retain existing availability tests and adapt repository stubs to the new contract. Run:

```powershell
uv run ruff format --check .
uv run ruff check .
uv run pyright
uv run pytest
```

Update the README with POST usage, fresh file reads, and the single-process limit. Leave the checked-in sample data and feature 001 documentation unchanged.
