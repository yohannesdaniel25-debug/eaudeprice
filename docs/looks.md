# A look for each fragrance line

Every fragrance page shows the name in its own lettering, next to a cartoon bottle. This page explains how the site knows that Sauvage, Miss Dior and Rouge Trafalgar look different, although all three are Dior.

## The problem

A brand is too big a group, because its fragrances do not share one style. A single fragrance is too small a group, because Sauvage EDT and Sauvage EDP share one style, and you would have to choose it twice. The group in between is a **line**.

```
brands -< lines -< fragrances
```

`-<` means "one to many". Dior has the lines Sauvage, J'adore, Miss Dior and La Collection Privée. Rouge Trafalgar belongs to La Collection Privée. A fragrance may also have no line, such as Creed Aventus.

## How a page picks its look

`lookOf` in `frontend/src/lib/looks.ts` asks three questions in order:

1. Does the **line** have a font or a bottle? Use it.
2. If not, does the **brand** have one? Use it.
3. If not, use the normal font and bottle of the site.

This is a *fallback chain*. The font and the bottle are decided separately: Coco Mademoiselle gets its bottle from the line and its font from Chanel. New fragrances work from the first day, before anyone has chosen a look.

## Why the database stores the line and not the font

Which line a fragrance is in is a **fact** about the product. Which font we show is a **design choice**. Facts go in the database. Design choices go in the frontend code, so changing a font needs no database migration. This is called *separation of concerns*.

## How the database prevents a mixed-up line

A fragrance stores both `brand_id` and `line_id`, so a bug could put a Dior fragrance in a Chanel line. A normal foreign key only checks that the line exists. We use a *composite foreign key*, which checks two columns together:

```
fragrances (line_id, brand_id)  must exist in  lines (id, brand_id)
```

If the line belongs to another brand, that pair does not exist and Postgres refuses the row. If `line_id` is empty, Postgres skips the check, so having no line is allowed.

## Fonts and drawings

- The fonts are free ones that remind you of each brand. They are not the brands' own lettering, which can be protected by a trademark or a font license. The bottles are our own drawings, without names or logos.
- A page downloads only the font it uses, because the fonts are declared with `preload: false`. The browser fetches a font only when text on the page needs it.
- The bottles are SVG, which describes shapes instead of pixels. They stay sharp at every size.

## Add a look

1. Give the fragrance a `"line"` in `backend/app/seed/starter_catalog.json`, then run the seed again.
2. Find the slug of the line: brand and line in small letters with dashes, such as `dior-miss-dior`.
3. Add that slug to `LINES` in `frontend/src/lib/looks.ts`, with a `font`, a `bottle`, or both.
4. For a new font, edit `frontend/src/lib/name-fonts.ts`. For a new drawing, edit `frontend/src/components/bottle.tsx`.

## Interview questions

**Why not put a `font` column on `fragrances`?** The same choice would be repeated for every version of Sauvage, and the copies could stop matching. It would also mix design with product data.

**What does a composite foreign key give you here?** The database itself guarantees that a fragrance and its line have the same brand, even if the application code has a bug.

**What is the N+1 problem, and how is it avoided?** Loading 28 fragrances and then asking for each line separately would be 1 + 28 queries. `joinedload` fetches the lines in the same query with a `JOIN`.
