"""Idempotent demonstration seed scripts for the Test School tenant.

Each module exposes ``async def main()`` and can run standalone:

    python -m scripts.seed_test_school_base
    python -m scripts.seed_test_school_classes
    python -m scripts.seed_academic_year
    python -m scripts.seed_inventory

``python -m app.db.bootstrap`` runs all four in order, after the platform
reference seed, so a deployed container starts with demonstration data.
"""
