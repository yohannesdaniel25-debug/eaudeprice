from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from app.cache import RedisDep
from app.db import SessionDep
from app.models import Gender, VariantKind
from app.schemas.catalog import (
    BrandOut,
    FragranceDetail,
    FragranceSummary,
    LiveOffersOut,
    Page,
    PriceHistoryOut,
)
from app.services import catalog
from app.services.catalog import FragranceSort
from app.services.live_prices import LiveClientDep, get_live_offers
from app.services.price_history import get_price_history

router = APIRouter(prefix="/api/v1", tags=["catalog"])


@router.get("/fragrances", operation_id="listFragrances")
def list_fragrances(
    session: SessionDep,
    q: Annotated[str | None, Query(max_length=100, description="Words in name or brand")] = None,
    brand: Annotated[str | None, Query(max_length=200, description="Brand slug")] = None,
    gender: Gender | None = None,
    sort: FragranceSort = FragranceSort.NAME,
    limit: Annotated[int, Query(ge=1, le=100)] = 24,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
) -> Page[FragranceSummary]:
    return catalog.list_fragrances(
        session, q=q, brand=brand, gender=gender, sort=sort, limit=limit, offset=offset
    )


@router.get(
    "/fragrances/{slug}",
    operation_id="getFragrance",
    responses={404: {"description": "No fragrance has this slug"}},
)
def get_fragrance(slug: str, session: SessionDep) -> FragranceDetail:
    fragrance = catalog.get_fragrance(session, slug)
    if fragrance is None:
        raise HTTPException(status_code=404, detail="Fragrance not found")
    return fragrance


@router.get(
    "/fragrances/{slug}/live-offers",
    operation_id="getLiveOffers",
    responses={404: {"description": "No fragrance has this slug"}},
)
def live_offers(
    slug: str, session: SessionDep, redis: RedisDep, open_client: LiveClientDep
) -> LiveOffersOut:
    found = get_live_offers(session, redis, slug, open_client)
    if found is None:
        raise HTTPException(status_code=404, detail="Fragrance not found")
    return found


@router.get("/fragrances/{slug}/price-history", operation_id="getPriceHistory")
def price_history(
    slug: str,
    session: SessionDep,
    size_ml: Annotated[Decimal, Query(gt=0, lt=100_000)],
    kind: VariantKind = VariantKind.BOTTLE,
    days: Annotated[int, Query(ge=1, le=365)] = 90,
) -> PriceHistoryOut:
    return get_price_history(session, slug, size_ml, kind, days)


@router.get("/brands", operation_id="listBrands")
def list_brands(session: SessionDep) -> list[BrandOut]:
    return [BrandOut.model_validate(b) for b in catalog.list_brands(session)]
