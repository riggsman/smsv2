"""Admission response schemas."""

from pydantic import AliasChoices, BaseModel, Field
from datetime import datetime
from typing import Optional


class StudentResponse(BaseModel):
    id: int
    school_id: int
    user_id: int
    name: str
    dob: Optional[datetime]
    gender: Optional[str]
    status: str
    created_at: datetime
    updated_at: datetime
    registration_number: Optional[str] = None
    previous_registration_number: Optional[str] = None
    branch_id: Optional[int] = None
    academic_unit_id: Optional[int] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    birth_place: Optional[str] = None
    address: Optional[str] = None
    institution_type: Optional[str] = None
    student_category: Optional[str] = None
    previous_school: Optional[str] = None
    guardian_name: Optional[str] = None
    guardian_phone: Optional[str] = None
    guardian_email: Optional[str] = None
    guardian_relationship: Optional[str] = None
    guardian_address: Optional[str] = None
    emergency_name: Optional[str] = None
    emergency_phone: Optional[str] = None
    emergency_email: Optional[str] = None
    emergency_relationship: Optional[str] = None
    emergency_address: Optional[str] = None
    application_status: Optional[str] = None
    class_name: Optional[str] = None
    stream_name: Optional[str] = None
    academic_year: Optional[str] = None
    track: Optional[str] = None
    series: Optional[str] = None

    model_config = {"from_attributes": True}


class EnrollmentResponse(BaseModel):
    id: int
    school_id: int
    academic_year: str
    student_id: int
    class_id: int
    stream_id: int
    cycle: Optional[str]
    track: Optional[str]
    series: Optional[str]
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ParentLinkResponse(BaseModel):
    id: int
    school_id: int
    parent_id: int
    student_id: int
    # Stored as parent_links.relationship_type; the API keeps the name "relationship".
    relationship: str = Field(validation_alias=AliasChoices("relationship_type", "relationship"))
    verified: bool
    created_at: datetime

    model_config = {"from_attributes": True, "populate_by_name": True}


class AdmissionWizardResponse(BaseModel):
    student_id: int
    enrollment_id: int
    invoice_id: int
    class_display: str
    total_amount: int
    status: str
    registration_number: str
    temporary_password: str
    invoice_status: str


class AdmissionDocumentResponse(BaseModel):
    id: int
    school_id: int
    student_id: int
    document_type: str
    file_name: str
    content_type: Optional[str]
    file_size: int
    download_url: str
    created_at: datetime

    model_config = {"from_attributes": True}
