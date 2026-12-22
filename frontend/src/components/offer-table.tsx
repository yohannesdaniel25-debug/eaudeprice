import type { Offer } from "@/lib/api";
import { money, shippingLabel, timeAgo } from "@/lib/format";

import { StoreLink } from "./store-link";

type Props = { offers: Offer[]; best: Offer | undefined; now: number };

/** A table on wide screens and stacked rows on phones, so nobody has to scroll sideways. */
export function OfferTable({ offers, best, now }: Props) {
  return (
    <>
      <table className="hidden w-full border-separate border-spacing-0 text-left md:table">
        <thead className="text-sm">
          <tr className="*:h-11 *:border-b-2 *:border-ink *:pr-3 *:font-semibold">
            <th scope="col" className="pl-3">
              Store
            </th>
            <th scope="col">Bottle</th>
            <th scope="col">Shipping</th>
            <th scope="col">Total</th>
            <th scope="col">Per ml</th>
            <th scope="col">Checked</th>
            <th scope="col">
              <span className="sr-only">Link</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {offers.map((offer) => (
            <tr
              key={offer.listing_id}
              className={`*:h-16 *:border-b *:border-line *:pr-3 ${rowColor(offer, best)}`}
            >
              <th scope="row" className="pl-3">
                {offer.retailer}
                <Warning offer={offer} />
              </th>
              <td>{money(offer.price_cents, offer.currency)}</td>
              <td>{shippingLabel(offer)}</td>
              <td className="font-bold">{money(offer.total_cents, offer.currency)}</td>
              <td className="text-xl font-bold">
                {money(offer.price_per_ml_cents, offer.currency)}
              </td>
              <td className="text-muted">{timeAgo(offer.last_checked_at, now)}</td>
              <td>
                <StoreLink offer={offer} primary={offer === best} className="min-h-11 w-full">
                  Go to store
                </StoreLink>
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      <ul className="border-t-2 border-ink md:hidden">
        {offers.map((offer) => (
          <li key={offer.listing_id} className={`border-b border-line ${rowColor(offer, best)}`}>
            <a
              href={offer.url}
              rel="sponsored noopener"
              className="flex min-h-15 items-center gap-3 px-3 py-2"
            >
              <span className="flex-1">
                <span className="block font-bold">{offer.retailer}</span>
                <span className="block text-[13px] text-muted">{phoneTotal(offer)}</span>
                <span className="block text-[13px] text-muted">
                  Checked {timeAgo(offer.last_checked_at, now)}
                </span>
                <Warning offer={offer} />
              </span>
              <span className="text-xl font-bold">
                {money(offer.price_per_ml_cents, offer.currency)}
              </span>
            </a>
          </li>
        ))}
      </ul>
    </>
  );
}

function rowColor(offer: Offer, best: Offer | undefined): string {
  if (offer === best) return "bg-accent-tint";
  return offer.in_stock && !offer.is_stale ? "" : "text-muted";
}

function Warning({ offer }: { offer: Offer }) {
  const text = !offer.in_stock ? "Out of stock" : offer.is_stale ? "Old price, check first" : null;
  return text && <span className="block text-[13px] font-normal">{text}</span>;
}

function phoneTotal(offer: Offer): string {
  const total = money(offer.total_cents, offer.currency);
  if (offer.shipping_cents === null) return `${total}, shipping not known`;
  return `${total} with ${offer.shipping_cents === 0 ? "free " : ""}shipping`;
}
