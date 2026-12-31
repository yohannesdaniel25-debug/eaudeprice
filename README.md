# EauDePrice

Find the cheapest price for a fragrance across stores.

**Status:** the foundation is in place. You can search and open fragrances. The 28 starter fragrances are real products, but their years were typed in by hand and not checked against a source. Prices from 8 real stores are looked up live when you open a fragrance. The three Demo Shops and their prices are made up, and get replaced when real stores are connected to the hourly price refresher, which waits for a CJ account.

## Run it

You need [Docker](https://docs.docker.com/get-started/get-docker/).

```sh
docker compose up --build
```

| Open | What it is |
|---|---|
| http://localhost:3000 | The website |
| http://localhost:8000/docs | The API, with a form to try each call |
| http://localhost:8000/health/ready | Whether the database, Redis and the worker are up |

Code changes in the API and the website show up on their own. After changing a background job, run `docker compose restart worker`.

To stop, press Ctrl+C. To also erase the database, run `docker compose down -v`.

## How it fits together

```
browser -> web (Next.js) -> api (FastAPI) -> Postgres
                                          -> Redis
                                          -> 8 Shopify stores (live prices)
           scheduler -> Redis queue -> worker -> Postgres
```

| Folder | What is inside |
|---|---|
| `backend/app/models` | Database tables |
| `backend/app/api` | API routes. They stay thin and call `services` |
| `backend/app/services` | Queries and rules |
| `backend/app/sources` | Adapters for catalog and price sources, such as CJ |
| `backend/app/prices.py` | Commands to add stores and review unsure offers |
| `backend/app/worker` | Background jobs and their schedule |
| `backend/app/seed` | Starter fragrances and made-up prices |
| `backend/alembic/versions` | Database migrations |
| `frontend/src/app` | Pages |
| `frontend/src/app/globals.css` | All colors, fonts and corners, as CSS variables |
| `frontend/src/lib/api.ts` | The only file that calls the API |

[docs/foundation.md](docs/foundation.md) explains why it is built this way. [docs/price-refresh.md](docs/price-refresh.md) explains how prices stay fresh, and how to add a store. [docs/live-prices.md](docs/live-prices.md) explains the stores that are asked live. [docs/looks.md](docs/looks.md) explains the lettering and bottle of each fragrance line.

## Common tasks

Run the checks that CI runs:

```sh
docker compose exec api pytest
docker compose exec api sh -c "ruff check . && ruff format --check . && mypy"
docker compose exec web sh -c "npm run lint && npm run typecheck"
```

Change the database: edit the models, create a migration, read the generated file, then apply it.

```sh
docker compose exec api alembic revision --autogenerate -m "add users"
docker compose exec api alembic upgrade head
```

Change what the API returns: edit `backend/app/schemas`, then update the TypeScript types. TypeScript will point at every place in the frontend that needs a change.

```sh
docker compose exec -T api python scripts/export_openapi.py > backend/openapi.json
cd frontend && npm install && npm run generate:api
```
