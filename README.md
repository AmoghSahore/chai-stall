# Chai Stall

A lightweight Flask and PostgreSQL application for browsing chai and placing orders.

## Run locally

1. Create a PostgreSQL database named `chaistall` and ensure the configured user can create tables.
2. Create and activate a Python virtual environment, then install dependencies:

   ```sh
   python -m venv .venv
   # Activate .venv for your shell, then:
   pip install -r requirements.txt
   ```

3. Configure the database using `DATABASE_URL`, for example `postgresql://postgres:password@localhost:5432/chaistall`. Alternatively set `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, and `DB_PASSWORD`. Their local defaults are `localhost`, `5432`, `chaistall`, `postgres`, and `postgres` respectively. `DATABASE_URL` takes precedence. Set `SECRET_KEY` to a random secret outside local development.
4. Run `python app.py` and open http://localhost:5000.

The app creates its tables and inserts the three sample menu items if missing. Existing items are preserved, so additional menu items can be added later. Startup retries default to five attempts with two seconds between attempts; adjust with `DB_STARTUP_RETRIES` and `DB_RETRY_DELAY`. If the database is still unavailable, the app starts and retries initialization when the menu or order endpoint is requested.

`GET /health` checks the application process. `GET /health/db` checks PostgreSQL connectivity and returns HTTP 503 when unavailable. The main page also returns 503 while the database is unavailable.

## Tests

Run `python -m unittest discover -s tests -v`. Tests mock the database and do not require PostgreSQL.
