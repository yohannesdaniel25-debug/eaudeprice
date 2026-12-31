# Why the foundation is built this way

Each section covers one choice: what it is, why it was made, what it costs, and a question an interviewer might ask. The full plan is in the system design doc. This page covers what exists in the code today.

## 1. The website and the API are separate programs

**What it is.** Next.js draws the pages. FastAPI owns the data and the rules. They talk over HTTP, and only the Next.js *server* calls the API. The browser never does.

**Why.** Each side can change, be tested and be scaled alone. Because the browser never calls the API, the API needs no CORS rules. CORS is the browser mechanism that decides which other websites may call yours, and by default none may.

**Cost.** One extra network hop per page, and two programs to run.

**How they stay in agreement.** FastAPI writes a description of every request and response, called an OpenAPI schema. A tool turns it into TypeScript types. If someone renames a field in Python, the frontend stops compiling until it is fixed. CI fails if the generated files are out of date.

> *Interview: why not let Next.js query the database directly?* It would be simpler. The split pays off because the price pipeline is Python and shares its models with the API, so the rules live in one place.

## 2. The data model separates what changes from what does not

**What it is.**

```
brands -< fragrances -< variants -< listings -< price_history
                                       |
                                    retailers
```

A fragrance can also belong to a **line** of its brand, such as La Collection Privée. [looks.md](looks.md) explains lines.

`-<` means "one to many". Dior Sauvage EDT is one **fragrance**. The 100 ml bottle and the 100 ml tester are two **variants**. Each shop selling one of them has a **listing**, with the current price. Each past price is a row in **price_history**, with its shipping cost.

**Why.** This is *normalization*: each fact is stored once. If the brand name were copied onto every listing, fixing a typo would mean changing thousands of rows, and missing one would leave the data disagreeing with itself.

**Cost.** Reading a page needs *joins*, which combine rows from several tables. Indexes make these fast.

**Details worth knowing**

- **Money is stored as whole cents.** Computers store decimals in binary, where 0.1 has no exact value, so `0.1 + 0.2` gives `0.30000000000000004`. Integers are exact.
- **The database refuses bad data.** Rules such as "a price is above zero" and "a link starts with http" are constraints in Postgres, not only checks in Python. A bug in any program still cannot save a broken row. The link rule is also a security rule: it stops a poisoned feed from planting a `javascript:` link.
- **`price_history` only grows.** Rows are added when a price or the stock changes, and never edited.
- **Scent notes are not stored.** Each fragrance links to its page on Parfumo instead, because Parfumo gives no permission to copy its data. Being able to read a page does not mean you may republish it.
- **The price graph is worked out from `price_history`.** The rows record *changes*, not one price per day. To draw the lowest price, the server walks through the changes of all stores in time order, remembers each store's latest price, and writes a point whenever the lowest one moves. If nobody has stock, the line has a gap. The code is in `services/price_history.py`.
- **`listings` repeats the latest price on purpose.** It could be looked up in the history, but nearly every page needs it. Storing it twice trades a little duplication for much faster reads. This is called *denormalization*.

> *Interview: how do you stop an import from creating duplicates?* `(retailer_id, external_id)` is unique, so a second insert of the same product fails or becomes an update.

## 3. Indexes match the questions the site asks

**What it is.** An index is a sorted copy of some columns that points to the full rows, like the index of a book. Without one, Postgres reads every row, which is O(n). With one, it walks down a tree, which is O(log n). For a million rows that is about 20 steps in place of a million.

| Question | Index |
|---|---|
| Which offers exist for this variant, cheapest first? | `listings (variant_id, current_price_cents)` |
| How did this listing's price move? | `price_history (listing_id, observed_at)` |
| Which names contain "sauv"? | trigram index on `fragrances.name` and `brands.name` |

The last one is special. A normal index is sorted from the first letter, so it cannot find text in the *middle* of a name. A **trigram** index cuts each name into three-letter pieces (`sau`, `auv`, `uva`) and records which rows contain each piece.

**Cost.** Every index must be updated on each write and takes disk space, so only add one for a question you really ask.

**Good to know.** With only 28 fragrances, Postgres will often ignore these indexes, because reading a tiny table whole is faster. To see its plan, put `EXPLAIN ANALYZE` in front of a query.

## 4. The list page avoids the N+1 problem

The home page shows 24 fragrances, each with its best price. The obvious code runs 1 query for the list and then 1 per fragrance, so 25 in total. This is the **N+1 query problem**, and it gets worse as the page grows.

`best_prices()` in `services/catalog.py` asks for all of them at once, so the page always takes 3 queries. A test counts the queries for 1 item and for 10 items and fails if the numbers differ.

## 5. Slow work happens in the background

**What it is.** Three programs share one job:

1. The **scheduler** (Celery beat) is a clock. It puts jobs on a queue at set times.
2. **Redis** holds the queue.
3. The **worker** takes jobs off and runs them.

One job is a heartbeat, which records the time once a minute and proves that the whole chain works. The others refresh prices, as [price-refresh.md](price-refresh.md) explains. You can see it as `worker_last_seen` at `/health/ready`.

**Why.** Asking ten shops for prices can take a minute. If that happened while a visitor waited, one slow shop would make the site slow. With a queue, visitors only ever read what is already saved.

**The catch.** A job leaves the queue only after it *finishes*. If a worker crashes halfway, the job is not lost, but it may run twice. This is *at-least-once delivery*. So every job must be **idempotent**: running it twice must give the same result as running it once. The catalog import already works this way, and a test runs it twice to prove it.

**Why Celery and not arq.** The design doc allowed either. arq's own page now says it is in maintenance only mode, so Celery is the safer base.

## 6. Adapters hide where data comes from

`sources/base.py` defines what any source must provide: `fetch_fragrances()` or `fetch_offers()`. The import code knows only that interface. `sources/cj.py` reads stores on CJ. Adding another network means writing one new class and naming it in `registry.py`. This is the **adapter pattern**, like a travel plug: the wall differs, the device does not care.

The `source_mappings` table remembers the result of matching: "product 8812 at this shop is our Sauvage EDT 100 ml". Barcodes go there too, because one bottle can have several.

## 7. The backend uses ordinary, not async, database code

FastAPI supports both styles. *Async* lets one thread handle many waiting requests, at the price of `await` throughout and some subtle bugs. *Sync* uses one thread per request.

This project uses sync. Celery jobs are sync, so the API and the worker can share the same functions. FastAPI runs sync routes in a pool of threads, and database queries here take a few milliseconds, so the pool is far from its limit. If the load test in week 4 shows otherwise, that is the time to revisit it.

## 8. Pages are cached, and the clock is honest

The Next.js server keeps each API answer for about 10 minutes. The heading and layout are built in advance, so they show at once while the prices load. This is the outer cache layer. The Redis layer comes in week 4, after measuring, so you can state a real before and after number.

Because a page may be a few minutes old, each price shows when it was checked. A store whose price has not been checked for 48 hours is left out until it is checked again. A store without stock stays in the list, but only says "Out of stock".

## 9. Security choices already in place

| Choice | Threat it answers |
|---|---|
| Queries go through SQLAlchemy, which sends values separately from the SQL | SQL injection |
| React escapes all text, and links must be http or https | Cross-site scripting (XSS) |
| A crash shows a generic message and an id, and the details go to the log | Leaking internals to attackers |
| Settings come from environment variables, and `.env` is ignored by git | Leaked secrets |
| `X-Frame-Options: DENY` | Clickjacking: hiding your site under a fake page |
| Page size and text length have limits | One request that asks for too much |
| Production containers do not run as root | A break-in gaining full control |
| Package versions are locked, and CI actions are pinned to a commit | Supply chain attacks |

## What is not here yet

- **Login and 2FA.** To be built together, step by step. There are no user tables yet.
- **Real prices.** The refresher is ready, but no real store is connected yet.
- **Typo tolerance and ranking in search.** Search finds exact pieces of a name for now.
- **Redis cache, rate limits, alerts and deployment.**
- **Prices in other currencies.** Only US dollars are compared, because ranking euros against dollars needs exchange rates.
- **A true 404 status.** An unknown fragrance shows the "not found" page, but with status 200, because the page starts sending before the lookup finishes. Next.js tells search engines not to index it.
