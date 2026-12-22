import type { Offer } from "@/lib/api";

type Props = {
  offer: Offer;
  primary: boolean;
  className?: string;
  children: React.ReactNode;
};

export function StoreLink({ offer, primary, className = "", children }: Props) {
  return (
    <a
      href={offer.url}
      // "sponsored" tells search engines that this may be a paid link.
      rel="sponsored noopener"
      className={`inline-flex items-center justify-center rounded-control border px-6 font-semibold ${
        primary ? "border-accent bg-accent text-on-accent" : "border-muted bg-surface text-ink"
      } ${className}`}
    >
      {children}
    </a>
  );
}
