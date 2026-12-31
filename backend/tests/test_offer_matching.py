from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from app.models import Concentration, Fragrance, Gender, VariantKind
from app.seed.__main__ import STARTER_CATALOG
from app.services.catalog_import import import_catalog
from app.services.offer_matching import Match, Matcher, to_ml
from app.services.price_refresh import load_matcher
from app.sources.json_catalog import JsonCatalogSource
from tests.factories import add_fragrance


@pytest.fixture
def matcher(session: Session) -> Matcher:
    import_catalog(session, JsonCatalogSource("starter", Path(STARTER_CATALOG)))
    return load_matcher(session)


def describe(matcher: Matcher, match: Match | None) -> str | None:
    if match is None:
        return None
    names = {f.id: f"{f.name} {f.concentration}" for f in matcher.fragrances}
    kind = "" if match.kind == VariantKind.BOTTLE else f" {match.kind}"
    unsure = "?" if match.doubt else ""
    return f"{names[match.fragrance_id]} {match.size_ml.normalize():f}{kind}{unsure}"


@pytest.mark.parametrize(
    ("brand", "title", "expected"),
    [
        # The same bottle, as different stores write it
        ("Christian Dior", "Sauvage Cologne by Christian Dior EDT Spray 3.4 oz", "Sauvage edt 100"),
        ("Dior", "Dior Sauvage Eau de Toilette 100 mL", "Sauvage edt 100"),
        (None, "SAUVAGE by Christian Dior for Men E.D.T. 3.4 fl. oz. / 100ml", "Sauvage edt 100"),
        ("Dior", "Sauvage Eau De Parfum Spray 2.0-oz, New in Box", "Sauvage edp 60"),
        ("Dior", "Dior Sauvage EDT 3.4 oz Tester (No Cap)", "Sauvage edt 100 tester"),
        ("Dior", "Sauvage EDP Sample Vial .05 oz", "Sauvage edp 1.5 decant"),
        # Accents, apostrophes and numbers in names
        ("Chanel", "CHANEL No. 5 Eau de Parfum 3.4 oz", "N°5 edp 100"),
        ("Chanel", "Chanel N°5 EDP 50ml", "N°5 edp 50"),
        ("Chanel", "Bleu De Chanel by Chanel EDP Spray 5 oz", "Bleu de Chanel edp 150"),
        ("Hermes", "Terre D'Hermes EDT Spray 3.3 oz", "Terre d'Hermès edt 100"),
        ("Prada", "L'Homme by Prada for Men EDT 3.4 oz", "L'Homme edt 100"),
        ("Calvin Klein", "CK One by Calvin Klein EDT Spray (Unisex) 6.7 oz", "CK One edt 200"),
        ("YSL", "Y by Yves Saint Laurent EDP 3.3 oz", "Y edp 100"),
        ("Dolce & Gabbana", "Light Blue by D&G Women EDT 3.4 oz", "Light Blue edt 100"),
        # Other fragrances that contain one of our names
        ("Dior", "Sauvage Elixir by Christian Dior 2 oz", None),
        ("Dior", "Sauvage Parfum Spray 3.4 oz", None),
        ("Versace", "Versace Eros Flame EDP 3.4 oz", None),
        ("Yves Saint Laurent", "Libre Intense EDP 3 oz", None),
        ("Yves Saint Laurent", "Y Eau Fraiche EDT 3.3 oz", None),
        ("Jean Paul Gaultier", "Le Male Le Parfum EDP Intense 4.2 oz", None),
        ("Chanel", "Chanel No 5 L'Eau EDP 3.4 oz", None),
        ("Armaf", "Club de Nuit Sauvage EDT 3.4 oz", None),
        # Things that are not a single full product
        ("Dior", "Sauvage 2 pc Gift Set: 3.4 oz EDT + 0.33 oz EDT", None),
        ("Dior", "Sauvage EDT 2 x 100ml", None),
        ("Dior", "Sauvage Deodorant Stick 2.6 oz", None),
        ("Dior", "Sauvage After Shave Lotion 3.4 oz", None),
        ("Dior", "Sauvage EDT Spray 3.4 oz (Unboxed)", None),
        ("Dior", "Our version inspired by Sauvage EDT 3.4 oz", None),
        ("Dior", "Dior Sauvage Eau de Toilette", None),
        # Close, but a person has to confirm
        ("Giorgio Armani", "Acqua Di Gio Pour Homme EDT 3.4 oz", "Acqua di Giò edt 100?"),
        ("Dolce & Gabbana", "Light Blue Pour Homme EDT 4.2 oz", "Light Blue edt 125?"),
        ("Dolce & Gabbana", "Light Blue Cologne EDT Spray 4.2 oz", "Light Blue edt 125?"),
        ("Dior", "Dior Sauvage 3.4 oz", "Sauvage edt 100?"),
        # Creed sells both Aventus and Aventus Cologne
        ("Creed", "Creed Aventus Cologne Eau de Parfum 100 ml", "Aventus edp 100?"),
        ("Creed", "Aventus Cologne by Creed EDP 100 ml", "Aventus edp 100?"),
        ("Dior", "Dior Sauvage EDT 3.4 oz (No Box)", None),
    ],
)
def test_titles(matcher: Matcher, brand: str | None, title: str, expected: str | None) -> None:
    assert describe(matcher, matcher.match(title, brand)) == expected


def test_a_name_made_of_ordinary_words_does_not_match_everything(session: Session) -> None:
    her = add_fragrance(session, "Burberry", "Her")
    matcher = Matcher([her])
    assert matcher.match("Burberry Her EDP 100 ml") == Match(her.id, Decimal(100), "bottle")
    assert matcher.match("Burberry London EDP 100 ml") is None
    assert matcher.match("Burberry EDP 100 ml") is None


def test_gender_check_ignores_unisex_fragrances(session: Session) -> None:
    fragrance: Fragrance = add_fragrance(session, "Creed", "Aventus", Concentration.EDP)
    title = "Creed Aventus for Men EDP 100 ml"
    for gender, sure in ((Gender.MEN, True), (Gender.UNISEX, True), (Gender.WOMEN, False)):
        fragrance.gender = gender
        match = Matcher([fragrance]).match(title)
        assert match is not None
        assert (match.doubt is None) is sure


@pytest.mark.parametrize(
    ("ounces", "ml"),
    [("3.4", "100"), ("3.3", "100"), ("1.7", "50"), ("3", "90"), ("6.8", "200"), ("4.2", "125"),
     ("0.33", "10"), ("1.6", "47.3")],
)  # fmt: skip
def test_ounces_become_the_real_bottle_size(ounces: str, ml: str) -> None:
    assert to_ml(Decimal(ounces), "oz") == Decimal(ml)
