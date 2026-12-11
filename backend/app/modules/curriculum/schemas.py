from typing import Optional

from pydantic import BaseModel, Field


class GceImportRequest(BaseModel):
    school_id: Optional[int] = Field(default=None, description="Required for platform administrators")
    activate_series: bool = True


class GceCourseItem(BaseModel):
    id: int
    board_code: str
    exam_level: str
    name: str
    category: str
    is_compulsory: bool
    has_practical: bool

    model_config = {"from_attributes": True}


class GceSeriesCourseItem(BaseModel):
    course_id: int
    board_code: str
    name: str
    requirement_type: str
    choice_group: Optional[str] = None

    model_config = {"from_attributes": True}


class GceSeriesItem(BaseModel):
    id: int
    code: str
    label: str
    track: str
    exam_level: str
    source: str
    legacy: bool
    courses: list[GceSeriesCourseItem] = []

    model_config = {"from_attributes": True}


class GceCatalogResponse(BaseModel):
    board: str
    courses: list[GceCourseItem]
    series: list[GceSeriesItem]


class ImportedGceCourseItem(BaseModel):
    course_id: int
    board_code: str
    exam_level: str
    name: str
    category: str
    is_compulsory: bool
    subject_id: int
    subject_name: str
    subject_code: Optional[str]


class ImportedGceSeriesItem(BaseModel):
    series_id: int
    code: str
    label: str
    track: str
    exam_level: str
    source: str
    legacy: bool
    active: bool
    courses: list[GceSeriesCourseItem] = []


class CurriculumOverviewResponse(BaseModel):
    school_id: int
    courses: list[ImportedGceCourseItem]
    series: list[ImportedGceSeriesItem]


class GceImportResponse(BaseModel):
    school_id: int
    subjects_created: int
    subjects_updated: int
    course_links_created: int
    course_links_updated: int
    series_created: int
    series_updated: int
    overview: CurriculumOverviewResponse


class GceUploadResponse(BaseModel):
    courses_created: int
    courses_updated: int
    series_created: int
    series_updated: int
    relationships_created: int
    relationships_updated: int
    school_import: Optional[GceImportResponse] = Field(default=None, alias="import", serialization_alias="import")

    model_config = {"populate_by_name": True}


class CurriculumUploadResponse(BaseModel):
    mode: str
    school_id: Optional[int]
    courses_created: int
    courses_updated: int
    series_created: int
    series_updated: int
    relationships_created: int
    relationships_updated: int
    offerings_created: int
    offerings_updated: int
    subjects_created: int
    subjects_updated: int
    skipped_rows: int
    school_import: Optional[GceImportResponse] = Field(default=None, alias="import", serialization_alias="import")

    model_config = {"populate_by_name": True}
