"""Works out which of our bottles a store is selling, from the title the store wrote.

"Sauvage Cologne by Christian Dior EDT Spray 3.4 oz" has to become Dior, Sauvage, EDT, 100 ml.
A wrong match shows people the price of another product, which is worse than showing nothing.
So an offer matches only when nothing in its title is left unexplained.
"""

import re
import unicodedata
from collections import defaultdict
from collections.abc import Collection
from dataclasses import dataclass
from decimal import Decimal

from app.models import Concentration, Fragrance, Gender, VariantKind

ML_PER_OZ = Decimal("29.5735")
# Bottles are made in ml, and stores round the ounces: 3.3 oz and 3.4 oz are both 100 ml.
COMMON_SIZES_ML = [
    *map(Decimal, ("1.5", "7.5")),
    *map(Decimal, (2, 5, 8, 10, 15, 20, 25, 30, 35, 40, 50, 60, 70, 75, 80, 90, 100)),
    *map(Decimal, (110, 120, 125, 150, 200, 250, 300)),
]
SIZE_TOLERANCE = Decimal("0.03")

BRAND_ALIASES = {
    "christian dior": "dior",
    "ysl": "yves saint laurent",
    "armani": "giorgio armani",
    "gianni versace": "versace",
    "mfk": "maison francis kurkdjian",
    "d g": "dolce gabbana",
    "dolce and gabbana": "dolce gabbana",
    "dolce gabbana beauty": "dolce gabbana",
    "viktor and rolf": "viktor rolf",
    "ck": "calvin klein",
}

# In this order, because "eau de parfum" also contains "parfum".
CONCENTRATIONS = [
    (re.compile(r"\b(eau de toilette|edt|e d t)\b"), Concentration.EDT),
    (re.compile(r"\b(eau de parfum|edp|e d p)\b"), Concentration.EDP),
    (re.compile(r"\b(eau de cologne|edc)\b"), Concentration.EDC),
    (re.compile(r"\b(extrait de parfum|extrait|parfum)\b"), Concentration.PARFUM),
]

# A set, a lotion or a damaged box is not the same product as a bottle, so it is ignored.
OTHER_PRODUCT = re.compile(
    r"\b(sets?|pcs?|pieces?|pack|lot|bundle|after ?shave|balm|deodorant|lotion|cream|gel|soap|"
    r"shampoo|powder|candle|refills?|refillable|mist|body|hair|unboxed|damaged|dented|used|"
    r"no box|without box|partial|vintage|old formula|empty|dupe|inspired|type|impression|"
    r"oil)\b|\+|\b\d+ ?x ?\d"
)
TESTER = re.compile(r"\b(testers?|tstr)\b")
DECANT = re.compile(r"\b(decants?|samples?|vials?)\b")
SIZE = re.compile(r"(\d+(?:\.\d+)?|\.\d+) ?(ml|fl ?oz|oz|ounces?)\b")

# Words that say nothing about which fragrance it is.
# fmt: off
NOISE = {
    "spray", "sprays", "natural", "vaporisateur", "vapo", "de", "by", "for", "the", "new", "in",
    "box", "nib", "brand", "sealed", "authentic", "genuine", "fragrance", "fragrances", "cologne",
    "perfume", "men", "mens", "man", "women", "womens", "woman", "him", "her", "unisex", "ladies",
    "fl", "with", "cap", "no", "tester", "testers", "tstr", "decant", "decants", "sample", "vial",
    "samples", "vials", "size", "full", "mini", "miniature", "travel", "retail", "regular",
    "boxed", "bottle", "bottles",
}
# fmt: on
# "Sauvage Cologne by Christian Dior" is plain Sauvage, because many US stores add "cologne" to
# anything for men. "Aventus Cologne Eau de Parfum" is another fragrance than Aventus. Only the
# first pattern is safe, and never for Creed, which sells both.
PLAIN_COLOGNE = re.compile(r"\bcologne (by|for men by)\b")
COLOGNE_IS_A_NAME = {"creed"}

# Words that may or may not matter. "Acqua di Gio Pour Homme" is plain Acqua di Gio, but
# "Light Blue Pour Homme" is another fragrance than Light Blue. A person decides.
UNSURE = {"pour", "homme", "femme", "classic", "original", "signature", "edition", "limited"}


@dataclass(frozen=True, slots=True)
class Match:
    fragrance_id: int
    size_ml: Decimal
    kind: VariantKind
    doubt: str | None = None  # why a person should confirm this, or None when it is certain


class Matcher:
    """Holds the catalog in memory, so checking thousands of offers needs no queries."""

    def __init__(self, fragrances: Collection[Fragrance]) -> None:
        self.fragrances = fragrances
        self._by_brand: dict[str, list[tuple[frozenset[str], Fragrance]]] = defaultdict(list)
        # A few names are ordinary words, such as Her by Burberry. For that brand they count.
        self._not_noise: dict[str, frozenset[str]] = defaultdict(frozenset)
        for fragrance in fragrances:
            brand, name = _clean(fragrance.brand.name), _clean(fragrance.name)
            words = _name_words(name, brand)
            if not words:
                words = frozenset(name.split())
                self._not_noise[brand] |= words
            self._by_brand[brand].append((words, fragrance))

    def brand_in(self, text: str) -> str | None:
        """The one brand of ours that this text names. None when there is no brand, or several."""
        return self._find_brand_in(_clean(text))

    def match(self, title: str, brand: str | None = None) -> Match | None:
        text = _clean(title)
        if OTHER_PRODUCT.search(text):
            return None
        brand_key = self._find_brand(_clean(brand)) if brand else self._find_brand_in(text)
        if brand_key is None:
            return None
        size, text = _take_size(text)
        if size is None:
            return None
        concentration, text = _take_concentration(text)
        words = _name_words(text, brand_key, self._not_noise[brand_key])
        kind = VariantKind.BOTTLE
        if TESTER.search(text):
            kind = VariantKind.TESTER
        elif DECANT.search(text):
            kind = VariantKind.DECANT

        same_name = [
            (words - name, fragrance)
            for name, fragrance in self._by_brand[brand_key]
            if name <= words and words - name <= UNSURE
        ]
        if not same_name:
            return None
        # Prefer the name that explains the most words of the title.
        fewest = min(len(extra) for extra, _ in same_name)
        extra = next(extra for extra, _ in same_name if len(extra) == fewest)
        candidates = [f for left, f in same_name if len(left) == fewest]

        if "cologne" in text.split() and (
            brand_key in COLOGNE_IS_A_NAME or not PLAIN_COLOGNE.search(text)
        ):
            extra |= {"cologne"}
        doubt = f"extra words in the title: {', '.join(sorted(extra))}" if extra else None
        if concentration is None:
            doubt = "the title does not say EDT, EDP or parfum"
            fragrance = candidates[0]
        else:
            exact = [f for f in candidates if f.concentration == concentration]
            if not exact:
                return None  # We know the name, but not in this strength.
            fragrance = exact[0]
        gender = _gender(_clean(title))
        if gender and fragrance.gender in (Gender.MEN, Gender.WOMEN) and gender != fragrance.gender:
            doubt = f"the title says {gender}, but ours is for {fragrance.gender}"
        return Match(fragrance.id, size, kind, doubt)

    def _find_brand(self, brand: str) -> str | None:
        brand = BRAND_ALIASES.get(brand, brand)
        return brand if brand in self._by_brand else None

    def _find_brand_in(self, text: str) -> str | None:
        known = {name: name for name in self._by_brand} | BRAND_ALIASES
        found = {
            key
            for name, key in known.items()
            if key in self._by_brand and re.search(rf"\b{re.escape(name)}\b", text)
        }
        return found.pop() if len(found) == 1 else None


def _clean(text: str) -> str:
    """Lower case, no accents, no punctuation except the dot in 3.4 and the plus sign."""
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    text = re.sub(r"\b([dl])' ?(?=[a-z])", "", text)  # d'Hermes becomes hermes
    text = text.replace("'", "")
    text = re.sub(r"\bno?\.? ?(?=\d)", "n", text)  # No. 5 and N5 are the same name
    text = re.sub(r"(?<!\d)\.(?!\d)|(?<=\d)\.(?!\d)|(?<=[a-z])\.(?=\d)", " ", text)
    return " ".join(re.sub(r"[^a-z0-9.+]+", " ", text).split())


def _name_words(text: str, brand: str, keep: frozenset[str] = frozenset()) -> frozenset[str]:
    """The words that identify the fragrance. Order is ignored, since stores differ in it."""
    for alias, target in BRAND_ALIASES.items():
        # "ck" is both an alias and part of the name CK One, so it stays.
        if target == brand and alias != "ck":
            text = re.sub(rf"\b{re.escape(alias)}\b", " ", text)
    return frozenset(text.split()) - ((NOISE | set(brand.split())) - keep)


def _take_size(text: str) -> tuple[Decimal | None, str]:
    """Return the size in ml and the text without it. None if there is no single clear size."""
    # Go through ml first: when a title has both, the ml value is the exact one.
    found = sorted(SIZE.findall(text), key=lambda pair: pair[1] != "ml")
    sizes = {to_ml(Decimal(number), unit) for number, unit in found}
    rest = SIZE.sub(" ", text)
    if not sizes:
        return None, rest
    first = to_ml(Decimal(found[0][0]), found[0][1])
    # Two different sizes usually mean a set.
    clear = all(abs(size - first) <= first * SIZE_TOLERANCE for size in sizes)
    return (first if clear and 1 <= first <= 500 else None), rest


def to_ml(number: Decimal, unit: str) -> Decimal:
    if unit == "ml":
        return number.quantize(Decimal("0.1"))
    exact = number * ML_PER_OZ
    nearest = min(COMMON_SIZES_ML, key=lambda size: abs(size - exact))
    if abs(nearest - exact) <= nearest * SIZE_TOLERANCE:
        return nearest
    return exact.quantize(Decimal("0.1"))


def _take_concentration(text: str) -> tuple[Concentration | None, str]:
    for pattern, concentration in CONCENTRATIONS:
        if pattern.search(text):
            return concentration, pattern.sub(" ", text)
    return None, text


def _gender(text: str) -> Gender | None:
    """Who the store says it is for. Some US stores write "cologne" for men, "perfume" for women."""
    text = text.replace("eau de cologne", " ")
    for men, women in (
        (r"\b(men|mens|man|him|homme)\b", r"\b(women|womens|woman|her|ladies|femme)\b"),
        (r"\bcologne\b", r"\bperfume\b"),
    ):
        is_men, is_women = bool(re.search(men, text)), bool(re.search(women, text))
        if is_men and is_women:
            return None
        if is_men or is_women:
            return Gender.MEN if is_men else Gender.WOMEN
    return None
