from collections import defaultdict
from typing import Dict, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.config import EXCEL_PATH
from app.jwt_auth import enforce_dept_scope, require_admin, require_staff
from app.schemas import AddFacultyRequest, SwapTeacherRequest
from app.utils import (
    build_rooms_map_with_overflow,
    count_teacher_courses_map,
    find_free_teachers,
    load_active_assignments_if_generated,
)
from constraints import check_hard_clashes
from data_loader import (
    add_faculty_to_workbook,
    load_calendar_config,
    load_data,
    load_faculty_details,
    load_makeup_bookings,
)
from exporter import export_timetable_excel
from models import DAYS
from teacher_assigner import (
    MAX_COURSES_ADMIN_OVERRIDE,
    MAX_COURSES_DEFAULT,
    assign_teachers,
)

router = APIRouter(prefix="/api/teachers", tags=["Teacher Assignment"])


@router.get("/assignments")
def list_teacher_assignments(
    semester: str = Query(default="Fall", pattern="^(Fall|Spring|Summer)$"),
    department: Optional[str] = Query(default=None),
    user: Dict = Depends(require_staff),
):
    assigns, meta = load_active_assignments_if_generated(semester)
    if assigns is None:
        return {
            "generated": False,
            "semester": semester,
            "courses": [],
            "teacher_loads": [],
            "max_courses_default": MAX_COURSES_DEFAULT,
            "max_courses_admin": MAX_COURSES_ADMIN_OVERRIDE,
        }

    # Global course counts per teacher across ALL departments (so max-4 cap is university-wide!)
    global_course_counts = count_teacher_courses_map(assigns)
    fac_details = {f["teacher"]: f for f in load_faculty_details(EXCEL_PATH)}

    eff_dept = user["department"] if user["role"] != "Admin" else department
    by_course = defaultdict(list)
    for a in assigns:
        if eff_dept and eff_dept != "All" and a.session.department != eff_dept:
            continue
        by_course[(a.session.course_code, a.session.course_name, a.session.section, a.session.student_group)].append(a)

    courses = []
    teacher_blocks = defaultdict(int)
    teacher_visible_courses = defaultdict(int)
    for (code, _cname, sec, grp), items in sorted(by_course.items()):
        a0 = items[0]
        slots = [f"{DAYS[x.day][:3]} {x.time_label} ({x.room})" for x in items]
        tname = a0.teacher or "TBD"
        teacher_blocks[tname] += sum(x.session.blocks_needed for x in items)
        teacher_visible_courses[tname] += 1
        courses.append({
            "course_code": code,
            "course": a0.session.course_name,
            "department": a0.session.department,
            "degree": a0.session.degree,
            "curriculum_year": a0.session.curriculum_year or "Standard Curriculum",
            "semester_num": a0.session.semester_num,
            "section": sec,
            "student_group": grp,
            "teacher": tname,
            "faculty_type": "Pending" if tname == "TBD" else fac_details.get(tname, {}).get("faculty_type", "Permanent"),
            "teacher_total_courses": 0 if tname == "TBD" else global_course_counts.get(tname, 1),
            "slots": " | ".join(slots),
            "sessions_count": len(items),
        })

    def _sem_key(v: str) -> int:
        d = "".join(ch for ch in str(v) if ch.isdigit())
        return int(d) if d else 999

    filters = {
        "departments": sorted({c["department"] for c in courses}),
        "degrees": sorted({c["degree"] for c in courses}),
        "curricula": sorted({c["curriculum_year"] for c in courses if c.get("curriculum_year")}),
        "semesters": sorted({c["semester_num"] for c in courses}, key=_sem_key),
        "sections": sorted({c["section"] for c in courses}),
        "teachers": sorted({c["teacher"] for c in courses}),
    }

    loads = [
        {
            "teacher": t,
            "faculty_type": "Pending" if t == "TBD" else fac_details.get(t, {}).get("faculty_type", "Permanent"),
            "courses_count": teacher_visible_courses[t] if t == "TBD" else global_course_counts.get(t, teacher_visible_courses[t]),
            "weekly_blocks": b,
            "at_cap": t != "TBD" and global_course_counts.get(t, 0) >= MAX_COURSES_DEFAULT,
        }
        for t, b in sorted(teacher_blocks.items(), key=lambda x: (-teacher_visible_courses[x[0]], -x[1]))
    ]

    return {
        "generated": True,
        "semester": semester,
        "meta": meta,
        "max_courses_default": MAX_COURSES_DEFAULT,
        "max_courses_admin": MAX_COURSES_ADMIN_OVERRIDE,
        "total_courses": len(courses),
        "unique_teachers": len(teacher_blocks),
        "filters": filters,
        "courses": courses,
        "teacher_loads": loads,
    }


@router.post("/auto-assign")
def auto_assign_all_teachers(
    semester: str = Query(default="Fall", pattern="^(Fall|Spring|Summer)$"),
    user: Dict = Depends(require_admin),
):
    assigns, meta = load_active_assignments_if_generated(semester)
    if assigns is None or meta is None:
        raise HTTPException(status_code=404, detail="Generate a timetable first before assigning teachers.")
    rooms, _, faculty = load_data(EXCEL_PATH, semester=semester)
    assigns, stats = assign_teachers(assigns, faculty, max_courses_per_teacher=MAX_COURSES_DEFAULT)
    cal_cfg = load_calendar_config(semester)
    makeups = load_makeup_bookings(semester)
    export_timetable_excel(assigns, meta["file"], semester=semester, cal_cfg=cal_cfg, rooms=rooms, makeup_bookings=makeups)
    return {"ok": True, "stats": stats}


@router.get("/candidates")
def get_free_teacher_candidates(
    semester: str = Query(default="Fall", pattern="^(Fall|Spring|Summer)$"),
    course_code: str = Query(...),
    section: str = Query(...),
    student_group: str = Query(...),
    department: str = Query(...),
    course_name: Optional[str] = Query(default=None),
    user: Dict = Depends(require_staff),
):
    enforce_dept_scope(user, department)
    assigns, _ = load_active_assignments_if_generated(semester)
    if assigns is None:
        raise HTTPException(status_code=404, detail="No active timetable generated.")

    fac_rows = load_faculty_details(EXCEL_PATH)
    fac_meta = {f["teacher"]: f for f in fac_rows}
    dept_pool = [f["teacher"] for f in fac_rows if f["department"] == department]
    other_pool = [f["teacher"] for f in fac_rows if f["department"] != department]
    pool = list(dict.fromkeys(dept_pool + other_pool))

    free_names = find_free_teachers(assigns, course_code, section, student_group, pool, course_name=course_name or '')
    course_counts = count_teacher_courses_map(assigns)
    is_admin = user["role"] == "Admin"

    # Identify currently assigned teacher on this exact course (so re-selecting them doesn't double-count)
    cur_teacher = ""
    for a in assigns:
        if (
            a.session.course_code == course_code
            and a.session.section == section
            and a.session.student_group == student_group
            and (not course_name or a.session.course_name == course_name)
        ):
            cur_teacher = a.teacher or ""
            break

    detailed = []
    for t in free_names:
        cur_c = course_counts.get(t, 0)
        eff_c = cur_c - 1 if t == cur_teacher else cur_c
        meta = fac_meta.get(t, {})
        in_dept = meta.get("department") == department
        req_override = eff_c == MAX_COURSES_DEFAULT
        blocked = (eff_c >= MAX_COURSES_ADMIN_OVERRIDE) or (eff_c >= MAX_COURSES_DEFAULT and not is_admin)
        detailed.append({
            "name": t,
            "department": meta.get("department", department),
            "faculty_type": meta.get("faculty_type", "Permanent"),
            "in_department": in_dept,
            "current_courses": cur_c,
            "requires_admin_override": req_override,
            "blocked": blocked,
        })

    # Sort: same department first, eligible (<4) before cap-reached, least loaded first
    detailed.sort(key=lambda x: (1 if x["blocked"] else 0, 0 if x["in_department"] else 1, x["current_courses"], x["name"]))
    return {
        "max_courses_default": MAX_COURSES_DEFAULT,
        "max_courses_admin": MAX_COURSES_ADMIN_OVERRIDE,
        "is_admin": is_admin,
        "free_teachers": [d["name"] for d in detailed if not d["blocked"]],
        "candidates": detailed,
    }


@router.post("/swap")
def swap_teacher(body: SwapTeacherRequest, user: Dict = Depends(require_staff)):
    assigns, meta = load_active_assignments_if_generated(body.semester)
    if assigns is None or meta is None:
        raise HTTPException(status_code=404, detail="No active timetable generated.")

    matched = [
        a for a in assigns
        if a.session.course_code == body.course_code
        and a.session.section == body.section
        and a.session.student_group == body.student_group
        and (not body.course_name or a.session.course_name == body.course_name)
    ]
    if not matched:
        raise HTTPException(status_code=404, detail="Course section not found in active schedule.")

    enforce_dept_scope(user, matched[0].session.department)
    new_t = body.new_teacher.strip()

    # Enforce strict Max 4 Courses per Teacher policy (Admin may explicitly override to 5)
    if new_t and new_t != "TBD":
        counts = count_teacher_courses_map(assigns)
        already_assigned_here = matched[0].teacher == new_t
        projected_load = counts.get(new_t, 0) + (0 if already_assigned_here else 1)

        if projected_load > MAX_COURSES_ADMIN_OVERRIDE:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"{new_t} already has {counts.get(new_t, 0)} courses. Absolute campus maximum is {MAX_COURSES_ADMIN_OVERRIDE} courses.",
            )
        if projected_load > MAX_COURSES_DEFAULT:
            if user["role"] != "Admin":
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Load Limit Reached: {new_t} already has {MAX_COURSES_DEFAULT} courses (maximum allowed). Only Admin can approve a 5th course override, or add a Visiting Faculty member.",
                )
            if not body.allow_fifth_course:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"{new_t} already has {MAX_COURSES_DEFAULT} courses. Enable 'Admin Override (Allow 5th Course)' to assign a 5th course.",
                )

    old_teachers = [a.teacher for a in matched]
    for a in matched:
        a.teacher = new_t

    rooms, _, _ = load_data(EXCEL_PATH, semester=body.semester)
    rooms_map = build_rooms_map_with_overflow(rooms, assigns)
    clashes, msgs = check_hard_clashes(assigns, rooms_map)
    if clashes > 0:
        for a, old_t in zip(matched, old_teachers):
            a.teacher = old_t
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Teacher schedule clash: {msgs[0] if msgs else 'Slot conflict'}",
        )

    cal_cfg = load_calendar_config(body.semester)
    makeups = load_makeup_bookings(body.semester)
    export_timetable_excel(assigns, meta["file"], semester=body.semester, cal_cfg=cal_cfg, rooms=rooms, makeup_bookings=makeups)
    return {"ok": True, "message": f"Assigned {new_t} to {body.course_code} ({body.section}) cleanly with 0 clashes."}


@router.post("/unassign")
def unassign_teacher(body: SwapTeacherRequest, user: Dict = Depends(require_staff)):
    assigns, meta = load_active_assignments_if_generated(body.semester)
    if assigns is None or meta is None:
        raise HTTPException(status_code=404, detail="No active timetable generated.")
    matched = [
        a for a in assigns
        if a.session.course_code == body.course_code
        and a.session.section == body.section
        and a.session.student_group == body.student_group
        and (not body.course_name or a.session.course_name == body.course_name)
    ]
    if not matched:
        raise HTTPException(status_code=404, detail="Course section not found in active schedule.")
    enforce_dept_scope(user, matched[0].session.department)
    for a in matched:
        a.teacher = "TBD"
    rooms, _, _ = load_data(EXCEL_PATH, semester=body.semester)
    cal_cfg = load_calendar_config(body.semester)
    makeups = load_makeup_bookings(body.semester)
    export_timetable_excel(assigns, meta["file"], semester=body.semester, cal_cfg=cal_cfg, rooms=rooms, makeup_bookings=makeups)
    return {"ok": True, "message": f"Removed teacher from {body.course_code} ({body.section}) — set to TBD."}


@router.post("/visiting")
def add_visiting_faculty(body: AddFacultyRequest, user: Dict = Depends(require_staff)):
    """Adds a Visiting (or Permanent) Faculty member directly from the Teachers workspace."""
    enforce_dept_scope(user, body.department)
    ok = add_faculty_to_workbook(
        EXCEL_PATH,
        body.department,
        body.teacher_name,
        faculty_type=body.faculty_type,
        email=body.email,
    )
    if not ok:
        raise HTTPException(status_code=400, detail=f"'{body.teacher_name}' already exists in {body.department}.")
    return {
        "ok": True,
        "message": f"Added {body.faculty_type} Faculty '{body.teacher_name}' to {body.department}. Now available for course assignment.",
    }
