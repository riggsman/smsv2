"""Admission applications for Test School, 2026-2027.

Three applications at different stages, none converted, so the review board has
something in each lane:

    APP-2026-00001  Brenda Tabi     Form 1       SUBMITTED (online form)
    APP-2026-00002  Junior Nkeng    Form 1       AWAITING_DOCUMENTS ("Birth certificate")
    APP-2026-00003  Paul Ewane      Upper Sixth  REJECTED ("No place left in series S1")

Guardian emails are plus-addresses of the shared test inbox. Idempotent. Run inside
the api container from /app:

    python -m scripts.seed_admission_applications

or as part of `python seeder.py demo`.
"""

from __future__ import annotations

import asyncio

from sqlalchemy import select

from app.core.database import AsyncSessionLocal, engine
from app.db.models.academic_structure import Class
from app.db.models.admission import AdmissionApplication, AdmissionApplicationEvent
from app.db.models.identity import School

SCHOOL_ID = 5
YEAR = "2026-2027"
PRINCIPAL_USER_ID = 3490

APPLICATIONS = (
    # reference, name, gender, dob, class, source, guardian, email, phone, path of statuses, reason
    ("APP-2026-00001", "Brenda Tabi", "F", "2014-05-21", "Form 1", "PUBLIC", "Grace Tabi",
     "eyamberigobert2017+applicant1@gmail.com", "677112233", ["SUBMITTED"], None),
    ("APP-2026-00002", "Junior Nkeng", "M", "2014-01-09", "Form 1", "STAFF", "Joseph Nkeng",
     "eyamberigobert2017+applicant2@gmail.com", "699445566", ["SUBMITTED", "UNDER_REVIEW", "AWAITING_DOCUMENTS"],
     "Birth certificate"),
    ("APP-2026-00003", "Paul Ewane", "M", "2009-11-30", "Upper Sixth", "STAFF", "Marie Ewane",
     "eyamberigobert2017+applicant3@gmail.com", "650778899", ["SUBMITTED", "UNDER_REVIEW", "REJECTED"],
     "No place left in series S1"),
)


async def main() -> None:
    created: list[str] = []
    async with AsyncSessionLocal() as session:
        school = await session.get(School, SCHOOL_ID)
        if school is None or school.name != "Test School":
            raise SystemExit("Refusing to seed: school 5 is not Test School.")
        classes = {c.name: c for c in (await session.scalars(select(Class).where(Class.school_id == SCHOOL_ID, Class.branch_id.is_(None)))).all()}
        for reference, name, gender, dob, class_name, source, guardian, email, phone, path, reason in APPLICATIONS:
            existing = await session.scalar(
                select(AdmissionApplication).where(
                    AdmissionApplication.school_id == SCHOOL_ID, AdmissionApplication.reference == reference
                )
            )
            if existing is not None:
                continue
            klass = classes.get(class_name)
            if klass is None:
                raise SystemExit(f"Class {class_name} is missing.")
            app = AdmissionApplication(
                school_id=SCHOOL_ID, reference=reference, academic_year=YEAR, source=source,
                applicant_name=name, gender=gender, dob=dob, class_id=klass.id,
                track="SCIENCES" if class_name == "Upper Sixth" else None,
                series="S1" if class_name == "Upper Sixth" else None,
                guardian_name=guardian, guardian_email=email, guardian_phone=phone,
                guardian_relationship="MOTHER" if guardian.split()[0] in ("Grace", "Marie") else "FATHER",
                status=path[-1], decision_reason=reason,
                reviewed_by=PRINCIPAL_USER_ID if len(path) > 1 else None,
                created_by=None if source == "PUBLIC" else PRINCIPAL_USER_ID,
            )
            session.add(app)
            await session.flush()
            previous = None
            for index, status in enumerate(path):
                session.add(AdmissionApplicationEvent(
                    application_id=app.id, from_status=previous, to_status=status,
                    comment=reason if index == len(path) - 1 and reason else None,
                    actor_id=None if (source == "PUBLIC" and index == 0) else PRINCIPAL_USER_ID,
                ))
                previous = status
            created.append(f"{reference} {name} ({path[-1].lower()})")
        await session.commit()
    print("Test School applications:", ", ".join(created) if created else "already up to date")


async def _run() -> None:
    try:
        await main()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(_run())
