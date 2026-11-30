# garda-test-technique

- `uv sync` to install dependencies.
- `uv run dev` to start the API locally.
- The API reads and validates `data/data.json` once per request.
- Open `http://127.0.0.1:8000/docs` to try the endpoints in your browser.
- `uv run pytest` to run tests.

## No horizontal scaling for now.
Run a single API process with no concurrent external file writers. A shared
lock protects booking checks and saving within that process; it does not
coordinate multiple processes.