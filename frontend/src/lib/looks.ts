import type { BottleName } from "@/components/bottle";

import type { FragranceSummary } from "./api";
import { NAME_FONTS } from "./name-fonts";

type Look = { font: keyof typeof NAME_FONTS; bottle: BottleName };

/** For every fragrance of a brand. A line below can replace the font, the bottle or both. */
const BRANDS: Record<string, Partial<Look>> = {
  "calvin-klein": { font: "lightGeometric" },
  chanel: { font: "boldGeometric" },
  creed: { font: "romanCaps", bottle: "flacon" },
  dior: { font: "softSerif" },
  "dolce-gabbana": { font: "boldGeometric" },
  "giorgio-armani": { font: "highContrast" },
  hermes: { font: "slabCaps" },
  "le-labo": { font: "typewriter", bottle: "apothecary" },
  "maison-francis-kurkdjian": { font: "classicSerif", bottle: "crystalBlock" },
  prada: { font: "quietCaps" },
  "tom-ford": { font: "highContrastCaps" },
  versace: { font: "romanCapsBold" },
  "yves-saint-laurent": { font: "humanistCaps" },
};

/** The keys are the slugs of the `lines` table. */
const LINES: Record<string, Partial<Look>> = {
  "calvin-klein-ck-one": { bottle: "flask" },
  "chanel-bleu-de-chanel": { bottle: "midnightSquare" },
  "chanel-coco-mademoiselle": { bottle: "blushSquare" },
  "chanel-n5": { bottle: "amberStopper" },
  "dior-jadore": { font: "thinSerif", bottle: "amphora" },
  "dior-la-collection-privee": { font: "quietCaps", bottle: "tallCylinder" },
  "dior-miss-dior": { font: "romanticItalic", bottle: "bow" },
  "dior-sauvage": { bottle: "duskRound" },
  "dolce-gabbana-light-blue": { bottle: "frostedBlueCap" },
  "giorgio-armani-acqua-di-gio": { font: "airy", bottle: "seaGlass" },
  "giorgio-armani-si": { bottle: "pebbleCap" },
  "hermes-terre-dhermes": { bottle: "orangeBase" },
  "jean-paul-gaultier-le-male": { font: "stencil", bottle: "sailor" },
  "lancome-la-vie-est-belle": { font: "script", bottle: "smile" },
  "prada-lhomme": { bottle: "leatherSide" },
  "tom-ford-black-orchid": { bottle: "blackRibbed" },
  "tom-ford-private-blend": { bottle: "brownDecanter" },
  "versace-bright-crystal": { font: "romanCaps", bottle: "gemCap" },
  "versace-eros": { bottle: "turquoise" },
  "viktor-rolf-spicebomb": { font: "heavyStencil", bottle: "grenade" },
  "yves-saint-laurent-black-opium": { font: "tallCaps", bottle: "blackGlitter" },
  "yves-saint-laurent-libre": { bottle: "goldChain" },
  "yves-saint-laurent-y": { bottle: "yCut" },
};

/**
 * The line decides first, then the brand. What is still open uses the look of the site, so a
 * new fragrance always works before anyone picks something for it.
 */
export function lookOf({ brand, line }: Pick<FragranceSummary, "brand" | "line">) {
  const look = { ...BRANDS[brand.slug], ...(line && LINES[line.slug]) };
  return { nameClass: look.font ? NAME_FONTS[look.font] : "", bottle: look.bottle ?? "plain" };
}
