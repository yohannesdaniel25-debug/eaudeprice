import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";

import { Bottle } from "@/components/bottle";
import { OfferTable } from "@/components/offer-table";
import { StoreLink } from "@/components/store-link";
import { type FragranceDetail, getFragrance } from "@/lib/api";
import { describe, money, sizeLabel } from "@/lib/format";
import { bestOffer, defaultGroup, groupOffers } from "@/lib/offers";

type Props = PageProps<"/fragrance/[slug]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const found = await getFragrance((await params).slug);
  if (!found) return { title: "Fragrance not found" };
  const { name, brand } = found.fragrance;
  return {
    title: `${name} by ${brand.name}`,
    description: `Compare prices per ml for ${name} by ${brand.name}, with shipping included.`,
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
                  className="flex min-h-11 items-center rounded-control border border-line bg-surface px-4 text-[15px] aria-[current]:border-ink aria-[current]:bg-ink aria-[current]:text-white"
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
                    {money(best.price_per_ml_cents, best.currency)}
                  </span>
                  <span className="mt-2 block text-muted">per ml, cheapest today</span>
                </p>
                <div className="flex flex-col items-start gap-3">
                  <p className="max-w-[34ch] text-[17px]">
                    {money(best.total_cents, best.currency)} for {sizeLabel(best).toLowerCase()} at{" "}
                    {best.retailer}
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
          <h2 className="mb-2 text-2xl">
            {selected.offers.length} {selected.offers.length === 1 ? "store" : "stores"}, cheapest
            per ml first
          </h2>
          <OfferTable offers={selected.offers} best={best} now={loadedAt} />
          <p className="mt-3 text-sm text-muted">
            EauDePrice may earn a commission from store links. It never changes the order.
          </p>
        </section>
      )}
      <Notes notes={fragrance.notes} />
    </>
  );
}

const POSITIONS = [
  ["top", "Top"],
  ["heart", "Heart"],
  ["base", "Base"],
] as const;

function Notes({ notes }: Pick<FragranceDetail, "notes">) {
  if (notes.length === 0) return null;
  return (
    // The extra space at the bottom keeps the fixed phone button off the last row.
    <section className="max-w-xl max-md:pb-16">
      <h2 className="mb-3 text-xl">Notes</h2>
      <dl>
        {POSITIONS.map(([position, label]) => {
          const matching = notes.filter((note) => note.position === position);
          if (matching.length === 0) return null;
          return (
            <div key={position} className="flex gap-4 border-t border-line py-3">
              <dt className="w-16 text-muted">{label}</dt>
              <dd className="flex flex-wrap gap-x-4">
                {matching.map((note) => (
                  <Link
                    key={note.slug}
                    href={{ pathname: "/", query: { note: note.slug } }}
                    className="underline decoration-line underline-offset-4 hover:text-accent"
                  >
                    {note.name}
                  </Link>
                ))}
              </dd>
            </div>
          );
        })}
      </dl>
    </section>
  );
}
