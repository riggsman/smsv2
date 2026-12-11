"""Schemas package - re-exports all request and response schemas.

Organization:
- Each module has its own subdirectory under app/schemas/
- Each module subdirectory contains:
  - request.py  -> Pydantic models for incoming request bodies
  - response.py -> Pydantic models for outgoing API responses
  - __init__.py -> re-exports all schemas from that module

Usage:
    from app.schemas.auth import RegisterRequest, TokenResponse
    from app.schemas.fees import CashPaymentCreateRequest, PaymentResponse
"""

from app.schemas.auth import (
    RegisterRequest,
    LoginRequest,
    RefreshTokenRequest,
    PasswordResetRequest,
    PasswordResetConfirmRequest,
    TokenResponse,
    UserResponse as AuthUserResponse,
    MeResponse,
    MessageResponse,
)
from app.schemas.schools import (
    SchoolCreateRequest,
    SchoolUpdateRequest,
    SchoolResponse,
    SchoolListResponse,
)
from app.schemas.users import (
    UserCreateRequest,
    UserUpdateRequest,
    UserResponse,
    UserListResponse,
)
from app.schemas.platform_settings import (
    PlatformSettingsResetRequest,
    PlatformSettingsUpdateRequest,
    PlatformSettingResponse,
    PlatformSettingsResponse,
)
from app.schemas.academic_structure import (
    ClassCreateRequest,
    ClassUpdateRequest,
    StreamCreateRequest,
    StreamUpdateRequest,
    ClassroomCreateRequest,
    ClassroomUpdateRequest,
    SubjectCreateRequest,
    SubjectUpdateRequest,
    StreamAssignmentCreateRequest,
    StreamAssignmentUpdateRequest,
    ClassResponse,
    StreamResponse,
    ClassroomResponse,
    SubjectResponse,
    StreamAssignmentResponse,
)
from app.schemas.teachers import (
    TeacherCreateRequest,
    TeacherUpdateRequest,
    TeacherAssignmentCreateRequest,
    TeacherAssignmentUpdateRequest,
    FormMasterCreateRequest,
    FormMasterUpdateRequest,
    TeacherResponse,
    TeacherAssignmentResponse,
    FormMasterResponse,
)
from app.schemas.admission import (
    StudentCreateRequest,
    StudentUpdateRequest,
    EnrollmentCreateRequest,
    EnrollmentUpdateRequest,
    ParentLinkCreateRequest,
    ParentLinkUpdateRequest,
    StudentResponse,
    EnrollmentResponse,
    ParentLinkResponse,
)
from app.schemas.academics import (
    AssessmentCreateRequest,
    AssessmentUpdateRequest,
    GradeCreateRequest,
    GradeUpdateRequest,
    GradeSubmissionRequest,
    GradeDecisionRequest,
    RemarkRuleCreateRequest,
    RemarkRuleUpdateRequest,
    TermLockRequest,
    AssessmentResponse,
    GradeResponse,
    GradeHistoryResponse,
    PendingGradeResponse,
    RemarkRuleResponse,
    ReportCardResponse,
)
from app.schemas.attendance import (
    StudentAttendanceCreateRequest,
    StudentAttendanceUpdateRequest,
    TeacherAttendanceCreateRequest,
    TeacherAttendanceUpdateRequest,
    StudentAttendanceResponse,
    TeacherAttendanceResponse,
)
from app.schemas.timetable import (
    TimetableSettingsCreateRequest,
    TimetableEntryCreateRequest,
    TimetableEntryUpdateRequest,
    TimetablePublishRequest,
    TimetableSettingsResponse,
    TimetableEntryResponse,
)
from app.schemas.fees import (
    FeeStructureCreateRequest,
    FeeStructureUpdateRequest,
    CashPaymentCreateRequest,
    MoMoInitiateRequest,
    PaymentReversalRequest,
    FeeStructureResponse,
    InvoiceResponse,
    InvoiceItemResponse,
    InvoiceDetailResponse,
    PaymentResponse,
    PaymentInitiateResponse,
    ReceiptResponse,
)
from app.schemas.promotion import (
    PromotionRuleCreateRequest,
    PromotionRuleUpdateRequest,
    PromotionRunRequest,
    PromotionResultAdjustRequest,
    TrackChoiceRequest,
    PromotionRuleResponse,
    PromotionResultResponse,
)
from app.schemas.parent_portal import (
    AbsenceJustifyRequest,
    ParentMessageRequest,
    ChildDashboardResponse,
    ChildrenListResponse,
    ReceiptDownloadResponse,
)
from app.schemas.promotion import (
    PromotionRuleCreateRequest,
    PromotionRuleUpdateRequest,
    PromotionRunRequest,
    PromotionResultAdjustRequest,
    TrackChoiceRequest,
    PromotionRuleResponse,
    PromotionResultResponse,
)
from app.schemas.attendance import (
    StudentAttendanceCreateRequest,
    StudentAttendanceUpdateRequest,
    TeacherAttendanceCreateRequest,
    TeacherAttendanceUpdateRequest,
    TimetableSettingsCreateRequest,
    TimetableSettingsUpdateRequest,
    TimetableEntryCreateRequest,
    TimetableEntryUpdateRequest,
    TimetablePublishRequest,
    TimetableGenerateRequest,
    StudentAttendanceResponse,
    TeacherAttendanceResponse,
    TimetableSettingsResponse,
    TimetableEntryResponse,
)
from app.schemas.reports import (
    ReportCardGenerateRequest,
    ReportCardPublishRequest,
    FeeReportRequest,
    AttendanceReportRequest,
    GradeReportRequest,
    PromotionReportRequest,
    ReportExportResponse,
    KPIResponse,
)
from app.schemas.university import (
    UniversityCourseEnrollmentCreateRequest,
    UniversityCourseEnrollmentUpdateRequest,
    UniversityCourseEnrollmentDropRequest,
    UniversityCourseEnrollmentResponse,
)
from app.schemas.audit import (
    AuditLogFilterRequest,
    AuditLogResponse,
    AuditLogListResponse,
)

__all__ = [
    # Auth
    "RegisterRequest",
    "LoginRequest",
    "RefreshTokenRequest",
    "PasswordResetRequest",
    "PasswordResetConfirmRequest",
    "TokenResponse",
    "AuthUserResponse",
    "MeResponse",
    "MessageResponse",
    # Schools
    "SchoolCreateRequest",
    "SchoolUpdateRequest",
    "SchoolResponse",
    "SchoolListResponse",
    # Users
    "UserCreateRequest",
    "UserUpdateRequest",
    "UserResponse",
    "UserListResponse",
    # Academic Structure
    "ClassCreateRequest",
    "ClassUpdateRequest",
    "StreamCreateRequest",
    "StreamUpdateRequest",
    "ClassroomCreateRequest",
    "ClassroomUpdateRequest",
    "SubjectCreateRequest",
    "SubjectUpdateRequest",
    "StreamAssignmentCreateRequest",
    "StreamAssignmentUpdateRequest",
    "ClassResponse",
    "StreamResponse",
    "ClassroomResponse",
    "SubjectResponse",
    "StreamAssignmentResponse",
    # Teachers
    "TeacherCreateRequest",
    "TeacherUpdateRequest",
    "TeacherAssignmentCreateRequest",
    "TeacherAssignmentUpdateRequest",
    "FormMasterCreateRequest",
    "FormMasterUpdateRequest",
    "TeacherResponse",
    "TeacherAssignmentResponse",
    "FormMasterResponse",
    # Admission
    "StudentCreateRequest",
    "StudentUpdateRequest",
    "EnrollmentCreateRequest",
    "EnrollmentUpdateRequest",
    "ParentLinkCreateRequest",
    "ParentLinkUpdateRequest",
    "StudentResponse",
    "EnrollmentResponse",
    "ParentLinkResponse",
    # Academics
    "AssessmentCreateRequest",
    "AssessmentUpdateRequest",
    "GradeCreateRequest",
    "GradeUpdateRequest",
    "GradeSubmissionRequest",
    "GradeDecisionRequest",
    "RemarkRuleCreateRequest",
    "RemarkRuleUpdateRequest",
    "TermLockRequest",
    "AssessmentResponse",
    "GradeResponse",
    "GradeHistoryResponse",
    "PendingGradeResponse",
    "RemarkRuleResponse",
    "ReportCardResponse",
    # Attendance
    "StudentAttendanceCreateRequest",
    "StudentAttendanceUpdateRequest",
    "TeacherAttendanceCreateRequest",
    "TeacherAttendanceUpdateRequest",
    "StudentAttendanceResponse",
    "TeacherAttendanceResponse",
    # Timetable
    "TimetableSettingsCreateRequest",
    "TimetableEntryCreateRequest",
    "TimetableEntryUpdateRequest",
    "TimetablePublishRequest",
    "TimetableSettingsResponse",
    "TimetableEntryResponse",
    # Fees
    "FeeStructureCreateRequest",
    "FeeStructureUpdateRequest",
    "CashPaymentCreateRequest",
    "MoMoInitiateRequest",
    "PaymentReversalRequest",
    "FeeStructureResponse",
    "InvoiceResponse",
    "InvoiceItemResponse",
    "InvoiceDetailResponse",
    "PaymentResponse",
    "PaymentInitiateResponse",
    "ReceiptResponse",
    # Promotion
    "PromotionRuleCreateRequest",
    "PromotionRuleUpdateRequest",
    "PromotionRunRequest",
    "PromotionResultAdjustRequest",
    "TrackChoiceRequest",
    "PromotionRuleResponse",
    "PromotionResultResponse",
    # Notifications (v1.1 multi-channel)
    # Parent Portal
    "AbsenceJustifyRequest",
    "ParentMessageRequest",
    "ChildDashboardResponse",
    "ChildrenListResponse",
    "ReceiptDownloadResponse",
    # Attendance
    "StudentAttendanceCreateRequest",
    "StudentAttendanceUpdateRequest",
    "TeacherAttendanceCreateRequest",
    "TeacherAttendanceUpdateRequest",
    "TimetableSettingsCreateRequest",
    "TimetableSettingsUpdateRequest",
    "TimetableEntryCreateRequest",
    "TimetableEntryUpdateRequest",
    "TimetablePublishRequest",
    "TimetableGenerateRequest",
    "StudentAttendanceResponse",
    "TeacherAttendanceResponse",
    "TimetableSettingsResponse",
    "TimetableEntryResponse",
    # Promotion
    "PromotionRuleCreateRequest",
    "PromotionRuleUpdateRequest",
    "PromotionRunRequest",
    "PromotionResultAdjustRequest",
    "TrackChoiceRequest",
    "PromotionRuleResponse",
    "PromotionResultResponse",
    # Reports
    "ReportCardGenerateRequest",
    "ReportCardPublishRequest",
    "FeeReportRequest",
    "AttendanceReportRequest",
    "GradeReportRequest",
    "PromotionReportRequest",
    "ReportExportResponse",
    "KPIResponse",
    # University course enrollment (v1.2)
    "UniversityCourseEnrollmentCreateRequest",
    "UniversityCourseEnrollmentUpdateRequest",
    "UniversityCourseEnrollmentDropRequest",
    "UniversityCourseEnrollmentResponse",
    # Audit
    "AuditLogFilterRequest",
    "AuditLogResponse",
    "AuditLogListResponse",
    # Notifications (v1.1 multi-channel)
    "NotificationSettingsRequest",
    "NotificationTemplateRequest",
    "NotificationSendRequest",
    "NotificationLogsFilterRequest",
    "NotificationSettingsResponse",
    "NotificationTemplateResponse",
    "NotificationSendResponse",
    "NotificationLogResponse",
    "NotificationLogListResponse",
    # Platform settings
    "PlatformSettingsResetRequest",
    "PlatformSettingsUpdateRequest",
    "PlatformSettingResponse",
    "PlatformSettingsResponse",
]
