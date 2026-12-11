"""Modules package - re-export all routers."""

from app.modules.auth.router import router as auth_router
from app.modules.schools.router import router as schools_router
from app.modules.academic_structure.router import router as academic_structure_router
from app.modules.curriculum.router import router as curriculum_router
from app.modules.teachers.router import router as teachers_router
from app.modules.admission.router import router as admission_router
from app.modules.academics.router import router as academics_router
from app.modules.attendance.router import router as attendance_router
from app.modules.fees.router import router as fees_router
from app.modules.promotion.router import router as promotion_router
from app.modules.notifications.router import router as notifications_router
from app.modules.parent_portal.router import router as parent_portal_router
from app.modules.reports.router import router as reports_router
from app.modules.audit.router import router as audit_router

__all__ = [
    "auth_router", "schools_router",
    "academic_structure_router", "curriculum_router", "teachers_router", "admission_router",
    "academics_router", "attendance_router",
    "fees_router", "promotion_router", "notifications_router",
    "parent_portal_router", "reports_router", "audit_router",
]
