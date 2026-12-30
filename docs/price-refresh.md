# How prices stay fresh

Every store is refreshed once an hour, or every two hours if you choose that for a store. This page explains how, why it is built this way, and what an interviewer might ask.

**What is real today.** The refresher works and is tested with 15 pretend stores. It has not talked to a real store yet, because that needs a CJ account. CJ is the affiliate network that carries the product lists of FragranceX, Jomashop and others.

## Add a real store

1. Join [CJ](https://www.cj.com) as a publisher and apply to the store inside CJ. The store has to accept you.
2. Copy `backend/.env.example` to `backend/.env`, and fill in `CJ_API_TOKEN`, `CJ_COMPANY_ID` and `CJ_WEBSITE_ID`.
3. Run `docker compose up --build`, then add the store. The store id is its advertiser id in CJ.

```sh
docker compose exec api python -m app.prices add FragranceX fragrancex.com --source cj --store-id 1234567
docker compose exec api python -m app.prices preview FragranceX
```

`preview` reads up to 1,000 products and shows how they match, without saving anything. Do this first for each new store. For a refresh every two hours, add `--every 120`.

Other commands: `status` shows when each store ran and what went wrong, `reviews` lists offers that wait for you, and `accept 12` or `reject 12` answers one.

## One refresh from start to end

```
every minute          the scheduler asks Postgres: which stores are due?
   |
   v
Redis queue           one job per due store
   |
   v
worker                lock the store -> read a page -> match -> check -> save -> next page
   |
   v
Postgres              listings (price now), price_history (changes), offer_reviews (unsure)
```

1. **Schedule.** Each store has a row in `store_feeds` with its interval and `next_run_at`.
2. **Fetch.** A CJ request returns up to 1,000 products of one store.
3. **Clean.** "3.4 oz, $79.05" becomes 100 ml and 7905 cents.
4. **Match.** The title is compared with our catalog.
5. **Check.** A price far from the expected one is held back.
6. **Save.** `listings` gets the new price and time. `price_history` gets a row only if the price, shipping or stock changed.
7. **Clean up.** Bottles that left the store's list are marked as out of stock.

## 1. Can 15 stores really refresh every hour?

**The math.** We send at most one request every 2.5 seconds to CJ, which is 24 a minute, or 1,440 an hour. Shared by 15 stores, that is 96 requests per store. At 1,000 products each, every store could have 96,000 products. A discounter with 20,000 products needs 20 requests.

**Why this works.** We ask for a store's *whole list*, not for one bottle at a time. Asking per bottle grows with stores x bottles: 15 stores x 1,000 bottles is 15,000 requests an hour. This is called **batching**, and it is the most useful trick when you have a request limit.

CJ's product search pages do not publish a limit. Its older APIs allow 25 requests a minute, so we stay under that. To change it, set `CJ_SECONDS_BETWEEN_REQUESTS`.

**What we cannot control.** Asking every hour does not make a store update every hour. If a store sends its list to CJ once a day, its prices only change once a day. `status` shows "store updated" for this reason, so you can see which stores are worth asking hourly.

> *Interview: how would you handle 150 stores?* Measure first. Requests are the limit, not computers, so more workers would not help. Options are a longer interval for stores that rarely change, asking only for our brands, or CJ's bulk download.

## 2. Stores take turns

**What it is.** Each store has its own fixed minute, such as 23 past every hour.

**Why.** If all 15 started at 12:00, there would be a burst of work and then 50 idle minutes. This is the **thundering herd** problem.

**How.** The minute comes from `store id x 0.618...`, keeping only the part after the decimal point. Multiples of the golden ratio land far apart, for any number of stores. Adding store 16 does not move the other 15. Dividing the hour by the number of stores would move all of them.

## 3. The plan lives in the database, not in the queue

**The problem.** A queue can lose a message if Redis restarts, and can deliver one twice.

**The answer.** Postgres holds the truth. When a store is queued, `next_run_at` moves 15 minutes ahead. If the job finishes, it sets the next hourly slot. If the worker dies, nobody does, so after 15 minutes the store is simply due again. This is a **lease**: you may hold the job for a limited time, not forever.

**Order matters.** The job is queued *before* the database commits. A crash in between queues a store twice, which is harmless. The other order could mark a store as queued when it never was, and it would be skipped.

> *Interview: how do you get exactly-once delivery?* In practice you do not. You accept at-least-once delivery and make the work **idempotent**, so a repeat changes nothing.

## 4. Two workers never refresh the same store at once

If two did, both could see "price changed" and both add a history row. This is a **race condition**. The worker first takes an **advisory lock** in Postgres, which is a lock on a number we choose, not on a row. If the worker crashes, its connection closes and Postgres frees the lock. A lock stored as a value in a table would stay locked forever.

## 5. The speed limit is shared

Four workers run at once. If each counted its own requests, together they would send four times too many. So the last used time slot is stored in Redis. A small script reads it and reserves the next one in a single step that nothing can interrupt, which is called an **atomic** operation.

## 6. Failures

| What goes wrong | What happens |
|---|---|
| Timeout, "too busy" (429) or a server error (5xx) | Wait 1, 2, then 4 seconds and try again. A 429 may name a longer wait, which is respected |
| Wrong token, or a request that CJ rejects | Stop at once. Repeating it can never work |
| Still failing | Try the store again after 5, 10, 20, 40, then 60 minutes |
| One broken product | Skip it and save the rest |
| The list is empty, or more than half of our bottles are gone | Report an error, and do not mark anything as sold out |
| A worker crashes | The store is due again after 15 minutes. Finished pages are already saved |

Waiting longer each time is **exponential backoff**. A small random extra wait, called **jitter**, stops jobs that failed together from retrying together. One failing store never blocks the others.

## 7. Matching prefers silence over a wrong answer

Showing the price of Sauvage Elixir for Sauvage is worse than showing nothing. So the matcher takes the title apart: size, strength (EDT, EDP), brand and filler words such as "spray". The words that are left must be *exactly* the name.

| Title | Result |
|---|---|
| Sauvage Cologne by Christian Dior EDT Spray 3.4 oz | Sauvage EDT 100 ml |
| Sauvage Elixir 2 oz | Ignored. "Elixir" is left over, so it is another product |
| Acqua Di Gio Pour Homme EDT 3.4 oz | Held for you. "Pour Homme" may or may not matter |
| Light Blue Cologne EDT 4.2 oz | Held for you. "Cologne" often means the men's version, and ours is for women |

When you accept a match, its barcode (GTIN) is remembered too, so the same bottle at the other 14 stores matches by itself.

**Cost.** Some real offers are missed when a store writes titles in an unusual way. `preview` shows this, and each case is a one line test in `tests/test_offer_matching.py`. This problem is called **entity resolution**. Choosing fewer but correct matches is choosing **precision** over **recall**.

## 8. Strange prices wait for a person

A price is held if it is below 30% or above 4 times the expected one. The expected price is the store's own last price. For a new listing, it is the middle price (median) of the other stores. The old price stays until you decide, or until it is 48 hours old and gets hidden.

The median is used and not the average, because one wrong price of $9,000 would pull the average up but hardly moves the median.

## Why eBay is not connected

eBay was the first store in the plan. Its [API license](https://developer.ebay.com/develop/get-started/api-license-agreement) changes that:

- eBay offers must be kept visually separate from offers of other stores, so they may not be rows in our price table.
- Listings must be at most 6 hours older than on eBay. Copies must be deleted when no longer needed, which makes a long price history doubtful.
- Live access [needs eBay's approval](https://www.developer.ebay.com/api-docs/buy/buy-requirements.html), and it is not guaranteed.

A separate "Also on eBay" box could work later. It would be one more adapter in `backend/app/sources`.

## Not here yet

- Emails when a price reaches a target, because there are no accounts yet.
- Clearing a Redis cache after a change, because that cache does not exist yet. Pages are up to about 10 minutes behind the database.
- A page for reviews. The commands above do the job until there is a login to protect such a page.
