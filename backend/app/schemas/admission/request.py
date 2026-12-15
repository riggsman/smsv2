"""Admission request schemas."""

from pydantic import BaseModel, Field
from typing import Optional


class StudentCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, description="Student full name")
    dob: Optional[str] = Field(default=None, description="Date of birth")
    gender: Optional[str] = Field(default=None, description="M | F | OTHER")
    status: str = Field(default="ACTIVE", description="ACTIVE | INACTIVE | TRANSFERRED | GRADUATED")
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
    academic_year: Optional[str] = Field(default=None, description="YYYY-YYYY; defaults to the current year")
    branch_id: Optional[int] = Field(default=None, description="Campus; empty for the main campus")
    academic_unit_id: Optional[int] = Field(default=None, description="University school or faculty")


class StudentUpdateRequest(BaseModel):
    name: Optional[str] = None
    dob: Optional[str] = None
    gender: Optional[str] = None
    status: Optional[str] = None


class StudentProfileUpdateRequest(BaseModel):
    birth_place: Optional[str] = None
    address: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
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


class EnrollmentCreateRequest(BaseModel):
    student_id: int
    academic_year: str
    class_id: int
    stream_id: int
    cycle: Optional[str] = Field(default=None, description="Auto-assigned from class if not provided")
    track: Optional[str] = Field(default=None, description="GENERAL | ARTS | SCIENCES")
    series: Optional[str] = Field(default=None, description="A1-A4, C, D, S1-S3")


class EnrollmentUpdateRequest(BaseModel):
    class_id: Optional[int] = None
    stream_id: Optional[int] = None
    track: Optional[str] = None
    series: Optional[str] = None
    status: Optional[str] = None


class ParentLinkCreateRequest(BaseModel):
    parent_id: int
    student_id: int
    relationship: str = Field(..., description="FATHER | MOTHER | GUARDIAN | OTHER")


class ParentLinkUpdateRequest(BaseModel):
    relationship: Optional[str] = None
    verified: Optional[bool] = None


class AdmissionWizardRequest(BaseModel):
    student_name: str = Field(..., min_length=2)
    dob: Optional[str] = None
    gender: Optional[str] = Field(default=None, description="M | F | OTHER")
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
    academic_year: str
    branch_id: Optional[int] = None
    academic_unit_id: Optional[int] = None
    class_id: int
    stream_id: int
    track: Optional[str] = None
    series: Optional[str] = None
    parent_id: Optional[int] = None
    relationship: Optional[str] = Field(default=None, description="FATHER | MOTHER | GUARDIAN | OTHER")
