"""Database models package."""

from app.db.base import Base  # noqa: F401

# Import all models to register them with SQLAlchemy metadata
from app.db.models.identity import (  # noqa: F401
    InstitutionType, InstitutionMembership, School, User, Teacher, Student, Parent, ParentLink
)
from app.db.models.academic_structure import (  # noqa: F401
    Class, Stream, Classroom, Subject, StreamAssignment, ClassSection, ClassForm
)
from app.db.models.teachers import (  # noqa: F401
    TeacherAssignment, FormMaster
)
from app.db.models.enrollment import (  # noqa: F401
    Enrollment, StudentSubjectRegistration
)
from app.db.models.admission import (  # noqa: F401
    StudentProfile, AdmissionDocument
)
from app.db.models.curriculum import (  # noqa: F401
    GceCourse, GceSeries, GceSeriesCourse, SchoolCurriculumCourse, SchoolCurriculumSeries
)
from app.db.models.courses import Course, CourseOffering  # noqa: F401
from app.db.models.academics import (  # noqa: F401
    Assessment, Grade, GradeHistory, RemarkRule, ReportCard, TermLock
)
from app.db.models.attendance import (  # noqa: F401
    StudentAttendance, TeacherAttendance, Timetable, TimetableSettings, TimetableSlotSwap, UniversityCourseEnrollment
)
from app.db.models.fees import (  # noqa: F401
    FeeStructure, Invoice, Payment, Receipt
)
from app.db.models.inventory import (  # noqa: F401
    InventoryItem, InventoryMovement, InventoryPurchase, InventorySupplier, OperationalExpense
)
from app.db.models.promotion import (  # noqa: F401
    PromotionRule, PromotionResult, AuditLog
)
from app.db.models.reports import ReportExport  # noqa: F401
from app.db.models.backups import BackupSchedule, DatabaseBackup  # noqa: F401
from app.db.models.system_notifications import SystemNotificationRecipient  # noqa: F401
from app.db.models.downloads import DownloadEvent  # noqa: F401
from app.db.models.notifications import (  # noqa: F401
    NotificationSetting, NotificationTemplate, NotificationLog, InAppNotification
)
from app.db.models.platform_settings import PlatformSetting  # noqa: F401
from app.db.models.subscriptions import (  # noqa: F401
    SubscriptionPlan,
    TenantSubscription,
    SubscriptionReminderLog,
)
from app.db.models.academic_calendar import AcademicCalendar  # noqa: F401
from app.db.models.numbering import (  # noqa: F401
    AcademicUnit, InstitutionCode, RegistrationSequence, SchoolBranch
)
from app.db.models.invitations import (  # noqa: F401
    PlatformNotification,
    SchoolInvitation,
    SchoolRegistrationRequest,
)
from app.db.models.notes import ClassNote  # noqa: F401
from app.db.models.access import (  # noqa: F401
    Module, Feature, FeatureDependency, PlatformFeaturePolicy, TenantFeatureConfig,
    Permission, PlatformPermissionPolicy, TenantPermissionPolicy, Role, RolePermission,
    UserRole, UserPermissionOverride, RoleResourceScope, UserResourceScope,
    AuthorizationAuditLog, AuthorizationCacheVersion, InstitutionSetting,
)

__all__ = [
    "Base",
    "InstitutionType", "InstitutionMembership",
    "School", "User", "Teacher", "Student", "Parent", "ParentLink",
    "Class", "Stream", "Classroom", "Subject", "StreamAssignment", "ClassSection", "ClassForm",
    "TeacherAssignment", "FormMaster",
    "Enrollment", "StudentSubjectRegistration",
    "StudentProfile", "AdmissionDocument",
    "GceCourse", "GceSeries", "GceSeriesCourse", "SchoolCurriculumCourse", "SchoolCurriculumSeries",
    "Course", "CourseOffering",
    "Assessment", "Grade", "GradeHistory", "RemarkRule", "ReportCard",
    "StudentAttendance", "TeacherAttendance", "Timetable", "TimetableSettings", "TimetableSlotSwap",
    "FeeStructure", "Invoice", "Payment", "Receipt",
    "InventorySupplier", "InventoryItem", "InventoryPurchase", "InventoryMovement", "OperationalExpense",
    "PromotionRule", "PromotionResult", "AuditLog",
    "ReportExport",
    "DownloadEvent",
    "NotificationSetting", "NotificationTemplate", "NotificationLog", "InAppNotification",
    "UniversityCourseEnrollment",
    "PlatformSetting",
    "SubscriptionPlan", "TenantSubscription", "SubscriptionReminderLog",
    "AcademicCalendar",
    "PlatformNotification", "SchoolInvitation", "SchoolRegistrationRequest",
    "Module", "Feature", "FeatureDependency", "PlatformFeaturePolicy",
    "TenantFeatureConfig", "Permission", "PlatformPermissionPolicy",
    "TenantPermissionPolicy", "Role", "RolePermission", "UserRole",
    "UserPermissionOverride", "RoleResourceScope", "UserResourceScope",
    "AuthorizationAuditLog", "AuthorizationCacheVersion", "InstitutionSetting",
    "ClassNote",
    "DatabaseBackup", "BackupSchedule",
]
