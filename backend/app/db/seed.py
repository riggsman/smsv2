"""Idempotent baseline seeding for a fresh SMSv2 database.

Run inside the api container from /app (the Dockerfile WORKDIR):

    python -m app.db.seed reference
    python -m app.db.seed platform-admin --email admin@example.com --password '...'
    python -m app.db.seed school --school-name "My School" \
        --admin-email eyamberigobert2017+school_admin@gmail.com --admin-password '...'
    python -m app.db.seed all --school-name "My School" \
        --admin-email eyamberigobert2017+school_admin@gmail.com --admin-password '...'
    python -m app.db.seed demo
    python -m app.db.seed codes
    python -m app.db.seed status

`reference` applies `backend/seed/reference_data.sql`, the same generated,
idempotent platform snapshot the CI test job loads after building the schema
from the models. It has no tenant, user, or school rows; `platform-admin` and
`school` create those.

`demo` applies the reference data, then creates Test School (id 5) with its
users, classes, stream, subjects and enrollments, and finally runs the scripts in
`scripts/` that fill its classes, academic year, report cards and inventory.
The same demonstration data is applied during database bootstrap, which the
deployed api container runs before uvicorn starts, when SEED_DEMO_ON_STARTUP
is true.

Credentials and school details can also come from the environment:
    SEED_PLATFORM_ADMIN_EMAIL / SEED_PLATFORM_ADMIN_PASSWORD / SEED_PLATFORM_ADMIN_NAME
    SEED_SCHOOL_NAME / SEED_SCHOOL_SECTION / SEED_SCHOOL_CITY
    SEED_SCHOOL_CODE / SEED_SCHOOL_TIMEZONE / SEED_INSTITUTION_TYPE
    SEED_SCHOOL_ADMIN_EMAIL / SEED_SCHOOL_ADMIN_PASSWORD / SEED_SCHOOL_ADMIN_NAME
    SEED_SCHOOL_ADMIN_PHONE
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path
from typing import Optional

import psycopg
from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.db.models.access import Role, UserRole
from app.db.models.identity import (
    InstitutionMembership,
    InstitutionType,
    School,
    User,
)
from app.modules.schools.codes import (
    backfill_institution_codes,
    generate_institution_code_sync,
)

BACKEND_DIR = Path(__file__).resolve().parents[2]
REFERENCE_SQL = BACKEND_DIR / "seed" / "reference_data.sql"
SEED_HISTORY_TABLE = "seed_history"
REFERENCE_KEY = REFERENCE_SQL.name


def _env(*names: str, default: Optional[str] = None) -> Optional[str]:
    for name in names:
        value = os.environ.get(name)
        if value:
            return value
    return default


def _dsn() -> str:
    return settings.DATABASE_SYNC_URL.replace("+psycopg", "")


def seed_reference(force: bool = False) -> None:
    if not REFERENCE_SQL.exists():
        raise SystemExit(f"Reference seed not found: {REFERENCE_SQL}")
    sql = REFERENCE_SQL.read_text(encoding="utf-8")
    with psycopg.connect(_dsn(), autocommit=False) as connection:
        connection.execute(
            f"""
            CREATE TABLE IF NOT EXISTS {SEED_HISTORY_TABLE} (
                key VARCHAR(200) PRIMARY KEY,
                applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
            )
            """
        )
        applied = {
            row[0]
            for row in connection.execute(
                f"SELECT key FROM {SEED_HISTORY_TABLE}"
            )
        }
        if REFERENCE_KEY in applied and not force:
            print(f"  skip   {REFERENCE_KEY} (already applied; use --force to re-run)")
            return
        print(f"  apply  {REFERENCE_KEY}")
        connection.execute(sql)
        connection.execute(
            f"""
            INSERT INTO {SEED_HISTORY_TABLE} (key) VALUES (%s)
            ON CONFLICT DO NOTHING
            """,
            (REFERENCE_KEY,),
        )
        connection.commit()


async def seed_demo() -> None:
    """Create Test School and its demonstration data.

    Applies the idempotent scripts under ``backend/scripts`` in dependency
    order. The platform reference data (``reference_data.sql``) must already
    be applied, because the scripts reuse the institution types and roles it
    creates. Safe to run on every database bootstrap or deploy.
    """
    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))

    from scripts import (
        seed_academic_year,
        seed_admission_applications,
        seed_assignments,
        seed_branches,
        seed_fee_adjustments,
        seed_inventory,
        seed_library,
        seed_report_cards,
        seed_test_school_base,
        seed_test_school_classes,
        seed_test_university,
        seed_test_university_year,
    )

    try:
        await seed_test_school_base.main()
        await seed_test_school_classes.main()
        await seed_academic_year.main()
        await seed_fee_adjustments.main()
        await seed_admission_applications.main()
        await seed_assignments.main()
        await seed_report_cards.main()
        await seed_inventory.main()
        await seed_library.main()
        await seed_branches.main()
        await seed_test_university.main()
        await seed_test_university_year.main()
    finally:
        # bootstrap runs this in its own event loop before uvicorn starts, so
        # release pooled connections that belong to this loop.
        from app.core.database import engine

        await engine.dispose()


def _institution_type(session: Session, code: str) -> InstitutionType:
    institution_type = session.scalar(
        select(InstitutionType).where(InstitutionType.code == code.upper())
    )
    if institution_type is None:
        raise SystemExit(
            f"Unknown institution type '{code}'. Run 'python -m app.db.seed reference' first."
        )
    return institution_type


def create_platform_admin(
    session: Session,
    *,
    email: str,
    password: str,
    name: str,
    phone: Optional[str],
    language: str,
) -> User:
    existing = session.scalar(select(User).where(User.email == email))
    if existing is not None:
        print(f"Platform admin already exists: {email} (id={existing.id})")
        return existing

    user = User(
        school_id=None,
        user_type="PLATFORM",
        role="SUPER_ADMIN",
        name=name,
        phone=phone,
        email=email,
        password_hash=hash_password(password),
        status="ACTIVE",
        language=language,
    )
    session.add(user)
    session.flush()
    print(f"Created platform admin: {email} (id={user.id})")
    return user


def create_school_admin(
    session: Session,
    *,
    school_name: str,
    section: str,
    city: Optional[str],
    code: Optional[str],
    timezone: str,
    institution_type_code: str,
    admin_name: str,
    admin_email: str,
    admin_password: str,
    admin_phone: Optional[str],
    language: str,
) -> School:
    institution_type = _institution_type(session, institution_type_code)

    school = session.scalar(select(School).where(School.name == school_name))
    if school is None:
        school = School(
            name=school_name,
            section=section,
            city=city,
            status="ACTIVE",
            institution_type_id=institution_type.id,
            code=code,
            language=language,
            timezone=timezone,
        )
        session.add(school)
        session.flush()
        print(f"Created school: {school_name} (id={school.id})")
    else:
        print(f"School already exists: {school_name} (id={school.id})")
    if not school.code:
        # No --school-code given: generate one, as registration does.
        school.code = generate_institution_code_sync(session, school.name, school.id)
        session.flush()
        print(f"Institution code: {school.code}")

    admin = session.scalar(select(User).where(User.email == admin_email))
    if admin is None:
        admin = User(
            school_id=school.id,
            user_type="TENANT",
            role="SCHOOL_ADMIN",
            name=admin_name,
            phone=admin_phone,
            email=admin_email,
            password_hash=hash_password(admin_password),
            status="ACTIVE",
            language=language,
        )
        session.add(admin)
        session.flush()
        print(f"Created school admin: {admin_email} (id={admin.id})")
    else:
        if admin.user_type != "TENANT" or admin.school_id != school.id:
            raise SystemExit(
                f"User {admin_email} already exists outside {school_name}; choose another email."
            )
        print(f"School admin already exists: {admin_email} (id={admin.id})")

    membership = session.scalar(
        select(InstitutionMembership).where(
            InstitutionMembership.user_id == admin.id,
            InstitutionMembership.school_id == school.id,
        )
    )
    if membership is None:
        membership = InstitutionMembership(
            school_id=school.id,
            user_id=admin.id,
            status="ACTIVE",
            is_primary=True,
        )
        session.add(membership)
        session.flush()
        print(f"Linked membership: {admin_email} -> {school_name}")

    role = session.scalar(select(Role).where(Role.code == "SCHOOL_ADMIN"))
    if role is not None:
        existing_role = session.scalar(
            select(UserRole).where(
                UserRole.membership_id == membership.id,
                UserRole.role_id == role.id,
            )
        )
        if existing_role is None:
            session.add(UserRole(membership_id=membership.id, role_id=role.id))
            session.flush()

    session.commit()
    return school


def seed_institution_codes(engine: Optional[Engine] = None) -> int:
    """Generate codes for schools created without one. Safe to re-run."""
    owned = engine is None
    engine = engine or _engine()
    try:
        with Session(engine) as session:
            changed = backfill_institution_codes(session)
            session.commit()
    finally:
        if owned:
            engine.dispose()
    for school_id, name, code in changed:
        print(f"  {code}  {name} (id={school_id})")
    print(f"Institution codes generated: {len(changed)}")
    return len(changed)


def _run_bootstrap() -> None:
    from app.db import bootstrap

    code = bootstrap.main()
    if code != 0:
        raise SystemExit(f"Database bootstrap failed with exit code {code}")


def _engine() -> Engine:
    return create_engine(settings.DATABASE_SYNC_URL)


def _cmd_reference(args: argparse.Namespace) -> None:
    if not args.no_bootstrap:
        _run_bootstrap()
    print("Seeding platform reference data:")
    seed_reference(force=args.force)
    print("Reference data ready.")


def _cmd_platform_admin(engine: Engine, args: argparse.Namespace) -> None:
    if not args.email or not args.password:
        raise SystemExit(
            "Platform admin requires --email and --password "
            "(or SEED_PLATFORM_ADMIN_EMAIL / SEED_PLATFORM_ADMIN_PASSWORD)."
        )
    with Session(engine) as session:
        create_platform_admin(
            session,
            email=args.email,
            password=args.password,
            name=args.name,
            phone=args.phone,
            language=args.language,
        )
        session.commit()


def _require_school_credentials(args: argparse.Namespace) -> None:
    missing = []
    if not args.school_name:
        missing.append("--school-name")
    if not args.admin_email:
        missing.append("--admin-email")
    if not args.admin_password:
        missing.append("--admin-password")
    if missing:
        raise SystemExit(
            "School seeding requires " + ", ".join(missing) + " "
            "(or the matching SEED_* environment variables)."
        )


def _cmd_school(engine: Engine, args: argparse.Namespace) -> None:
    _require_school_credentials(args)
    with Session(engine) as session:
        create_school_admin(
            session,
            school_name=args.school_name,
            section=args.school_section,
            city=args.school_city,
            code=args.school_code,
            timezone=args.school_timezone,
            institution_type_code=args.institution_type,
            admin_name=args.admin_name,
            admin_email=args.admin_email,
            admin_password=args.admin_password,
            admin_phone=args.admin_phone,
            language=args.language,
        )


def _cmd_all(engine: Engine, args: argparse.Namespace) -> None:
    _require_school_credentials(args)
    _cmd_reference(args)
    _cmd_school(engine, args)


def _cmd_demo(engine: Engine, args: argparse.Namespace) -> None:
    _cmd_reference(args)
    print("Seeding Test School demonstration data:")
    asyncio.run(seed_demo())
    seed_institution_codes(engine)
    print("Demonstration data ready.")


def _cmd_codes(engine: Engine) -> None:
    print("Backfilling institution codes:")
    seed_institution_codes(engine)


def _cmd_status(engine: Engine) -> None:
    tables = [
        "institution_types",
        "modules",
        "features",
        "permissions",
        "platform_feature_policies",
        "platform_permission_policies",
        "roles",
        "role_permissions",
        "class_forms",
        "class_sections",
        "gce_courses",
        "subscription_plans",
        "users",
        "schools",
    ]
    with engine.connect() as connection:
        print(f"{'table':<30}{'rows':>8}")
        for table in tables:
            try:
                count = connection.execute(
                    text(f"SELECT count(*) FROM {table}")
                ).scalar_one()
            except Exception:
                count = "missing"
            print(f"{table:<30}{count:>8}")
        try:
            applied = (
                connection.execute(
                    text(f"SELECT key FROM {SEED_HISTORY_TABLE} ORDER BY key")
                )
                .scalars()
                .all()
            )
        except Exception:
            applied = []
        print("\nApplied seeds:")
        for key in applied:
            print(f"  {key}")
        if not applied:
            print("  (none)")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m app.db.seed",
        description="Seed baseline data for a fresh SMSv2 database.",
    )
    parser.add_argument(
        "command",
        choices=[
            "reference",
            "platform-admin",
            "school",
            "all",
            "demo",
            "codes",
            "status",
            "list",
        ],
        help="Action to perform.",
    )
    parser.add_argument(
        "--force", action="store_true", help="Re-apply the reference SQL."
    )
    parser.add_argument(
        "--no-bootstrap",
        action="store_true",
        help="Skip schema bootstrap before reference seeding.",
    )
    parser.add_argument("--language", default="EN", choices=["EN", "FR"])

    parser.add_argument(
        "--email", default=_env("SEED_PLATFORM_ADMIN_EMAIL", "SEED_ADMIN_EMAIL")
    )
    parser.add_argument(
        "--password", default=_env("SEED_PLATFORM_ADMIN_PASSWORD", "SEED_ADMIN_PASSWORD")
    )
    parser.add_argument(
        "--name",
        default=_env("SEED_PLATFORM_ADMIN_NAME", default="Platform Administrator"),
    )
    parser.add_argument("--phone", default=_env("SEED_PLATFORM_ADMIN_PHONE"))

    parser.add_argument("--school-name", default=_env("SEED_SCHOOL_NAME"))
    parser.add_argument(
        "--school-section", default=_env("SEED_SCHOOL_SECTION", default="EN")
    )
    parser.add_argument("--school-city", default=_env("SEED_SCHOOL_CITY"))
    parser.add_argument("--school-code", default=_env("SEED_SCHOOL_CODE"))
    parser.add_argument(
        "--school-timezone",
        default=_env("SEED_SCHOOL_TIMEZONE", default="Africa/Douala"),
    )
    parser.add_argument(
        "--institution-type",
        default=_env("SEED_INSTITUTION_TYPE", default="SECONDARY"),
    )
    parser.add_argument("--admin-email", default=_env("SEED_SCHOOL_ADMIN_EMAIL"))
    parser.add_argument("--admin-password", default=_env("SEED_SCHOOL_ADMIN_PASSWORD"))
    parser.add_argument(
        "--admin-name",
        default=_env("SEED_SCHOOL_ADMIN_NAME", default="School Administrator"),
    )
    parser.add_argument("--admin-phone", default=_env("SEED_SCHOOL_ADMIN_PHONE"))
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "list":
        print(REFERENCE_SQL)
        return 0

    engine = _engine()
    try:
        if args.command == "reference":
            _cmd_reference(args)
        elif args.command == "platform-admin":
            _cmd_platform_admin(engine, args)
        elif args.command == "school":
            _cmd_school(engine, args)
        elif args.command == "all":
            _cmd_all(engine, args)
        elif args.command == "demo":
            _cmd_demo(engine, args)
        elif args.command == "codes":
            _cmd_codes(engine)
        elif args.command == "status":
            _cmd_status(engine)
    finally:
        engine.dispose()
    return 0


if __name__ == "__main__":
    sys.exit(main())
