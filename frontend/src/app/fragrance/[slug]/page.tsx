import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";

import { Bottle } from "@/components/bottle";
import { OfferTable } from "@/components/offer-table";
import { PriceChart } from "@/components/price-chart";
import { StoreLink } from "@/components/store-link";
import {
  getFragrance,
  getPriceHistory,
  HISTORY_DAYS,
  type Offer,
} from "@/lib/api";
import { toSteps } from "@/lib/chart";
import { describe, money, sizeLabel } from "@/lib/format";
import { bestOffer, defaultGroup, groupOffers } from "@/lib/offers";

type Props = PageProps<"/fragrance/[slug]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const found = await getFragrance((await params).slug);
  if (!found) return { title: "Fragrance not found" };
  const { name, brand } = found.fragrance;
  return {
    title: `${name} by ${brand.name}`,
    description: `Compare prices for ${name} by ${brand.name}, with shipping included.`,
  };
}

export default function FragrancePage(props: Props) {
  return (
    <main>
      <Suspense fallback={<p className="py-12 text-muted">Loading prices</p>}>
        <Fragrance {...props} />
      </Suspense>
    </main>
  );
}

async function Fragrance({ params, searchParams }: Props) {
  const [{ slug }, { size }] = await Promise.all([params, searchParams]);
  const found = await getFragrance(slug);
  if (!found) notFound();

  const { fragrance, loadedAt } = found;
  const groups = groupOffers(fragrance.offers);
  const selected = groups.find((group) => group.key === size) ?? defaultGroup(groups);
  const best = selected && bestOffer(selected.offers);

  return (
    <>
      <div className="flex flex-wrap items-center gap-x-16 gap-y-8 py-10">
        <Bottle className="hidden w-44 md:block" />
        <div className="min-w-0 flex-1 basis-80">
          <p className="mb-2 text-[17px] text-muted">{describe(fragrance)}</p>
          <h1 className="text-[clamp(36px,5.4vw,72px)] leading-none tracking-[-0.03em] wrap-anywhere">
            {fragrance.name}
          </h1>
          {selected && (
            <nav aria-label="Sizes" className="mt-6 flex flex-wrap gap-2">
              {groups.map(({ key, offers }) => (
                <Link
                  key={key}
                  href={`/fragrance/${slug}?size=${key}`}
                  scroll={false}
                  aria-current={key === selected.key ? "true" : undefined}
                  className="flex min-h-11 items-center rounded-control border border-line bg-surface px-4 text-[15px] aria-[current]:border-ink aria-[current]:bg-ink aria-[current]:text-bg"
                >
                  {sizeLabel(offers[0])}
                </Link>
              ))}
            </nav>
          )}
          <div className="mt-6 flex flex-wrap items-end gap-x-10 gap-y-4 border-t-2 border-ink pt-5">
            {best ? (
              <>
                <p>
                  <span className="block text-[clamp(56px,7vw,88px)] leading-[0.95] font-bold tracking-[-0.04em]">
                    {money(best.total_cents, best.currency)}
                  </span>
                  <span className="mt-2 block text-muted">
                    {sizeLabel(best)}, {money(best.price_per_ml_cents, best.currency)} per ml
                  </span>
                </p>
                <div className="flex flex-col items-start gap-3">
                  <p className="max-w-[34ch] text-[17px]">
                    Cheapest today at {best.retailer}
                    {best.shipping_cents === null ? ". Shipping is not known." : ", with shipping."}
                  </p>
                  {/* On phones the button stays in reach at the bottom of the screen. */}
                  <div className="max-md:fixed max-md:inset-x-0 max-md:bottom-0 max-md:border-t max-md:border-line max-md:bg-bg max-md:p-3">
                    <StoreLink offer={best} primary className="min-h-12 max-md:w-full">
                      Go to {best.retailer}
                    </StoreLink>
                  </div>
                </div>
              </>
            ) : (
              <p className="text-[17px]">No store has a current price for this right now.</p>
            )}
          </div>
        </div>
      </div>

      {selected && (
        <section className="mb-12">
          <h2 className="mb-2 text-2xl">Stores</h2>
          <OfferTable offers={selected.offers} best={best} now={loadedAt} />
          <p className="mt-3 text-sm text-muted">
            EauDePrice may earn a commission from store links. It never changes the order.
          </p>
        </section>
      )}
      {/* The extra space at the bottom keeps the fixed phone button off the last row. */}
      <div className="flex flex-wrap gap-x-16 gap-y-12 max-md:pb-16">
        {selected && (
          <Suspense fallback={<div className="h-80 min-w-0 flex-[2_1_480px]" />}>
            <History slug={slug} offer={selected.offers[0]} now={loadedAt} />
          </Suspense>
        )}
        {fragrance.parfumo_url && <Notes name={fragrance.name} url={fragrance.parfumo_url} />}
      </div>
    </>
  );
}

/** The notes stay on Parfumo, because we have no permission to copy them. */
function Notes({ name, url }: { name: string; url: string }) {
  return (
    <section className="flex-[1_1_300px] max-md:-order-1 max-md:basis-full">
      <div className="max-md:hidden">
        <h2 className="mb-3 text-xl">Notes</h2>
        <p className="mb-5">The top, heart and base notes are listed on Parfumo.</p>
      </div>
      <a
        href={url}
        target="_blank"
        rel="noopener"
        className="inline-flex min-h-11 items-center font-semibold max-md:text-accent max-md:underline md:rounded-control md:border md:border-muted md:bg-surface md:px-6"
      >
        See {name} on Parfumo
        <span className="sr-only"> (opens in a new tab)</span>
      </a>
    </section>
  );
}

async function History({ slug, offer, now }: { slug: string; offer: Offer; now: number }) {
  const history = await getPriceHistory(slug, offer.size_ml, offer.kind);
  const steps = toSteps(history.points, now);
  if (steps.length === 0) return null;
  return (
    <section className="min-w-0 flex-[2_1_480px] max-md:basis-full">
      <h2 className="mb-5 text-xl">
        Lowest price for {sizeLabel(offer).toLowerCase()}, last {HISTORY_DAYS} days
      </h2>
      <PriceChart steps={steps} currency={history.currency} now={now} days={HISTORY_DAYS} />
    </section>
  );
}
