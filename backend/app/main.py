"""FastAPI application factory and core middleware."""

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, Depends
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text

from app.core.config import settings
from app.core.database import get_db
from app.core.exceptions import add_exception_handlers
from app.core.request_log import RequestLogMiddleware

# Routers
from app.modules.auth import router as auth_router
from app.modules.access import (
    platform_router as platform_access_router,
    router as access_router,
)
from app.modules.schools import router as schools_router
from app.modules.institutions import (
    platform_router as platform_institutions_router,
    router as institutions_router,
)
from app.modules.platform_settings import router as platform_settings_router
from app.modules.academic_calendar import (
    platform_router as platform_academic_calendar_router,
    router as academic_calendar_router,
)
from app.modules.academic_structure import (
    class_forms_platform_router,
    platform_router as platform_class_sections_router,
    router as academic_structure_router,
)
from app.modules.curriculum import router as curriculum_router
from app.modules.teachers import router as teachers_router
from app.modules.admission import router as admission_router
from app.modules.health.router import router as health_router
from app.modules.assignments.router import router as assignments_router
from app.modules.library.router import router as library_router
from app.modules.branches.router import router as branches_router
from app.modules.offerings.router import router as offerings_router
from app.modules.results.router import router as results_router
from app.modules.admission.applications import public_router as applications_public_router, router as applications_router
from app.modules.class_list.router import router as class_list_router
from app.modules.branding.router import institution_router as branding_institution_router
from app.modules.branding.router import platform_router as branding_platform_router
from app.modules.branding.router import public_router as branding_public_router
from app.modules.branding.storage import start_logo_sync, stop_logo_sync
from app.modules.backups.service import start_backup_scheduler, stop_backup_scheduler
from app.modules.backups.router import router as backups_router
from app.modules.backups.restore_router import router as backups_restore_router
from app.modules.system_notifications.router import router as notification_recipients_router
from app.modules.numbering.router import institution_router as numbering_institution_router
from app.modules.numbering.router import platform_router as numbering_platform_router
from app.modules.maintenance.router import router as maintenance_router
from app.modules.platform_scope.router import router as platform_scope_router
from app.modules.platform_scope.scope import enforce_platform_scope
from app.modules.documents.router import public_router as documents_public_router
from app.modules.documents.router import router as documents_router
from app.modules.academics import router as academics_router
from app.modules.transcripts import router as transcripts_router
from app.modules.performance.router import router as performance_router
from app.modules.attendance import router as attendance_router
from app.modules.fees import router as fees_router
from app.modules.fees.adjustments_router import router as fee_adjustments_router
from app.modules.inventory import router as inventory_router
from app.modules.promotion import router as promotion_router
from app.modules.notifications import (
    platform_router as platform_notifications_router,
    router as notifications_router,
)
from app.modules.notifications.socket_server import socket_app
from app.modules.invitations import (
    platform_router as platform_invitations_router,
    public_router as invitations_router,
)
from app.modules.parent_portal import router as parent_portal_router
from app.modules.family_portal import router as family_portal_router
from app.modules.notes.router import router as notes_router
from app.modules.exports.router import router as exports_router
from app.modules.timetable.router import router as timetable_router
from app.modules.reports import router as reports_router
from app.modules.university import router as university_router
from app.modules.audit import router as audit_router
from app.modules.subscriptions.router import router as subscriptions_router
from app.modules.subscriptions.platform_router import (
    router as platform_subscriptions_router,
)
from app.modules.subscriptions.scheduler import (
    start_reminder_scheduler,
    stop_reminder_scheduler,
)

limiter = Limiter(key_func=get_remote_address)


# Still answered while the database is being restored.
RESTORE_OPEN_PATHS = {"/api/v1/platform/backups/restore/status", "/api/v1/maintenance"}


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: startup/shutdown hooks.
    
    Database migrations and seeding are run by 'python -m app.db.bootstrap'
    during deployment, not on every app start, to avoid blocking the server.
    """
    reminder_task, reminder_stop = start_reminder_scheduler()
    # Logos saved locally while MinIO was down are moved back once it answers.
    logo_task, logo_stop = start_logo_sync()
    # Scheduled database backups; also tidies backups interrupted by a restart.
    backup_task, backup_stop = start_backup_scheduler()
    try:
        yield
    finally:
        await stop_backup_scheduler(backup_task, backup_stop)
        await stop_logo_sync(logo_task, logo_stop)
        await stop_reminder_scheduler(reminder_task, reminder_stop)


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        description="Cameroon Bilingual School Management System API",
        version="1.0.0",
        docs_url="/api/docs" if settings.DOCS_ENABLED else None,
        openapi_url="/api/openapi.json" if settings.DOCS_ENABLED else None,
        redoc_url="/api/redoc" if settings.DOCS_ENABLED else None,
        lifespan=lifespan,
        # Platform admins: tenant changes need the tenant selected, platform-wide changes need none.
        dependencies=[Depends(enforce_platform_scope)],
    )

    # Rate limiting
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    # Exception handlers
    add_exception_handlers(app)

    # While the database is being restored nothing may use it: every API call except the
    # restore status (and the public maintenance state) is refused with 503. Added before
    # CORS so the refusal still carries CORS headers.
    @app.middleware("http")
    async def restore_gate(request: Request, call_next):
        from app.modules.maintenance.service import RESTORE_MESSAGE, restore_in_progress

        path = request.url.path
        if (
            restore_in_progress()
            and request.method != "OPTIONS"
            and path.startswith("/api/")
            and path not in RESTORE_OPEN_PATHS
        ):
            return JSONResponse(
                status_code=503,
                content={
                    "success": False,
                    "error": {
                        "code": "MAINTENANCE_MODE",
                        "message": RESTORE_MESSAGE,
                        "details": {"maintenance": True, "restoring": True},
                    },
                },
                headers={"Retry-After": "60"},
            )
        return await call_next(request)

    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Trusted hosts
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.ALLOWED_HOSTS)

    # Outermost: record every request and every failure. SQL is not included.
    app.add_middleware(RequestLogMiddleware)

    # Health
    @app.get("/health")
    async def health():
        return {"status": "healthy"}

    @app.get("/ready")
    async def ready(db: AsyncSession = Depends(get_db)):
        await db.execute(text("SELECT 1"))
        return {"status": "ready"}

    # Mount routers
    app.include_router(auth_router, prefix="/api/v1/auth", tags=["Auth"])
    app.include_router(
        platform_access_router,
        prefix="/api/v1/platform",
        tags=["Platform Authorization"],
    )
    app.include_router(
        access_router,
        prefix="/api/v1/institution",
        tags=["Institution Authorization"],
    )
    app.include_router(schools_router, prefix="/api/v1/schools", tags=["Schools"])
    app.include_router(
        platform_institutions_router,
        prefix="/api/v1/platform",
        tags=["Platform Institutions"],
    )
    app.include_router(
        institutions_router,
        prefix="/api/v1/institution",
        tags=["Institution"],
    )
    app.include_router(
        platform_settings_router,
        prefix="/api/v1/platform-settings",
        tags=["Platform Settings"],
    )
    app.include_router(
        platform_academic_calendar_router,
        prefix="/api/v1/platform/academic-calendars",
        tags=["Platform Academic Calendar"],
    )
    app.include_router(
        academic_calendar_router,
        prefix="/api/v1/institution/academic-calendars",
        tags=["Institution Academic Calendar"],
    )
    app.include_router(academic_structure_router, prefix="/api/v1/academic", tags=["Academic Structure"])
    app.include_router(
        platform_class_sections_router,
        prefix="/api/v1/platform/class-sections",
        tags=["Platform Class Sections"],
    )
    app.include_router(
        class_forms_platform_router,
        prefix="/api/v1/platform/class-forms",
        tags=["Platform Class Forms"],
    )
    app.include_router(curriculum_router, prefix="/api/v1/curriculum", tags=["Curriculum"])
    app.include_router(teachers_router, prefix="/api/v1/teachers", tags=["Teachers"])
    app.include_router(admission_router, prefix="/api/v1/admission", tags=["Admission"])
    app.include_router(applications_router, prefix="/api/v1/admission", tags=["Admission"])
    app.include_router(health_router, prefix="/api/v1/institution", tags=["Institution Configuration"])
    app.include_router(assignments_router, prefix="/api/v1/assignments", tags=["Assignments"])
    app.include_router(library_router, prefix="/api/v1/library", tags=["Library"])
    app.include_router(branches_router, prefix="/api/v1/institution", tags=["Institution Branches"])
    app.include_router(offerings_router, prefix="/api/v1/academic", tags=["Courses"])
    app.include_router(results_router, prefix="/api/v1/academics", tags=["Results approval"])
    app.include_router(applications_public_router, prefix="/api/v1/public", tags=["Admission"])
    app.include_router(class_list_router, prefix="/api/v1/class-lists", tags=["Class List"])
    app.include_router(academics_router, prefix="/api/v1/academics", tags=["Academics"])
    app.include_router(transcripts_router, prefix="/api/v1/academics", tags=["Academics"])
    app.include_router(performance_router, prefix="/api/v1/academics", tags=["Academics"])
    app.include_router(attendance_router, prefix="/api/v1/attendance", tags=["Attendance"])
    app.include_router(fees_router, prefix="/api/v1/fees", tags=["Fees"])
    app.include_router(fee_adjustments_router, prefix="/api/v1/fees", tags=["Fees"])
    app.include_router(inventory_router, prefix="/api/v1/inventory", tags=["Inventory"])
    app.include_router(promotion_router, prefix="/api/v1/promotion", tags=["Promotion"])
    app.include_router(notifications_router, prefix="/api/v1/notifications", tags=["Notifications"])
    app.include_router(
        platform_notifications_router,
        prefix="/api/v1/platform/notifications",
        tags=["Platform Notifications"],
    )
    app.include_router(
        invitations_router,
        prefix="/api/v1/invitations",
        tags=["Invitations"],
    )
    app.include_router(
        platform_invitations_router,
        prefix="/api/v1/platform/invitations",
        tags=["Platform Invitations"],
    )
    app.include_router(parent_portal_router, prefix="/api/v1/parent", tags=["Parent Portal"])
    app.include_router(family_portal_router, prefix="/api/v1/family", tags=["Family Portal"])
    app.include_router(notes_router, prefix="/api/v1/notes", tags=["Class notes"])
    app.include_router(exports_router, prefix="/api/v1/exports", tags=["Exports"])
    app.include_router(documents_router, prefix="/api/v1/documents", tags=["Documents"])
    app.include_router(documents_public_router, prefix="/api/v1/documents", tags=["Documents"])
    app.include_router(branding_public_router, prefix="/api/v1/branding", tags=["Branding"])
    app.include_router(branding_platform_router, prefix="/api/v1/platform", tags=["Branding"])
    app.include_router(branding_institution_router, prefix="/api/v1/institution", tags=["Branding"])
    app.include_router(numbering_institution_router, prefix="/api/v1/institution", tags=["Numbering"])
    app.include_router(numbering_platform_router, prefix="/api/v1/platform", tags=["Numbering"])
    app.include_router(maintenance_router, prefix="/api/v1/maintenance", tags=["Maintenance"])
    app.include_router(platform_scope_router, prefix="/api/v1/platform", tags=["Platform Scope"])
    # Before backups_router, so /backups/restore is not taken for /backups/{backup_id}.
    app.include_router(backups_restore_router, prefix="/api/v1/platform", tags=["Database Backups"])
    app.include_router(backups_router, prefix="/api/v1/platform", tags=["Database Backups"])
    app.include_router(notification_recipients_router, prefix="/api/v1/platform", tags=["Notification Emails"])
    app.include_router(timetable_router, prefix="/api/v1/timetable", tags=["Timetable"])
    app.include_router(reports_router, prefix="/api/v1/reports", tags=["Reports"])
    app.include_router(university_router, prefix="/api/v1/university", tags=["University"])
    app.include_router(audit_router, prefix="/api/v1/audit", tags=["Audit"])
    app.include_router(
        subscriptions_router,
        prefix="/api/v1",
        tags=["Subscriptions"],
    )
    app.include_router(
        platform_subscriptions_router,
        prefix="/api/v1/platform",
        tags=["Platform Subscriptions"],
    )

    # Mount Socket.IO for real-time WebSocket communication
    app.mount("/socket.io", socket_app)

    return app


app = create_app()
