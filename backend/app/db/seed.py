"""Idempotent baseline seeding for a fresh SMSv2 database.

Run inside the api container from /app (the Dockerfile WORKDIR):

    python -m app.db.seed reference
    python -m app.db.seed platform-admin --email admin@example.com --password '...'
    python -m app.db.seed school --school-name "My School" \
        --admin-email admin@school.com --admin-password '...'
    python -m app.db.seed all --school-name "My School" \
        --admin-email admin@school.com --admin-password '...'
    python -m app.db.seed status

`reference` recreates the platform data that normally arrives through Alembic
data migrations. Those migrations are replayed with schema operations disabled
because bootstrap builds the schema from the SQLAlchemy models and then stamps
the head revision, so the migration chain is never executed on a fresh database.
Keeping the seed definitions in the migrations avoids duplicating them here.

Credentials and school details can also come from the environment:
    SEED_PLATFORM_ADMIN_EMAIL / SEED_PLATFORM_ADMIN_PASSWORD / SEED_PLATFORM_ADMIN_NAME
    SEED_SCHOOL_NAME / SEED_SCHOOL_SECTION / SEED_SCHOOL_CITY
    SEED_SCHOOL_CODE / SEED_SCHOOL_TIMEZONE / SEED_INSTITUTION_TYPE
    SEED_SCHOOL_ADMIN_EMAIL / SEED_SCHOOL_ADMIN_PASSWORD / SEED_SCHOOL_ADMIN_NAME
    SEED_SCHOOL_ADMIN_PHONE
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType
from typing import Optional

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import Connection, Engine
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

BACKEND_DIR = Path(__file__).resolve().parents[2]
VERSIONS_DIR = BACKEND_DIR / "alembic" / "versions"
SEED_HISTORY_TABLE = "seed_history"

SEEDS = [
    "c9d3e4f5a6b7_phase1_institutions",
    "e2f5a6b7c8d9_phase2_access",
    "f3a6b7c8d9e0_phase2_role_backfill",
    "a4b5c6d7e8f9_phase2_navigation_seed",
    "cd9ac066fd39_add_proprietor_role",
    "b1c2d3e4f5a6_add_vice_principal_role",
    "c2d3e4f5a6b7_add_class_sections",
    "e4f5a6b7c8d9_add_class_forms",
    "f5a6b7c8d9e1_teacher_notes",
    "b2c3d4e5f6a7_gce_course_catalog",
    "e3f4a5b6c7d8_subscriptions",
]

_KEEP_OPERATIONS = {
    "execute",
    "bulk_insert",
    "get_bind",
    "invoke",
    "f",
    "inline_literal",
    "run_async",
}
_DDL_PREFIXES = (
    "create_",
    "drop_",
    "alter_",
    "rename_",
    "add_",
    "batch_alter_table",
)


def _env(*names: str, default: Optional[str] = None) -> Optional[str]:
    for name in names:
        value = os.environ.get(name)
        if value:
            return value
    return default


def _load_migration(name: str) -> ModuleType:
    path = VERSIONS_DIR / f"{name}.py"
    if not path.exists():
        raise SystemExit(f"Migration file not found: {path}")
    spec = importlib.util.spec_from_file_location(f"_sms_seed_{name}", path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"Could not load migration: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _skip_operation(*_args, **_kwargs) -> None:
    return None


def _apply_migration(connection: Connection, module: ModuleType) -> None:
    """Run a migration's data statements while ignoring its schema statements."""
    operations = Operations(MigrationContext.configure(connection))
    for attribute in dir(operations):
        if attribute.startswith("_") or attribute in _KEEP_OPERATIONS:
            continue
        if attribute.startswith(_DDL_PREFIXES):
            setattr(operations, attribute, _skip_operation)
    operations._install_proxy()
    try:
        module.upgrade()
    finally:
        operations._remove_proxy()


def seed_reference(engine: Engine, force: bool = False) -> None:
    with engine.begin() as connection:
        connection.execute(
            text(
                f"""
                CREATE TABLE IF NOT EXISTS {SEED_HISTORY_TABLE} (
                    key VARCHAR(200) PRIMARY KEY,
                    applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
                )
                """
            )
        )
        applied = set(
            connection.execute(text(f"SELECT key FROM {SEED_HISTORY_TABLE}"))
            .scalars()
            .all()
        )
        for name in SEEDS:
            if name in applied and not force:
                print(f"  skip   {name}")
                continue
            print(f"  apply  {name}")
            with connection.begin_nested():
                _apply_migration(connection, _load_migration(name))
                connection.execute(
                    text(
                        f"INSERT INTO {SEED_HISTORY_TABLE} (key) VALUES (:key)"
                    ),
                    {"key": name},
                )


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
            session.add(
                UserRole(membership_id=membership.id, role_id=role.id)
            )
            session.flush()

    session.commit()
    return school


def _run_bootstrap() -> None:
    from app.db import bootstrap

    code = bootstrap.main()
    if code != 0:
        raise SystemExit(f"Database bootstrap failed with exit code {code}")


def _engine() -> Engine:
    return create_engine(settings.DATABASE_SYNC_URL)


def _cmd_reference(engine: Engine, args: argparse.Namespace) -> None:
    if not args.no_bootstrap:
        _run_bootstrap()
    print("Seeding platform reference data:")
    seed_reference(engine, force=args.force)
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
    _cmd_reference(engine, args)
    _cmd_school(engine, args)


def _cmd_status(engine: Engine) -> None:
    tables = [
        "institution_types",
        "modules",
        "features",
        "permissions",
        "roles",
        "class_forms",
        "class_sections",
        "gce_courses",
        "subscription_plans",
        "users",
        "schools",
    ]
    with engine.connect() as connection:
        print(f"{'table':<24}{'rows':>8}")
        for table in tables:
            try:
                count = connection.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()
            except Exception:
                count = "missing"
            print(f"{table:<24}{count:>8}")
        try:
            applied = connection.execute(
                text(f"SELECT key FROM {SEED_HISTORY_TABLE} ORDER BY key")
            ).scalars().all()
        except Exception:
            applied = []
        print("\nSeeded migrations:")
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
        choices=["reference", "platform-admin", "school", "all", "status", "list"],
        help="Action to perform.",
    )
    parser.add_argument("--force", action="store_true", help="Replay reference migrations.")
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
        for name in SEEDS:
            print(name)
        return 0

    engine = _engine()
    try:
        if args.command == "reference":
            _cmd_reference(engine, args)
        elif args.command == "platform-admin":
            _cmd_platform_admin(engine, args)
        elif args.command == "school":
            _cmd_school(engine, args)
        elif args.command == "all":
            _cmd_all(engine, args)
        elif args.command == "status":
            _cmd_status(engine)
    finally:
        engine.dispose()
    return 0


if __name__ == "__main__":
    sys.exit(main())
