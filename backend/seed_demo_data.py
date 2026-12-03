"""
Demo data seed — creates realistic sites, budgets, and operator assignments
so the admin dashboard shows meaningful numbers.

Usage:  python seed_demo_data.py
Requires: APP_ENV=development, seed_reference_data.py already run.
Idempotent: safe to run multiple times.
"""

import sys
from decimal import Decimal

from app.core.config import settings

if settings.app_env != "development":
    print("ERROR: May only run when APP_ENV=development.")
    sys.exit(1)

from app.db.session import SessionLocal
from app.models import Site, SiteType, Budget, SiteAssignment, User, UserRole


SITES = [
    {
        "name": "Sunrise Residential Tower",
        "site_code": "SRT-001",
        "address": "Plot 12, Sector 45, Gurugram, Haryana",
        "site_type": "Building Construction",
        "budget": Decimal("12500000.00"),
        "is_active": True,
    },
    {
        "name": "NH-48 Highway Widening",
        "site_code": "NHW-002",
        "address": "NH-48, Km 142-158, Rajasthan",
        "site_type": "Road & Infrastructure",
        "budget": Decimal("45000000.00"),
        "is_active": True,
    },
    {
        "name": "TechFest Exhibition Ground",
        "site_code": "TEG-003",
        "address": "Venue 7, Bandra Kurla Complex, Mumbai",
        "site_type": "Event Site",
        "budget": Decimal("3200000.00"),
        "is_active": True,
    },
    {
        "name": "Lakeside Villa Renovation",
        "site_code": "LVR-004",
        "address": "No. 23, Boat Club Road, Pune",
        "site_type": "Renovation & Interior",
        "budget": Decimal("1850000.00"),
        "is_active": True,
    },
    {
        "name": "Warehouse Complex Phase-1",
        "site_code": "WCP-005",
        "address": "Industrial Area Phase-2, Chandigarh",
        "site_type": "Building Construction",
        "budget": Decimal("8700000.00"),
        "is_active": False,
    },
]


def seed():
    db = SessionLocal()
    try:
        # Fetch type map
        type_map = {t.name: t for t in db.query(SiteType).all()}
        if not type_map:
            print("ERROR: No site types found. Run seed_reference_data.py first.")
            sys.exit(1)

        # Fetch operators
        operators = (
            db.query(User)
            .filter(User.role == UserRole.SITE_OPERATOR, User.is_active == True)
            .all()
        )
        admin = db.query(User).filter(User.role == UserRole.ADMIN).first()
        if not admin:
            print("ERROR: No admin user found. Run create_admin.py first.")
            sys.exit(1)

        created_sites = []
        for s in SITES:
            site_type = type_map.get(s["site_type"])
            if not site_type:
                print(f"  ! Skipping site '{s['name']}': site type '{s['site_type']}' not found")
                continue

            existing = db.query(Site).filter(Site.site_code == s["site_code"]).first()
            if existing:
                print(f"  . Site exists: {s['name']}")
                created_sites.append(existing)
                continue

            site = Site(
                name=s["name"],
                site_code=s["site_code"],
                address=s["address"],
                site_type_id=site_type.id,
                is_active=s["is_active"],
            )
            db.add(site)
            db.flush()
            print(f"  + Site: {s['name']} ({s['site_code']})")

            # Create budget
            budget = Budget(
                site_id=site.id,
                approved_amount=s["budget"],
                notes="Initial budget allocation",
            )
            db.add(budget)
            print(f"    + Budget: ₹{s['budget']:,.2f}")

            created_sites.append(site)

        db.flush()

        # Assign operators to active sites
        active_sites = [s for s in created_sites if s.is_active]
        for i, site in enumerate(active_sites):
            if not operators:
                break
            operator = operators[i % len(operators)]

            existing_assignment = (
                db.query(SiteAssignment)
                .filter(
                    SiteAssignment.site_id == site.id,
                    SiteAssignment.operator_id == operator.id,
                    SiteAssignment.is_active == True,
                )
                .first()
            )
            if existing_assignment:
                print(f"  . Assignment exists: {operator.email} -> {site.name}")
                continue

            assignment = SiteAssignment(
                site_id=site.id,
                operator_id=operator.id,
                assigned_by=admin.id,
                is_active=True,
            )
            db.add(assignment)
            print(f"  + Assignment: {operator.email} -> {site.name}")

        db.commit()
        print("\nDemo data seed complete.")

    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    print("Seeding demo data (development only)...\n")
    seed()

