# Feature 001 implementation plan

Implement `GET /api/shifts/{id}/available-agents`. Return a JSON array of agents with `id` and `name`, using `200 OK` with `[]` when a known shift has nobody available and `404 Not Found` when the shift ID is unknown.

## 1. Define the models from `data/data.json`

Use Pydantic v2 to validate the file at startup and represent the typed records. Use Python `snake_case` field names and Pydantic aliases for the camelCase JSON keys.

| Model | Python fields and types | JSON shape |
| --- | --- | --- |
| `SchedulingData` | `agents: list[Agent]`, `shifts: list[Shift]`, `assignments: list[Assignment]` | Root object with three arrays. Used when loading the file. |
| `Agent` | `id: str`, `name: str`, `qualifications: list[Qualification]` | An agent embeds its qualifications. Agent IDs are strings such as `agt_1`. |
| `Qualification` | `code: str`, `expires_on: date` | `expiresOn` is a calendar date such as `2027-03-31`. Codes match the strings in a shift's `requiredQualifications`. |
| `Shift` | `id: str`, `site: str`, `start: datetime`, `end: datetime`, `required_qualifications: list[str]`, `headcount: int` | `start` and `end` are full ISO 8601 timestamps with a UTC offset. Alias `requiredQualifications` and default to an empty list when omitted. |
| `Assignment` | `id: str`, `shift_id: str`, `agent_id: str` | Alias `shiftId` and `agentId`. Each ID references a record in the corresponding top-level array. |
| `AssignedShiftWindow` | `agent_id: str`, `start: datetime`, `end: datetime` | Repository result built by joining an assignment's `shiftId` to a shift's `id`. |
| `AvailableAgentResponse` | `id: str`, `name: str` | Public response item in `schemas/`. The endpoint returns a list of these. |

Keep `site` and `headcount` in `Shift` to represent the source data. Eligibility uses the shift's time window and qualification codes.

## 2. Build a read-only JSON repository

Feature 001 uses `data/data.json` as its approved data source. Put the local file implementation in `repositories/` and preserve the router → service → repository dependency flow.

1. Define three async operations for the service: `get_shift(shift_id: str) -> Shift | None`, `list_agents() -> list[Agent]`, and `list_assigned_shift_windows() -> list[AssignedShiftWindow]`. Each repository implementation handles its own storage and returns the same record types.
2. Load and validate `SchedulingData` once during FastAPI startup. Offload the blocking file read and parsing to a worker thread. Require timezone-aware shift timestamps and normalize them to UTC. Check that IDs are unique within each collection, every assignment references an existing agent and shift, and each shift ends after it starts. Use a shift lookup keyed by `id` to resolve assignment windows.
3. Use a dependency provider to inject the JSON repository into the availability service. A future database repository can implement the same operations and be wired through that provider using a request-scoped session. The endpoint and availability rules can stay as written when the data source changes.

## 3. Implement availability in the service

1. Find the requested shift. Report a missing shift to the router before evaluating agents.
2. Take the requested shift's UTC start date. For each agent, match each code in `shift.required_qualifications` to a record in `agent.qualifications` with `expires_on >= start_date`. An empty list passes this check for every agent. Expiration applies only to required qualifications.
3. Compare the assigned shift windows returned by the repository with the requested window. An assignment blocks its agent when `requested.start < assigned.end` and `assigned.start < requested.end`. Strict comparisons allow shifts that touch at either boundary. The requested shift itself is included in this check, so an agent already assigned to it is excluded.
4. Return the agents who pass both checks. Compare full datetimes so dates on either side of midnight are handled correctly.

## 4. Expose the HTTP endpoint

Register a shifts `APIRouter` in the FastAPI entry point. Use an async handler with `Depends()` to obtain the service. Translate a missing shift to `404` and map each returned `Agent` to `AvailableAgentResponse`.

## 5. Verify the sample data and edge cases

| Case | Expected result |
| --- | --- |
| GET for `shf_1` and `shf_2` using the sample file | Each returns `200` with `[{"id":"agt_3","name":"Marc Tremblay"}]`. |
| Load the sample JSON and resolve `asg_1` | The file contains three agents, two shifts, and one assignment. The assignment yields Jordan's `shf_1` UTC time window. |
| Load a fixture with an unresolved assignment reference | Startup validation reports the invalid reference. |
| Unknown shift ID | Returns `404`. |
| Known shift with all agents filtered out | Returns `200` with `[]`. |
| Agent missing one of multiple required qualifications | Agent is excluded. |
| Required qualification expires before, on, or after the shift's UTC start date | The prior date fails. The same date and later dates pass. |
| Empty or omitted requirements | Agents pass the qualification check. Overlapping assignments still exclude them. |
| Qualified agent already assigned to the requested shift or another overlapping overnight shift | Agent is excluded in both cases. Test with an agent who meets every qualification to isolate the booking rule. |
| Booking ends at the requested shift's start, starts at its end, or is otherwise disjoint | Agent remains eligible. |

Use pytest with a stub repository for the service rules and HTTPX with the actual JSON repository for the sample endpoint cases. This exercises both the repository contract and the startup wiring. Run `uv run ruff format --check .`, `uv run ruff check .`, `uv run pyright`, and `uv run pytest`. Add the run command and UTC expiry assumption to the README, then commit the completed iteration before starting Iteration 2.
