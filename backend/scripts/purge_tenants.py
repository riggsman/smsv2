"""Delete every institution except the ones kept, with all their data.

    PYTHONPATH=. python scripts/purge_tenants.py --keep 5            # dry run: shows what would go
    PYTHONPATH=. python scripts/purge_tenants.py --keep 5 --yes      # deletes

Platform data (platform administrators, modules, features, plans in use) is
untouched. Logos of deleted institutions are removed from storage too. The
whole deletion is one transaction, and it is rolled back if any row of a kept
institution would disappear.
"""

from __future__ import annotations

import argparse
import asyncio

from sqlalchemy import bindparam, text

from app.core.database import engine
from app.db.purge import purge_schools, school_row_counts
from app.modules.branding import storage


async def main(keep: list[int], commit: bool) -> None:
    params = {"keep": tuple(keep)}
    async with engine.connect() as conn:
        transaction = await conn.begin()
        try:
            names = (await conn.execute(text("SELECT id, name FROM schools WHERE id IN :keep").bindparams(bindparam("keep", expanding=True)), params)).all()
            if len(names) != len(set(keep)):
                raise SystemExit(f"Not every school to keep exists: found {names}")
            logos = [row[0] for row in (await conn.execute(
                text("SELECT logo FROM schools WHERE id NOT IN :keep AND logo IS NOT NULL").bindparams(bindparam("keep", expanding=True)), params
            )).all()]
            before = {school_id: await school_row_counts(conn, school_id) for school_id in keep}

            # purge_schools builds plain SQL; expand the tuple into literals it can nest.
            literal_where = "id NOT IN (" + ", ".join(str(int(i)) for i in keep) + ")"
            counts = await purge_schools(conn, literal_where)

            after = {school_id: await school_row_counts(conn, school_id) for school_id in keep}
            changed = {
                school_id: {t: (before[school_id][t], after[school_id].get(t)) for t in before[school_id] if before[school_id][t] != after[school_id].get(t)}
                for school_id in keep
            }
            changed = {k: v for k, v in changed.items() if v}

            print("Keeping:", ", ".join(f"#{i} {n}" for i, n in names))
            print("Rows deleted per table:")
            for table, count in sorted(counts.items(), key=lambda item: -item[1]):
                print(f"  {table:45s} {count}")
            print("Schools left:", (await conn.execute(text("SELECT count(*) FROM schools"))).scalar_one())
            if changed:
                print("ABORTED: rows of a kept school would be deleted:", changed)
                await transaction.rollback()
                return
            if not commit:
                print("Dry run: nothing was deleted. Run again with --yes to delete.")
                await transaction.rollback()
                return
            await transaction.commit()
        except BaseException:
            if transaction.is_active:
                await transaction.rollback()
            raise
    for location in logos:
        await storage.delete_logo(location)
    print(f"Deleted. {len(logos)} logo file(s) removed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--keep", type=int, nargs="+", required=True, help="school ids to keep")
    parser.add_argument("--yes", action="store_true", help="actually delete (default: dry run)")
    args = parser.parse_args()
    asyncio.run(main(args.keep, args.yes))
