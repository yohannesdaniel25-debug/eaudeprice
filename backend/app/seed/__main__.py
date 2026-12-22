"""Fill the database with starter data. Safe to run again.

python -m app.seed                 the starter fragrances
python -m app.seed --demo-prices   also add made-up prices (refused in production)
"""

import argparse
from pathlib import Path

from app.config import get_settings
from app.db import get_session_factory
from app.seed.demo_prices import add_demo_prices
from app.services.catalog_import import import_catalog
from app.sources.json_catalog import JsonCatalogSource

STARTER_CATALOG = Path(__file__).parent / "starter_catalog.json"


def main() -> None:
    parser = argparse.ArgumentParser(description="Fill the database with starter data.")
    parser.add_argument("--demo-prices", action="store_true", help="add made-up prices")
    args = parser.parse_args()
    if args.demo_prices and get_settings().is_production:
        parser.error("demo prices are fake, so they are not allowed in production")

    with get_session_factory().begin() as session:
        count = import_catalog(session, JsonCatalogSource("starter", STARTER_CATALOG))
        print(f"Imported {count} fragrances")
        if args.demo_prices:
            print(f"Added {add_demo_prices(session)} demo offers")


if __name__ == "__main__":
    main()
