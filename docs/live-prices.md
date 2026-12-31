# How live prices work

Eight stores are asked for their price while you look at a fragrance: Olfactory Factory, Arvella, Fragrance Lord, Maple Prime, Fragrance Nevaeh, Aura Fragrance, Venba Fragrance and FragFlex. They all run on Shopify, and none of them needs an account or a key. This page explains how it works, why it is built this way, and what an interviewer might ask.

## Why these stores are not in the hourly refresher

[Shopify's rules](https://shopify.dev/docs/agents/catalog) allow showing prices to shoppers, but a price may be kept for at most 10 minutes, and copying a whole catalog is not allowed. The [hourly refresher](price-refresh.md) does both of those things, so it cannot be used here.

| | Hourly refresher | Live prices |
|---|---|---|
| Who starts it | A clock | A person who opens a page |
| Kept for | As long as we want, in Postgres | 9 minutes, in Redis |
| Price graph | Yes | No, history may not be kept |
| "Lowest price" in search | Yes | No |
| If the store is down | The last price stays | The store is missing from the page |

## One page view from start to end

```
browser -> web: show the saved prices at once
           web -> api: any live prices?
                  api -> Redis: is there an answer under 9 minutes old?
                         yes -> use it (about 5 ms)
                         no  -> ask all 8 stores together (about 1 second)
                                match -> keep in Redis -> answer
browser <- web: the table updates itself
```

## The ideas behind it

**Cache-aside.** The code looks in the cache first. Only when the answer is missing does it ask the store, and then it keeps the answer for the next visitor. "Aside" means that the app does this work itself, and the cache is just storage next to it. Entries delete themselves after a *time to live* (TTL).

**Asking at the same time.** Eight requests of one second would take eight seconds in a row. Sent together, they take as long as the slowest one. This works well because the program is only waiting, not calculating. It is called *concurrent I/O*, and `asyncio.gather` does it.

**A deadline.** All stores together get 3 seconds. A slower store is left out and named on the page, so nobody mistakes a missing store for an expensive one. This is *graceful degradation*: a part breaks, and the rest keeps working.

**Remembering failures.** If a store is down, that is also cached, for 1 minute. Without it, every visitor would wait 3 seconds for the same broken store. If a store answers "too many requests" with a waiting time, that time is respected.

**One request for many visitors.** When a popular entry expires and 100 people open the page, all 100 would ask the stores. This is a *cache stampede*. Here the first visitor sets a claim in Redis with `SET NX`, which means "only if it is not there yet". Redis does one command at a time, so exactly one visitor wins. The others wait for that answer.

**Giving the database connection back.** The app has 20 database connections. If each page kept one while waiting for stores, 20 slow pages would stop the whole site, even search. So the connection is returned before the waiting starts.

**Streaming.** The page is sent in two parts. Saved prices come first, and the live ones replace that part when they arrive. React calls this *Suspense*.

## Why some offers are left out

A wrong price is worse than a missing one. With the refresher, a person can review an unsure match. A live price is gone in 9 minutes, so only certain matches are shown. Left out are:

- Titles that do not say EDT, EDP or parfum, such as "Creed Aventus 100ml".
- Titles where neither the name nor the page address says the brand.
- Bottles under 20 ml, unless the store calls them a decant, sample or tester. "8 ml Travel Spray" could be sealed or refilled.
- Sets, refills, damaged bottles and bottles without a box.

Creed sells both Aventus and Aventus Cologne. The matcher used to treat them as the same bottle, because many stores add "cologne" to anything for men. That is fixed for the hourly refresher too.

## Known limits

- **Shipping is not compared.** It depends on where the buyer lives, so every price on the site is without it. A store that looks cheapest may not be after shipping, and the page says so.
- **The search page does not count live prices.** Its "lowest price" comes from saved prices only.
- **Each store gets one search with 10 products.** A store with many versions of one name may have the right one further down.

## Before the site goes online

Shopify wants the address of a small file that describes the app asking. During development, the code uses Shopify's own sample file. When the site has an address, publish [our own profile](https://shopify.dev/docs/agents/profiles) and set `SHOPIFY_AGENT_PROFILE_URL`.

To add a Shopify store, add one line to `STORES` in `backend/app/sources/shopify.py`. To switch live prices off, set `LIVE_PRICES=false`.

## Questions an interviewer might ask

**Why not cache in the browser or in Next.js too?** Ages add up. Two caches of 9 minutes can show a price that is 18 minutes old. The limit covers the total, so there is one cache.

**What if Redis goes down?** No live prices are shown. Asking the stores without a cache would send them a request for every single visit, right when nothing limits it.

**Why is the claim never deleted?** Picture a visitor who looks in the cache just before the answer is saved. If the claim were deleted right after saving, this visitor could claim again and ask a second time. So the claim just expires after 5 seconds. This kind of bug is a *race condition*.

**How would this grow to 100 stores?** Asking 100 stores per page is too much for everyone. Then it helps to remember which stores sell which fragrance, and to ask only those.
