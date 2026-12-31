import Link from "next/link";

import type { FragranceSummary } from "@/lib/api";
import { describe, money } from "@/lib/format";

export const PAGE_SIZE = 24;

type Props = {
  items: FragranceSummary[];
  total: number;
  page: number;
  /** The address of another page of the same list. */
  pageLink: (page: number) => string;
};

export function FragranceList({ items, total, page, pageLink }: Props) {
  return (
    <>
      <div aria-hidden="true" className={`hidden h-11 text-[15px] font-semibold ${COLUMNS}`}>
        <span>Fragrance</span>
        <span>Size</span>
        <span>Sold by</span>
        <span className="text-right">Price</span>
      </div>
      <ul className="border-t-2 border-ink">
        {items.map((fragrance) => (
          <Row key={fragrance.slug} fragrance={fragrance} />
        ))}
      </ul>
      {total > PAGE_SIZE && (
        <nav aria-label="Pages" className="flex justify-between py-6 font-semibold">
          {page > 1 ? <Link href={pageLink(page - 1)}>Previous</Link> : <span />}
          {page * PAGE_SIZE < total && <Link href={pageLink(page + 1)}>Next</Link>}
        </nav>
      )}
    </>
  );
}

const COLUMNS = "md:grid md:grid-cols-[46fr_16fr_20fr_18fr] md:items-center md:gap-3";

/** Only what helps you choose. The other sizes are on the fragrance page. */
function Row({ fragrance }: { fragrance: FragranceSummary }) {
  const best = fragrance.best_price;
  return (
    <li className="border-b border-line">
      <Link
        href={`/fragrance/${fragrance.slug}`}
        className={`flex min-h-22 items-center gap-4 py-3 hover:text-accent ${COLUMNS}`}
      >
        <span className="min-w-0 flex-1">
          <span className="block text-lg font-bold md:text-xl">{fragrance.name}</span>
          <span className="block text-[15px] text-muted">
            {[fragrance.brand.name, describe(fragrance)].filter(Boolean).join(", ")}
          </span>
          {best && (
            <span className="block text-[15px] md:hidden">
              {best.size_ml} ml at {best.retailer}
            </span>
          )}
        </span>
        {best ? (
          <>
            <span className="hidden text-[17px] md:block">{best.size_ml} ml</span>
            <span className="hidden text-[17px] md:block">{best.retailer}</span>
            <span className="text-right text-2xl font-bold md:text-[28px]">
              {money(best.price_cents, best.currency)}
            </span>
          </>
        ) : (
          <span className="text-right text-[15px] text-muted md:col-span-3">No price yet</span>
        )}
      </Link>
    </li>
  );
}
