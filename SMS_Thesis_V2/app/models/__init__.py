"""Stage 2 registry. Importing models never creates tables or connects."""

from app.models.academic import (
    AcademicYear,
    Classroom,
    Curriculum,
    CurriculumSubject,
    GradeLevel,
    SchoolSetting,
    Subject,
    Term,
)
from app.models.audit import AuditLog
from app.models.enrollment import ClassSection, Enrollment, TeachingAssignment
from app.models.grading import GradingPolicy, PolicySubject
from app.models.imports import ImportJob
from app.models.operations import (
    Assessment,
    AttendanceRecord,
    AttendanceSession,
    Gradebook,
    StudentScore,
)
from app.models.profiles import (
    GuardianLink,
    GuardianProfile,
    StudentProfile,
    TeacherProfile,
)
from app.models.publication import (
    CorrectionRequest,
    ResultPublication,
    TermResult,
    TermResultSubject,
)
from app.models.scheduling import TimetableSlot
from app.models.short_courses import CourseProgram
from app.models.user import (
    ActivationToken,
    AdminAction,
    AuthSession,
    AuthThrottle,
    User,
)

__all__ = [
    "AcademicYear",
    "ActivationToken",
    "AdminAction",
    "Assessment",
    "AttendanceRecord",
    "AttendanceSession",
    "AuditLog",
    "AuthSession",
    "AuthThrottle",
    "ClassSection",
    "Classroom",
    "CorrectionRequest",
    "CourseProgram",
    "Curriculum",
    "CurriculumSubject",
    "Enrollment",
    "GradeLevel",
    "Gradebook",
    "GradingPolicy",
    "GuardianLink",
    "GuardianProfile",
    "ImportJob",
    "PolicySubject",
    "ResultPublication",
    "SchoolSetting",
    "StudentProfile",
    "StudentScore",
    "Subject",
    "TeacherProfile",
    "TeachingAssignment",
    "Term",
    "TermResult",
    "TermResultSubject",
    "TimetableSlot",
    "User",
]
