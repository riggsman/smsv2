"""Convenience entry point for database seeding.

Run inside the api container (workdir /app):

    python seeder.py
    python seeder.py reference
    python seeder.py platform-admin --email you@example.com --password '...'
    python seeder.py school --school-name "My School" \
        --admin-email eyamberigobert2017+school_admin@gmail.com --admin-password '...'
    python seeder.py all --school-name "My School" \
        --admin-email eyamberigobert2017+school_admin@gmail.com --admin-password '...'
    python seeder.py demo
    python seeder.py status
    python seeder.py list

With no arguments it applies the idempotent platform reference data
(`seed/reference_data.sql`). Use `--help` for every option; values can also be
supplied through the matching SEED_* environment variables.
"""

from __future__ import annotations

import sys

from app.db.seed import main

if __name__ == "__main__":
    if len(sys.argv) == 1:
        sys.argv.append("reference")
    raise SystemExit(main())
