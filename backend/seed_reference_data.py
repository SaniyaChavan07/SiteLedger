"""
Development-only reference data seed.

Usage:
    python seed_reference_data.py

Rules:
- Requires APP_ENV=development in .env. Refuses to run in production.
- Idempotent: safe to run multiple times; skips existing records.
- Does NOT create users or passwords.
- Does NOT run automatically at application startup.
"""

import sys
from app.core.config import settings

if settings.app_env != "development":
    print("ERROR: seed_reference_data.py may only run when APP_ENV=development.")
    sys.exit(1)

from app.db.session import SessionLocal
from app.models import SiteType, ExpenseCategory, Material


# ── Reference data definitions ────────────────────────────────────────────────

SITE_TYPES = [
    "Building Construction",
    "Road & Infrastructure",
    "Event Site",
    "Renovation & Interior",
    "Other",
]

# (category_name, site_type_name or None for shared)
CATEGORIES = [
    # Shared across all site types
    ("Labour & Wages",              None),
    ("Transportation & Logistics",  None),
    ("Equipment Rental",            None),
    ("Miscellaneous",               None),
    # Building Construction
    ("Structural Materials",        "Building Construction"),
    ("Finishing Materials",         "Building Construction"),
    ("Electrical & Plumbing",       "Building Construction"),
    ("Safety Equipment",            "Building Construction"),
    # Road & Infrastructure
    ("Bitumen & Aggregates",        "Road & Infrastructure"),
    ("Earthwork & Excavation",      "Road & Infrastructure"),
    ("Drainage & Culverts",         "Road & Infrastructure"),
    # Event Site
    ("Staging & Structures",        "Event Site"),
    ("Audio Visual Equipment",      "Event Site"),
    ("Furniture & Fixtures",        "Event Site"),
    # Renovation & Interior
    ("Interior Fixtures",           "Renovation & Interior"),
    ("Painting & Coatings",         "Renovation & Interior"),
    ("Flooring Materials",          "Renovation & Interior"),
]

# (material_name, unit, category_name)
MATERIALS = [
    # Structural Materials
    ("Cement (OPC 53)",             "Bags",     "Structural Materials"),
    ("Steel Bars (TMT Fe500)",      "MT",       "Structural Materials"),
    ("Bricks (Red Clay)",           "Nos",      "Structural Materials"),
    ("River Sand",                  "CFT",      "Structural Materials"),
    ("Metal Aggregate (20mm)",      "CFT",      "Structural Materials"),
    ("Concrete Blocks",             "Nos",      "Structural Materials"),
    # Finishing Materials
    ("Ceramic Tiles (600x600)",     "Sqft",     "Finishing Materials"),
    ("Wall Putty",                  "Bags",     "Finishing Materials"),
    ("Gypsum Plaster",              "Bags",     "Finishing Materials"),
    # Bitumen & Aggregates
    ("Bitumen (VG-30)",             "MT",       "Bitumen & Aggregates"),
    ("Crushed Stone Aggregate",     "CFT",      "Bitumen & Aggregates"),
    ("Emulsion (SS-1)",             "Litres",   "Bitumen & Aggregates"),
    # Interior Fixtures
    ("Modular Kitchen Unit",        "Nos",      "Interior Fixtures"),
    ("Wooden Door Frame",           "Nos",      "Interior Fixtures"),
    # Flooring Materials
    ("Vitrified Tiles (800x800)",   "Sqft",     "Flooring Materials"),
    ("Marble Flooring",             "Sqft",     "Flooring Materials"),
    # Painting & Coatings
    ("Exterior Emulsion Paint",     "Litres",   "Painting & Coatings"),
    ("Primer",                      "Litres",   "Painting & Coatings"),
]


def seed() -> None:
    db = SessionLocal()
    try:
        # ── Site Types ────────────────────────────────────────────────────────
        type_map: dict[str, SiteType] = {}
        for name in SITE_TYPES:
            obj = db.query(SiteType).filter_by(name=name).first()
            if not obj:
                obj = SiteType(name=name)
                db.add(obj)
                db.flush()
                print(f"  + SiteType: {name}")
            else:
                print(f"  . SiteType exists: {name}")
            type_map[name] = obj

        # ── Expense Categories ────────────────────────────────────────────────
        cat_map: dict[str, ExpenseCategory] = {}
        for cat_name, type_name in CATEGORIES:
            site_type_id = type_map[type_name].id if type_name else None
            obj = (
                db.query(ExpenseCategory)
                .filter_by(name=cat_name, site_type_id=site_type_id)
                .first()
            )
            if not obj:
                obj = ExpenseCategory(name=cat_name, site_type_id=site_type_id)
                db.add(obj)
                db.flush()
                scope = type_name or "shared"
                print(f"  + Category: {cat_name} ({scope})")
            else:
                print(f"  . Category exists: {cat_name}")
            cat_map[cat_name] = obj

        # ── Materials ─────────────────────────────────────────────────────────
        for mat_name, unit, cat_name in MATERIALS:
            cat = cat_map.get(cat_name)
            if not cat:
                print(f"  ! Skipping material '{mat_name}': category '{cat_name}' not found")
                continue
            obj = (
                db.query(Material)
                .filter_by(name=mat_name, category_id=cat.id)
                .first()
            )
            if not obj:
                obj = Material(name=mat_name, unit=unit, category_id=cat.id)
                db.add(obj)
                print(f"  + Material: {mat_name} ({unit}) -> {cat_name}")
            else:
                print(f"  . Material exists: {mat_name}")

        db.commit()
        print("\nSeed complete.")

    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    print("Seeding reference data (development only)...\n")
    seed()
