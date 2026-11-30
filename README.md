# garda-test-technique

## Run Feature 001

From the repository root, run `uv run garda-test-technique`. The API loads
`data/data.json` at startup. Try `GET /api/shifts/shf_2/available-agents`
at `http://127.0.0.1:8000` or open `http://127.0.0.1:8000/docs` to
try the endpoint in your browser.

Qualification expiry dates are inclusive and compared with the UTC date
on which the shift starts. Run the tests with `uv run pytest`.