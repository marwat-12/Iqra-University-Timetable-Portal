"""
seed_demo.py — One-command demo seed for the Iqra Timetable Portal.

On a fresh checkout / fresh deploy (empty section plan, nothing published)
this prepares a ready-to-show Fall demo using only the portal's own
endpoints logic:

  1. Bulk-fills 1 section for odd semesters across all 40 degrees
     (2025 curriculum) and confirms every department.
  2. Generates the whole-university timetable with Auto mode
     (Greedy Best-First + repair + Hill Climbing) and auto-assigns teachers.
  3. Generates Midterm + Final exam date sheets and the academic calendar.
  4. Publishes timetable, exams and calendar to the student portal.

It is idempotent: if a Fall timetable is already generated and published,
it does nothing, so it is safe to run on every deploy/start.

Usage:
    cd backend && python seed_demo.py
"""

import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
os.chdir(BACKEND_DIR)
sys.path.insert(0, str(BACKEND_DIR))
sys.path.insert(0, str(BACKEND_DIR / "core"))

from app.config import CATALOG_PATH  # noqa: E402  (sets up core path + dirs)
from app.routers.admin import publish_action, save_announcement  # noqa: E402
from app.routers.campus import build_calendar_pdf  # noqa: E402
from app.routers.curriculum import bulk_section_fill  # noqa: E402
from app.routers.exams import generate_exams  # noqa: E402
from app.routers.timetable import generate_timetable  # noqa: E402
from app.schemas import (  # noqa: E402
    AnnouncementUpdateRequest,
    BulkSectionFillRequest,
    GenerateExamRequest,
    GenerateTimetableRequest,
    PublishActionRequest,
)
from data_loader import get_degree_versions_map, load_catalog, load_section_plan  # noqa: E402
from publish_manager import load_publish_state  # noqa: E402

ADMIN = {
    "username": "admin",
    "full_name": "Registrar / System Admin",
    "role": "Admin",
    "department": "All",
}
SEMESTER = "Fall"


def _plan_is_empty() -> bool:
    catalog = load_catalog(CATALOG_PATH)
    versions = get_degree_versions_map(catalog)
    plan = load_section_plan(SEMESTER, catalog, versions)

    def total(node) -> int:
        if isinstance(node, dict):
            return sum(total(v) for v in node.values())
        return int(node or 0)

    return total(plan) == 0


def _already_published() -> bool:
    state = load_publish_state()
    term = state.get("terms", {}).get(SEMESTER, {})
    return bool(term.get("timetable_published")) and os.path.exists(
        f"output/{SEMESTER}_Complete_University_Timetable.xlsx"
    )


def main() -> int:
    if _already_published() and not _plan_is_empty():
        print("[seed] Fall demo already generated and published — nothing to do.")
        return 0

    if _plan_is_empty():
        result = bulk_section_fill(
            BulkSectionFillRequest(
                semester=SEMESTER,
                scope="all",
                department="All",
                version_key="2025",
                sections=1,
                mode="odd_even",
                confirm=True,
            ),
            user=ADMIN,
        )
        print(f"[seed] {result['message']}")

    result = generate_timetable(
        GenerateTimetableRequest(
            semester=SEMESTER,
            scope="All",
            algorithm="auto",
            hc_iter=1200,
            seed=42,
            auto_assign_teachers=True,
        ),
        user=ADMIN,
    )
    stats = result["stats"]
    print(
        f"[seed] Timetable: {stats['scheduled']}/{stats['total']} sessions, "
        f"{stats['verified_clashes']} verified clashes, "
        f"comfort cost {stats['comfort_cost']}, "
        f"{stats.get('assigned_now', 0)} courses teacher-assigned."
    )

    for exam_type in ("Midterm", "Final"):
        result = generate_exams(
            GenerateExamRequest(
                semester=SEMESTER, exam_type=exam_type, num_days=10, max_per_day=2, seed=42
            ),
            user=ADMIN,
        )
        estats = result["stats"]
        print(
            f"[seed] {exam_type} exams: {estats['total_exams']} papers, "
            f"{estats['clashes']} clashes, {estats['days_used']} days."
        )

    build_calendar_pdf(semester=SEMESTER, user=ADMIN)
    print("[seed] Academic calendar PDF generated.")

    for target in ("timetable", "midterm", "final", "calendar"):
        publish_action(
            PublishActionRequest(semester=SEMESTER, target=target, publish=True),
            user=ADMIN,
        )
        print(f"[seed] Published {target} to the student portal.")

    save_announcement(
        AnnouncementUpdateRequest(
            title="Fall Semester Timetable Published",
            body=(
                "The Fall semester class timetable, midterm and final examination "
                "date sheets, and the academic calendar are now published. Students "
                "can view daily classes, degree schedules and download the official "
                "files from this portal."
            ),
        ),
        user=ADMIN,
    )
    print("[seed] Demo seed complete.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
