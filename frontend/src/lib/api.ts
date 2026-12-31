/** All calls to the Python API go through this file, and they only run on the server. */
import { cacheLife } from "next/cache";
import { connection } from "next/server";
import createClient from "openapi-fetch";

import type { components, operations, paths } from "./api-types";

export type FragranceDetail = components["schemas"]["FragranceDetail"];
export type FragranceSummary = components["schemas"]["FragranceSummary"];
export type Offer = components["schemas"]["OfferOut"];
export type LiveOffers = components["schemas"]["LiveOffersOut"];
export type PriceHistory = components["schemas"]["PriceHistoryOut"];
export type ListQuery = NonNullable<operations["listFragrances"]["parameters"]["query"]>;

const api = createClient<paths>({
  baseUrl: process.env.API_URL ?? "http://localhost:8000",
});

const TIMEOUT_MS = 5000;

export const HISTORY_DAYS = 90;

/** Pages may be up to 10 minutes old. Prices change every few hours, so that is fine. */
const CATALOG_CACHE = { stale: 300, revalidate: 600, expire: 3600 };

export async function listFragrances(query: ListQuery) {
  "use cache";
  cacheLife(CATALOG_CACHE);

  const { data, response } = await api.GET("/api/v1/fragrances", {
    params: { query },
    signal: AbortSignal.timeout(TIMEOUT_MS),
  });
  if (!data) throw new Error(`Listing fragrances failed with status ${response.status}`);
  return data;
}

/** Returns null when there is no such fragrance. Any other failure throws and is not cached. */
export async function getFragrance(slug: string) {
  "use cache";
  cacheLife(CATALOG_CACHE);

  const { data, response } = await api.GET("/api/v1/fragrances/{slug}", {
    params: { path: { slug } },
    signal: AbortSignal.timeout(TIMEOUT_MS),
  });
  if (response.status === 404) return null;
  if (!data) throw new Error(`Loading ${slug} failed with status ${response.status}`);
  // The page needs a fixed "now" to turn a check time into "2 hours ago".
  return { fragrance: data, loadedAt: Date.now() };
}

/**
 * Never cached here. The API already keeps live prices for 9 minutes, and Shopify does not allow
 * more than 10, so a second cache on top would break that rule.
 *
 * A failure is not thrown, because the saved prices are still worth showing.
 */
export async function getLiveOffers(slug: string): Promise<{ live: LiveOffers; loadedAt: number }> {
  // Only for a person who opens the page, not when Next.js prepares pages ahead of time.
  await connection();
  let live: LiveOffers = { offers: [], failed_stores: ["the live stores"] };
  try {
    const { data } = await api.GET("/api/v1/fragrances/{slug}/live-offers", {
      params: { path: { slug } },
      signal: AbortSignal.timeout(TIMEOUT_MS),
      cache: "no-store",
    });
    if (data) live = data;
  } catch (error) {
    console.error(`Live prices for ${slug} failed`, error);
  }
  return { live, loadedAt: Date.now() };
}

export async function getPriceHistory(slug: string, size_ml: number, kind: Offer["kind"]) {
  "use cache";
  cacheLife(CATALOG_CACHE);

  const { data, response } = await api.GET("/api/v1/fragrances/{slug}/price-history", {
    params: { path: { slug }, query: { size_ml, kind, days: HISTORY_DAYS } },
    signal: AbortSignal.timeout(TIMEOUT_MS),
  });
  if (!data) throw new Error(`Price history for ${slug} failed with status ${response.status}`);
  return data;
}
