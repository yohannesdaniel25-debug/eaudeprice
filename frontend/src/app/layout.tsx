import type { Metadata } from "next";
import { Archivo } from "next/font/google";
import Link from "next/link";

import "./globals.css";

const archivo = Archivo({
  variable: "--font-archivo",
  subsets: ["latin"],
  // The headings use the wide shape of this font, which is a separate axis.
  axes: ["wdth"],
});

export const metadata: Metadata = {
  title: { default: "EauDePrice", template: "%s | EauDePrice" },
  description: "Compare fragrance prices per ml across stores, with shipping included.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${archivo.variable} antialiased`}>
      <body>
        <div className="mx-auto max-w-[1280px] px-[clamp(16px,4vw,48px)] pb-14">
          <header className="flex items-center justify-between border-b border-line py-3">
            <Link href="/" className="wide py-2 text-[19px]">
              EauDePrice
            </Link>
            {process.env.SAMPLE_DATA === "true" && (
              <span className="border border-dashed border-muted px-2 py-1 text-[13px]">
                Sample data
              </span>
            )}
          </header>
          {children}
        </div>
      </body>
    </html>
  );
}
