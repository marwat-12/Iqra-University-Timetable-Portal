"""
schemas.py — Pydantic validation schemas for all FastAPI endpoints.
"""
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=50)
    password: str = Field(..., min_length=1, max_length=128)


class ChangePasswordRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=50)
    new_password: str = Field(..., min_length=8, max_length=128)


class CreateUserRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=40)
    password: str = Field(..., min_length=8, max_length=128)
    role: str = Field(..., pattern="^(Admin|HOD|Manager)$")
    full_name: str = Field(..., min_length=2, max_length=80)
    department: str = Field(default="Computing", max_length=80)


class GenerateTimetableRequest(BaseModel):
    semester: str = Field(default="Fall", pattern="^(Fall|Spring|Summer)$")
    scope: str = Field(default="All", max_length=80)
    algorithm: str = Field(default="auto", max_length=40)
    hc_iter: int = Field(default=1200, ge=100, le=5000)
    seed: int = Field(default=42, ge=0, le=999999)
    auto_assign_teachers: bool = Field(default=False)


class MoveSessionRequest(BaseModel):
    semester: str = Field(default="Fall", pattern="^(Fall|Spring|Summer)$")
    session_index: int = Field(..., ge=0)
    new_day: int = Field(..., ge=0, le=4)
    new_start_block: int = Field(..., ge=1, le=7)
    new_room: str = Field(..., min_length=1, max_length=60)


class SwapTeacherRequest(BaseModel):
    semester: str = Field(default="Fall", pattern="^(Fall|Spring|Summer)$")
    course_code: str = Field(..., min_length=1, max_length=40)
    course_name: Optional[str] = Field(default=None, max_length=180)
    section: str = Field(..., min_length=1, max_length=60)
    student_group: str = Field(..., min_length=1, max_length=80)
    new_teacher: str = Field(..., min_length=2, max_length=100)
    allow_fifth_course: bool = Field(default=False)


class SectionPlanUpdateRequest(BaseModel):
    semester: str = Field(default="Fall", pattern="^(Fall|Spring|Summer)$")
    department: str
    degree: str
    version_key: str = Field(default="2025", max_length=60)
    semesters: Dict[str, int]
    confirm_degree: bool = False


class AddCourseRequest(BaseModel):
    department: str
    degree: str
    version_key: str = Field(default="2025", max_length=60)
    semester_str: str
    code: str = Field(..., min_length=2, max_length=30)
    title: str = Field(..., min_length=2, max_length=150)
    credits: str = Field(default="3+0", max_length=20)
    room_type: str = Field(default="Lecture", max_length=40)
    level: str = Field(default="UG/MS", max_length=20)
    sections_override: int = Field(default=0, ge=0, le=20)
    include_lab: bool = Field(default=False)
    lab_room_type: str = Field(default='Computer Lab', max_length=40)


class RemoveCourseRequest(BaseModel):
    department: str
    degree: str
    version_key: str = Field(default="2025", max_length=60)
    semester_str: str
    course_code: str


class CloneVersionRequest(BaseModel):
    department: str
    degree: str
    version_name: str = Field(..., min_length=2, max_length=80)
    apply_to_batch: str = Field(default="New Intake (Sem 1-2)", max_length=80)


class RestoreVersionRequest(BaseModel):
    department: str
    degree: str
    version_name: str


class ImportHecCurriculumRequest(BaseModel):
    department: str
    degree: str
    version_name: Optional[str] = None
    semesters: Dict[str, List[Dict[str, Any]]]


class GenerateExamRequest(BaseModel):
    semester: str = Field(default="Fall", pattern="^(Fall|Spring|Summer)$")
    exam_type: str = Field(default="Midterm", pattern="^(Midterm|Final)$")
    num_days: int = Field(default=10, ge=5, le=20)
    max_per_day: int = Field(default=2, ge=1, le=2)
    start_date: Optional[str] = None
    seed: int = Field(default=42, ge=0, le=999999)


class AddRoomRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=50)
    room_type: str = Field(..., pattern="^(Lecture|Computer Lab|Science/Health Lab|Studio)$")
    capacity: int = Field(default=50, ge=10, le=500)


class AddFacultyRequest(BaseModel):
    department: str
    teacher_name: str = Field(..., min_length=2, max_length=100)
    faculty_type: str = Field(default="Permanent", pattern="^(Permanent|Visiting)$")
    email: str = Field(default="", max_length=120)


class AddHolidayRequest(BaseModel):
    date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    name: str = Field(..., min_length=2, max_length=100)
    category: str = Field(default="National Holiday", max_length=40)


class CalendarConfigUpdateRequest(BaseModel):
    semester: str = Field(default="Fall", pattern="^(Fall|Spring|Summer)$")
    auto_cascade_from: Optional[str] = None
    config: Optional[Dict[str, Any]] = None


class MakeupBookingRequest(BaseModel):
    semester: str = Field(default="Fall", pattern="^(Fall|Spring|Summer)$")
    week: str
    date: str
    day: str
    time: str
    room: str
    department: str
    course_section: str
    teacher: str
    reason: str = "Makeup Class"


class PublishActionRequest(BaseModel):
    semester: str = Field(default="Fall", pattern="^(Fall|Spring|Summer)$")
    target: str = Field(..., pattern="^(timetable|midterm|final|calendar)$")
    publish: bool = True


class AnnouncementUpdateRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=120)
    body: str = Field(..., min_length=5, max_length=1000)


class SubmitChangeRequestBody(BaseModel):
    req_type: str = Field(..., min_length=3, max_length=60)
    department: str
    semester: str = Field(default="Fall", pattern="^(Fall|Spring|Summer)$")
    target: str = Field(..., min_length=2, max_length=120)
    requested_change: str = Field(..., min_length=2, max_length=200)
    reason: str = Field(..., min_length=3, max_length=240)
    session_index: Optional[int] = None
    course_code: Optional[str] = None
    section: Optional[str] = None
    student_group: Optional[str] = None
    desired_day: Optional[int] = Field(default=None, ge=0, le=4)
    desired_block: Optional[int] = Field(default=None, ge=1, le=7)
    desired_teacher: Optional[str] = None


class ApplyChangeRequestBody(BaseModel):
    session_index: Optional[int] = None
    new_day: Optional[int] = Field(default=None, ge=0, le=4)
    new_start_block: Optional[int] = Field(default=None, ge=1, le=7)
    new_room: Optional[str] = None
    new_teacher: Optional[str] = None
    allow_fifth_course: bool = Field(default=False)
    admin_note: str = Field(default="Approved and applied to schedule", max_length=200)


class UpdateChangeRequestBody(BaseModel):
    status: str = Field(..., pattern="^(Approved|Rejected|Pending)$")
    admin_note: str = Field(default="", max_length=200)


class BulkSectionFillRequest(BaseModel):
    semester: str = Field(default="Fall", pattern="^(Fall|Spring|Summer)$")
    scope: str = Field(default="department", pattern="^(department|degree|all)$")
    department: str = Field(default="All")
    degree: Optional[str] = None
    version_key: str = Field(default="2025", max_length=60)
    sections: int = Field(default=2, ge=0, le=15)
    mode: str = Field(default="all", pattern="^(odd_even|all|sem_1_4|sem_5_8)$")
    confirm: bool = Field(default=True)


class AdjustSemesterSectionRequest(BaseModel):
    semester: str = Field(default="Fall", pattern="^(Fall|Spring|Summer)$")
    department: str
    degree: str
    version_key: str = Field(default="2025", max_length=60)
    semester_str: str
    action: str = Field(..., pattern="^(add|remove|clear|set)$")
    count: Optional[int] = Field(default=None, ge=0, le=15)


class AddScheduleSessionRequest(BaseModel):
    semester: str = Field(default="Fall", pattern="^(Fall|Spring|Summer)$")
    department: str
    degree: str
    curriculum_year: str = Field(default="2025 Curriculum", max_length=60)
    semester_num: str = Field(default="Semester 1")
    course_code: str = Field(..., min_length=2, max_length=30)
    course_title: str = Field(..., min_length=2, max_length=150)
    section: str = Field(..., min_length=1, max_length=60)
    room_type: str = Field(default="Lecture", pattern="^(Lecture|Computer Lab|Science/Health Lab|Studio)$")
    level: str = Field(default="UG/MS", pattern="^(UG/MS|PhD)$")
    teacher: str = Field(default="TBD", max_length=100)


class CourseSectionOverrideRequest(BaseModel):
    department: str
    degree: str
    version_key: str = Field(default="2025", max_length=60)
    semester_str: str
    course_code: str
    course_index: Optional[int] = None
    sections_override: int = Field(..., ge=-1, le=15)


class ApplyVersionSemestersRequest(BaseModel):
    department: str
    degree: str
    version_name: str
    semesters: List[str] = Field(..., min_length=1)


class UpdateCourseRequest(BaseModel):
    department: str
    degree: str
    version_key: str = Field(default="2025", max_length=60)
    semester_str: str
    course_index: Optional[int] = None
    old_code: str = Field(..., min_length=1, max_length=30)
    new_code: str = Field(..., min_length=2, max_length=30)
    new_title: str = Field(..., min_length=2, max_length=150)
    new_credits: str = Field(default="3+0", max_length=20)
    new_room_type: str = Field(default="Lecture", max_length=40)
    new_level: str = Field(default="UG/MS", max_length=20)
