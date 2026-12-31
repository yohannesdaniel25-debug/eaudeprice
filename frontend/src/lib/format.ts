import type { FragranceSummary, Offer } from "./api";

export function money(cents: number, currency: string): string {
  return new Intl.NumberFormat("en-US", { style: "currency", currency }).format(cents / 100);
}

const CONCENTRATIONS: Record<FragranceSummary["concentration"], string | null> = {
  parfum: "parfum",
  edp: "eau de parfum",
  edt: "eau de toilette",
  edc: "eau de cologne",
  other: null,
};

/** "Dior, eau de toilette, 2015", leaving out whatever is unknown. */
export function describe(fragrance: FragranceSummary): string {
  return [
    fragrance.brand.name,
    CONCENTRATIONS[fragrance.concentration],
    fragrance.release_year,
  ]
    .filter(Boolean)
    .join(", ");
}

const KINDS: Record<Offer["kind"], string> = {
  bottle: "bottle",
  tester: "tester",
  decant: "decant",
  gift_set: "gift set",
};

/** "5 ml decant". Always names the kind, so a small decant never looks like a cheap bottle. */
export function sizeLabel(offer: Pick<Offer, "kind" | "size_ml">): string {
  return `${offer.size_ml} ml ${KINDS[offer.kind]}`;
}

export function shippingLabel(offer: Offer): string {
  if (offer.shipping_cents === null) return "Not known";
  if (offer.shipping_cents === 0) return "Free";
  return money(offer.shipping_cents, offer.currency);
}

export function timeAgo(date: string, now: number): string {
  const minutes = Math.max(0, Math.floor((now - Date.parse(date)) / 60_000));
  if (minutes < 1) return "just now";
  if (minutes < 60) return plural(minutes, "minute");
  if (minutes < 48 * 60) return plural(Math.floor(minutes / 60), "hour");
  return plural(Math.floor(minutes / (24 * 60)), "day");
}

function plural(count: number, unit: string): string {
  return `${count} ${unit}${count === 1 ? "" : "s"} ago`;
}
