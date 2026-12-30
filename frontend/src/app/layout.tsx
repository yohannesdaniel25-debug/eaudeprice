import type { Metadata } from "next";
import { Archivo } from "next/font/google";
import Link from "next/link";

import { ThemeSwitch } from "@/components/theme-switch";
import { THEME_SCRIPT } from "@/lib/theme";

import "./globals.css";

const archivo = Archivo({
  variable: "--font-archivo",
  subsets: ["latin"],
  // The headings use the wide shape of this font, which is a separate axis.
  axes: ["wdth"],
});

export const metadata: Metadata = {
  title: { default: "EauDePrice", template: "%s | EauDePrice" },
  description: "Find the cheapest price for a fragrance across stores, with shipping included.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    // The script below changes this element before React starts, which React would report.
    <html lang="en" className={`${archivo.variable} antialiased`} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} />
      </head>
      <body>
        <div className="mx-auto max-w-[1280px] px-[clamp(16px,4vw,48px)] pb-14">
          <header className="flex items-center justify-between border-b border-line py-3">
            <Link href="/" className="wide py-2 text-[19px]">
              EauDePrice
            </Link>
            <div className="flex items-center gap-3">
              {process.env.SAMPLE_DATA === "true" && (
                <span className="border border-dashed border-muted px-2 py-1 text-[13px]">
                  Demo Shops are made up
                </span>
              )}
              <ThemeSwitch />
            </div>
          </header>
          {children}
        </div>
      </body>
    </html>
  );
}
