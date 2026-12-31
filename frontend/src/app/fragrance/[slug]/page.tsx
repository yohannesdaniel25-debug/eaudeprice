import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";

import { Bottle } from "@/components/bottle";
import { OfferTable } from "@/components/offer-table";
import { PriceChart } from "@/components/price-chart";
import { SizeSelect } from "@/components/size-select";
import { StoreLink } from "@/components/store-link";
import {
  type FragranceDetail,
  getFragrance,
  getLiveOffers,
  getPriceHistory,
  HISTORY_DAYS,
  type LiveOffers,
  type Offer,
} from "@/lib/api";
import { toSteps } from "@/lib/chart";
import { describe, money, sizeLabel } from "@/lib/format";
import { lookOf } from "@/lib/looks";
import { bestOffer, defaultGroup, groupOffers, mergeOffers, sizeSections } from "@/lib/offers";

type Props = PageProps<"/fragrance/[slug]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const found = await getFragrance((await params).slug);
  if (!found) return { title: "Fragrance not found" };
  const { name, brand } = found.fragrance;
  return {
    title: `${name} by ${brand.name}`,
    description: `Compare prices for ${name} by ${brand.name} across stores.`,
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

  // Saved prices show at once. The page updates itself when the live stores have answered.
  const saved = { fragrance: found.fragrance, size: String(size), now: found.loadedAt };
  return (
    <Suspense key={slug} fallback={<Prices {...saved} live={null} />}>
      <PricesWithLive {...saved} />
    </Suspense>
  );
}

type PricesProps = { fragrance: FragranceDetail; size: string; now: number };

async function PricesWithLive(props: PricesProps) {
  const { live, loadedAt } = await getLiveOffers(props.fragrance.slug);
  return <Prices {...props} live={live} now={loadedAt} />;
}

/** `live` is null while the live stores are still being asked. */
function Prices({ fragrance, size, now, live }: PricesProps & { live: LiveOffers | null }) {
  const { slug } = fragrance;
  const look = lookOf(fragrance);
  const groups = groupOffers(mergeOffers(fragrance.offers, live?.offers ?? []));
  const selected = groups.find((group) => group.key === size) ?? defaultGroup(groups);
  const best = selected && bestOffer(selected.offers);

  return (
    <>
      {/* On phones the price goes below the bottle and the name, and uses the full width. */}
      <div className="grid grid-cols-[4rem_minmax(0,1fr)] gap-x-5 gap-y-6 py-8 md:grid-cols-[11rem_minmax(0,1fr)] md:gap-x-16 md:py-10">
        <Bottle name={look.bottle} className="self-center md:row-span-2" />
        <div className="self-center md:self-end">
          <p className="mb-3 flex flex-wrap items-center gap-x-4 gap-y-2 text-[17px] text-muted">
            <Link
              href={`/brand/${fragrance.brand.slug}`}
              className="inline-flex min-h-11 items-center gap-2 rounded-control border border-muted bg-surface px-4 font-semibold text-ink hover:border-accent hover:text-accent"
            >
              {fragrance.brand.name}
              <span className="sr-only">, see all fragrances</span>
              <span aria-hidden="true">→</span>
            </Link>
            {describe(fragrance)}
          </p>
          <h1
            className={`text-[clamp(30px,5.4vw,72px)] leading-none wrap-anywhere ${
              look.nameClass || "tracking-[-0.03em]"
            }`}
          >
            {fragrance.name}
          </h1>
        </div>
        <div className="max-md:col-span-2">
          <div className="flex flex-wrap items-end gap-x-10 gap-y-4 border-t-2 border-ink pt-5">
            {best ? (
              <>
                <p>
                  <span className="block text-[clamp(56px,7vw,88px)] leading-[0.95] font-bold tracking-[-0.04em]">
                    {money(best.price_cents, best.currency)}
                  </span>
                  <span className="mt-2 block text-muted">
                    {sizeLabel(best)}, {money(best.price_per_ml_cents, best.currency)} per ml
                  </span>
                </p>
                <div className="flex flex-col items-start gap-3">
                  <p className="max-w-[34ch] text-[17px]">
                    Cheapest today at {best.retailer}, before shipping.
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
              <p className="text-[17px]">
                {live
                  ? "No store has a current price for this right now."
                  : "Asking stores for their price."}
              </p>
            )}
          </div>
        </div>
      </div>

      <p role="status" className="mb-4 text-sm text-muted empty:hidden">
        {liveStatus(live)}
      </p>
      {selected && (
        <section className="mb-12">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
            <h2 className="text-2xl">Stores</h2>
            <SizeSelect
              path={`/fragrance/${slug}`}
              sections={sizeSections(groups)}
              selected={selected.key}
            />
          </div>
          <OfferTable offers={selected.offers} best={best} now={now} />
          <p className="mt-3 text-sm text-muted">
            Prices do not include shipping, which depends on where you live. EauDePrice may earn a commission from store links. It never changes the order.
          </p>
        </section>
      )}
      {/* The extra space at the bottom keeps the fixed phone button off the last row. */}
      <div className="flex flex-wrap gap-x-16 gap-y-12 max-md:pb-16">
        {selected && (
          <Suspense fallback={<div className="h-80 min-w-0 flex-[2_1_480px]" />}>
            <History slug={slug} offer={selected.offers[0]} now={now} />
          </Suspense>
        )}
        {fragrance.parfumo_url && <Notes name={fragrance.name} url={fragrance.parfumo_url} />}
      </div>
    </>
  );
}

function liveStatus(live: LiveOffers | null): string {
  if (!live) return "Checking more stores for live prices.";
  if (live.failed_stores.length === 0) return "";
  const names = new Intl.ListFormat("en-US").format(live.failed_stores);
  return `No answer from ${names} just now, so a lower price may exist there.`;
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
      <h2 className="mb-1 text-xl">
        Lowest price for a {sizeLabel(offer)}, last {HISTORY_DAYS} days
      </h2>
      <p className="mb-5 text-sm text-muted">
        Stores with live prices are not in this graph, because their prices may not be stored.
      </p>
      <PriceChart steps={steps} currency={history.currency} now={now} days={HISTORY_DAYS} />
    </section>
  );
}
