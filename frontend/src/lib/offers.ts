import type { SizeSection } from "@/components/size-select";

import type { Offer } from "./api";
import { money, sizeLabel } from "./format";

export type OfferGroup = { key: string; offers: Offer[] };

/** Puts saved and live offers in one list, in the same order as the API sorts each of them. */
export function mergeOffers(saved: Offer[], live: Offer[]): Offer[] {
  return [...saved, ...live].toSorted(
    (a, b) =>
      Number(b.in_stock) - Number(a.in_stock) || a.price_per_ml_cents - b.price_per_ml_cents,
  );
}

/**
 * Splits offers by size and kind, because a tester is not a fair comparison with a full
 * bottle. The API already sorted the offers, and each group keeps that order.
 */
export function groupOffers(offers: Offer[]): OfferGroup[] {
  const groups = new Map<string, Offer[]>();
  for (const offer of offers) {
    const key = `${offer.kind}-${offer.size_ml}`;
    groups.set(key, [...(groups.get(key) ?? []), offer]);
  }
  return [...groups]
    .map(([key, items]) => ({ key, offers: items }))
    .sort(
      (a, b) =>
        Number(b.offers[0].kind === "bottle") - Number(a.offers[0].kind === "bottle") ||
        a.offers[0].kind.localeCompare(b.offers[0].kind) ||
        a.offers[0].size_ml - b.offers[0].size_ml,
    );
}

/** The offer worth headlining. A sold out price must never be the headline. */
export function bestOffer(offers: Offer[]): Offer | undefined {
  return offers.find((offer) => offer.in_stock);
}

/** The size with the lowest price, preferring full bottles. This matches the search page. */
export function defaultGroup(groups: OfferGroup[]): OfferGroup | undefined {
  const priced = groups.filter((group) => bestOffer(group.offers));
  const bottles = priced.filter((group) => group.offers[0].kind === "bottle");
  const candidates = bottles.length > 0 ? bottles : priced;
  const price = (group: OfferGroup) => bestOffer(group.offers)!.price_cents;
  return candidates.toSorted((a, b) => price(a) - price(b))[0] ?? groups[0];
}

const SECTIONS: [Offer["kind"], string][] = [
  ["bottle", "Bottles"],
  ["tester", "Testers"],
  ["decant", "Decants"],
  ["gift_set", "Gift sets"],
];

/** The choices of the size menu: "5 ml decant, from $20.00". */
export function sizeSections(groups: OfferGroup[]): SizeSection[] {
  return SECTIONS.map(([kind, title]) => ({
    title,
    options: groups
      .filter((group) => group.offers[0].kind === kind)
      .map(({ key, offers }) => {
        const best = bestOffer(offers);
        const price = best ? `from ${money(best.price_cents, best.currency)}` : "out of stock";
        return { key, label: `${sizeLabel(offers[0])}, ${price}` };
      }),
  })).filter((section) => section.options.length > 0);
}
