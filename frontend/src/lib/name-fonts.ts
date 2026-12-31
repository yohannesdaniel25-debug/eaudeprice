/**
 * Free fonts for the fragrance names, one for each style we need.
 *
 * They remind you of a brand without copying its lettering, which belongs to the brand.
 * `preload: false` matters: a browser then downloads only the font that the page uses.
 */
import {
  Bellefair,
  Bodoni_Moda,
  Cinzel,
  Cormorant_Garamond,
  Italiana,
  Josefin_Sans,
  Jost,
  Marcellus,
  Oswald,
  Parisienne,
  Rokkitt,
  Black_Ops_One,
  Special_Elite,
  Stardos_Stencil,
  Tenor_Sans,
} from "next/font/google";

const bellefair = Bellefair({ subsets: ["latin"], weight: "400", preload: false });
const bodoni = Bodoni_Moda({ subsets: ["latin"], weight: "600", preload: false });
const cinzel = Cinzel({ subsets: ["latin"], weight: ["500", "700"], preload: false });
const cormorant = Cormorant_Garamond({
  subsets: ["latin"],
  weight: "600",
  style: ["normal", "italic"],
  preload: false,
});
const italiana = Italiana({ subsets: ["latin"], weight: "400", preload: false });
const josefin = Josefin_Sans({ subsets: ["latin"], weight: "300", preload: false });
const jost = Jost({ subsets: ["latin"], weight: ["300", "600"], preload: false });
const marcellus = Marcellus({ subsets: ["latin"], weight: "400", preload: false });
const oswald = Oswald({ subsets: ["latin"], weight: "600", preload: false });
const parisienne = Parisienne({ subsets: ["latin"], weight: "400", preload: false });
const rokkitt = Rokkitt({ subsets: ["latin"], weight: "500", preload: false });
const blackOps = Black_Ops_One({ subsets: ["latin"], weight: "400", preload: false });
const specialElite = Special_Elite({ subsets: ["latin"], weight: "400", preload: false });
const stardos = Stardos_Stencil({ subsets: ["latin"], weight: "700", preload: false });
const tenor = Tenor_Sans({ subsets: ["latin"], weight: "400", preload: false });

const CAPS = "uppercase tracking-[0.05em]";

/** CSS classes for the name. The weight is always given, because headings are bold by default. */
export const NAME_FONTS = {
  softSerif: `${bellefair.className} font-normal`,
  thinSerif: `${italiana.className} font-normal`,
  romanticItalic: `${cormorant.className} font-semibold italic`,
  quietCaps: `${marcellus.className} font-normal uppercase tracking-[0.1em]`,
  boldGeometric: `${jost.className} font-semibold ${CAPS}`,
  lightGeometric: `${jost.className} font-light`,
  tallCaps: `${oswald.className} font-semibold ${CAPS}`,
  humanistCaps: `${tenor.className} font-normal ${CAPS}`,
  airy: `${josefin.className} font-light`,
  highContrast: `${bodoni.className} font-semibold`,
  highContrastCaps: `${bodoni.className} font-semibold ${CAPS}`,
  romanCaps: `${cinzel.className} font-medium ${CAPS}`,
  romanCapsBold: `${cinzel.className} font-bold ${CAPS}`,
  classicSerif: `${cormorant.className} font-semibold`,
  typewriter: `${specialElite.className} font-normal`,
  stencil: `${stardos.className} font-bold`,
  heavyStencil: `${blackOps.className} font-normal uppercase`,
  script: `${parisienne.className} font-normal`,
  slabCaps: `${rokkitt.className} font-medium ${CAPS}`,
};
