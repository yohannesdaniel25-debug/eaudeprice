import type { Offer } from "@/lib/api";
import { money, sizeLabel, timeAgo } from "@/lib/format";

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
            <th scope="col">Price</th>
            <th scope="col">Per ml</th>
            <th scope="col">Checked</th>
            <th scope="col">
              <span className="sr-only">Link</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {offers.map((offer) => (
            <TableRow key={offer.id} offer={offer} isBest={offer === best} now={now} />
          ))}
        </tbody>
      </table>

      <ul className="border-t-2 border-ink md:hidden">
        {offers.map((offer) => (
          <li
            key={offer.id}
            className={`border-b border-line ${offer === best ? "bg-tint" : ""}`}
          >
            <PhoneRow offer={offer} now={now} />
          </li>
        ))}
      </ul>
    </>
  );
}

/** On every row, so the price is never read without the size it belongs to. */
function Size({ offer }: { offer: Offer }) {
  return <span className="block text-[13px] font-normal text-muted">{sizeLabel(offer)}</span>;
}

function TableRow({ offer, isBest, now }: { offer: Offer; isBest: boolean; now: number }) {
  const checked = <td className="text-muted">{timeAgo(offer.last_checked_at, now)}</td>;
  if (!offer.in_stock) {
    return (
      <tr className="text-muted *:h-16 *:border-b *:border-line *:pr-3">
        <th scope="row" className="pl-3">
          {offer.retailer}
          <Size offer={offer} />
        </th>
        <td>Out of stock</td>
        <td />
        {checked}
        <td />
      </tr>
    );
  }
  return (
    <tr className={`*:h-16 *:border-b *:border-line *:pr-3 ${isBest ? "bg-tint" : ""}`}>
      <th scope="row" className="pl-3">
        {offer.retailer}
        <Size offer={offer} />
      </th>
      <td className="text-xl font-bold">{money(offer.price_cents, offer.currency)}</td>
      <td>{money(offer.price_per_ml_cents, offer.currency)}</td>
      {checked}
      <td>
        <StoreLink offer={offer} primary={isBest} className="min-h-11 w-full">
          Go to store
        </StoreLink>
      </td>
    </tr>
  );
}

function PhoneRow({ offer, now }: { offer: Offer; now: number }) {
  const layout = "flex min-h-15 items-center gap-3 px-3 py-2";
  const checked = (
    <span className="block text-[13px] text-muted">
      Checked {timeAgo(offer.last_checked_at, now)}
    </span>
  );
  if (!offer.in_stock) {
    return (
      <div className={`${layout} text-muted`}>
        <span className="flex-1">
          <span className="block font-bold">{offer.retailer}</span>
          <Size offer={offer} />
          {checked}
        </span>
        <span>Out of stock</span>
      </div>
    );
  }
  return (
    <a href={offer.url} rel="sponsored noopener" className={layout}>
      <span className="flex-1">
        <span className="block font-bold">{offer.retailer}</span>
        <Size offer={offer} />
        <span className="block text-[13px] text-muted">{money(offer.price_per_ml_cents, offer.currency)} per ml</span>
        {checked}
      </span>
      <span className="text-xl font-bold">{money(offer.price_cents, offer.currency)}</span>
    </a>
  );
}
