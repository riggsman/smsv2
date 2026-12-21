"""Run the acceptance checks (docs/acceptance-criteria.md) on a throwaway database.

Creates the database ``cbs_acceptance`` on the configured PostgreSQL server, builds it the way a
new deployment does (bootstrap with the demo seed, plus a platform admin and a second school for
the isolation checks), runs the Test University relationship checks and every automated
criterion, then drops it. The application's own database is never touched, and no real email is
sent. Needs a database user allowed to create databases (the docker-compose ``cbs`` user is).

    python -m scripts.acceptance.run                     # from backend/
    python -m scripts.acceptance.run --output results.txt
    docker compose exec api python -m scripts.acceptance.run

Exit code 0 when nothing fails. Takes a few minutes.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.core.config import settings

NAME = "cbs_acceptance"
BACKEND = Path(__file__).resolve().parents[2]
# Accounts that exist only in the throwaway database.
PLATFORM = ("eyamberigobert2017+platform_acceptance@gmail.com", "Platform#2026x")
OTHER = ("eyamberigobert2017+other_admin@gmail.com", "Other#2026x")
NOISE = ("dotenv", "Warning", "testclient")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", help="also write the full results to this file")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):  # Windows consoles default to cp1252
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    sync = make_url(settings.DATABASE_SYNC_URL)
    if sync.database == NAME or make_url(settings.DATABASE_URL).database == NAME:
        raise SystemExit(f"The application is configured to use {NAME}; refusing to drop it.")
    server = create_engine(sync.set(database="postgres"), isolation_level="AUTOCOMMIT")

    env = dict(os.environ)
    env["DATABASE_SYNC_URL"] = sync.set(database=NAME).render_as_string(hide_password=False)
    env["DATABASE_URL"] = make_url(settings.DATABASE_URL).set(database=NAME).render_as_string(hide_password=False)
    env["SEED_DEMO_ON_STARTUP"] = "true"
    env["ACCEPTANCE_THROWAWAY_DB"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(BACKEND), env.get("PYTHONPATH")]))

    lines: list[str] = []
    failed: list[str] = []

    def run(step: str, command: list[str], show: bool) -> None:
        print(f"... {step}", flush=True)
        done = subprocess.run([sys.executable, *command], cwd=BACKEND, env=env, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=1800)
        out = [line for line in (done.stdout + done.stderr).splitlines() if not any(n in line for n in NOISE)]
        lines.append(f"$ {step} -> exit {done.returncode}")
        lines.extend(out if show or done.returncode else out[-20:])
        if done.returncode:
            failed.append(step)

    with server.connect() as conn:
        conn.execute(text(f"DROP DATABASE IF EXISTS {NAME} WITH (FORCE)"))
        conn.execute(text(f"CREATE DATABASE {NAME}"))
    try:
        run("bootstrap and demo seed", ["-m", "app.db.bootstrap"], show=False)
        run("platform admin", ["seeder.py", "platform-admin", "--no-bootstrap", "--email", PLATFORM[0],
                               "--password", PLATFORM[1]], show=False)
        run("second school", ["seeder.py", "school", "--no-bootstrap", "--school-name", "Acceptance Other School",
                              "--school-code", "AOS-0099", "--admin-email", OTHER[0], "--admin-password", OTHER[1]], show=False)
        run("Test University relationships", ["-m", "scripts.acceptance.integrity"], show=True)
        run("acceptance criteria", ["-m", "scripts.acceptance.checks", *PLATFORM, *OTHER], show=True)
    finally:
        with server.connect() as conn:
            conn.execute(text(f"DROP DATABASE IF EXISTS {NAME} WITH (FORCE)"))
        server.dispose()

    report = "\n".join(lines)
    if args.output:
        Path(args.output).write_text(report + "\n", encoding="utf-8")
    print(report)
    print(f"\nthrowaway database {NAME} dropped; " + (f"FAILED: {', '.join(failed)}" if failed else "all steps passed"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
