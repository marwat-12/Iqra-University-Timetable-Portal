import os
from typing import Dict, Optional
import numpy as np
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse

from app.config import APPROVED_ALGORITHMS, CATALOG_PATH, EXCEL_PATH
from app.jwt_auth import enforce_dept_scope, require_admin, require_staff
from app.schemas import AddScheduleSessionRequest, GenerateTimetableRequest, MoveSessionRequest
from app.utils import (
    assignments_to_records_and_events,
    find_clash_free_moves,
    get_week_monday,
    load_active_assignments_if_generated,
)
from algorithms import (
    solve_auto,
    solve_dfs_backtracking,
    solve_genetic_algorithm,
    solve_greedy_best_first,
    solve_hill_climbing,
)
from clash_checker import verify_excel_timetable_detailed
from constraints import check_hard_clashes, compute_soft_cost
from data_loader import (
    build_sessions_from_plan,
    get_degree_versions_map,
    clear_active_schedule_meta,
    load_calendar_config,
    load_catalog,
    load_data,
    load_makeup_bookings,
    load_section_plan,
    set_active_schedule_meta,
)
from exporter import export_all_departments_zip, export_department_excel, export_timetable_excel
from teacher_assigner import assign_teachers

router = APIRouter(prefix="/api/timetable", tags=["Timetable & AI Engine"])



@router.get("/capacity-check")
def check_capacity(
    semester: str = Query(default="Fall", pattern="^(Fall|Spring|Summer)$"),
    scope: str = Query(default="All"),
    user: Dict = Depends(require_staff),
):
    """Computes live physical room capacity vs demand for the selected semester & scope."""
    from collections import Counter

    eff_scope = user["department"] if user["role"] != "Admin" else scope
    rooms, _, _ = load_data(EXCEL_PATH, semester=semester)
    catalog = load_catalog(CATALOG_PATH)
    versions = get_degree_versions_map(catalog)
    plan = load_section_plan(semester, catalog, versions)
    sessions = build_sessions_from_plan(catalog, plan, dept_filter=eff_scope, versions_data=versions)

    phys_counts = Counter(r.room_type for r in rooms)
    need_blocks = Counter()
    for s in sessions:
        if s.level != "PhD":
            need_blocks[s.room_type] += s.blocks_needed

    breakdown = []
    exceeds = False
    for rt in ("Lecture", "Computer Lab", "Science/Health Lab", "Studio"):
        cap = phys_counts[rt] * 30
        req = need_blocks[rt]
        ov = req > cap
        if ov:
            exceeds = True
        breakdown.append({
            "room_type": rt,
            "physical_rooms": phys_counts[rt],
            "max_weekly_slots": cap,
            "needed_slots": req,
            "overflow": ov,
        })

    # Lecture classes may also sit in a free Computer Lab / Science-Health Lab
    # at that time (real rooms only, never fake rooms), so lecture demand can
    # use those labs' spare slots after lab demand is placed.
    free_lab_slots = max(0, phys_counts["Computer Lab"] * 30 - need_blocks["Computer Lab"]) + max(0, phys_counts["Science/Health Lab"] * 30 - need_blocks["Science/Health Lab"])
    lecture_effective_max = phys_counts["Lecture"] * 30 + free_lab_slots
    exceeds = need_blocks["Lecture"] > lecture_effective_max or need_blocks["Computer Lab"] > phys_counts["Computer Lab"] * 30 or need_blocks["Science/Health Lab"] > phys_counts["Science/Health Lab"] * 30 or need_blocks["Studio"] > phys_counts["Studio"] * 30
    return {
        "semester": semester,
        "scope": eff_scope,
        "total_sessions": len(sessions),
        "exceeds_physical_capacity": exceeds,
        "lecture_effective_max_slots": lecture_effective_max,
        "free_lab_slots_for_lectures": free_lab_slots,
        "breakdown": breakdown,
    }


@router.get("/algorithms")
def list_approved_algorithms(user: Dict = Depends(require_staff)):
    return {
        "course_policy": "CMC 381L (Introduction to Artificial Intelligence Lab) — Approved Solvers Only",
        "algorithms": [{"id": k, "label": v} for k, v in APPROVED_ALGORITHMS.items()],
    }


@router.post("/generate")
def generate_timetable(body: GenerateTimetableRequest, user: Dict = Depends(require_admin)):
    algo_id = body.algorithm.strip().lower()
    if algo_id not in APPROVED_ALGORITHMS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Algorithm '{body.algorithm}' is NOT permitted under CMC 381L policy. "
                f"Approved algorithms: {', '.join(APPROVED_ALGORITHMS.keys())}."
            ),
        )

    scope = body.scope
    if user["role"] != "Admin":
        scope = user["department"]
        enforce_dept_scope(user, scope)

    rooms, _, faculty = load_data(EXCEL_PATH, semester=body.semester)
    catalog = load_catalog(CATALOG_PATH)
    versions = get_degree_versions_map(catalog)
    plan = load_section_plan(body.semester, catalog, versions)
    sessions = build_sessions_from_plan(catalog, plan, dept_filter=scope, versions_data=versions)

    if not sessions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"No sections created yet for {body.semester} ({scope}). Please go to Departments & Degrees and add sections first.",
        )

    # STRICT POLICY: Use ONLY real physical H-9 Campus rooms from iqra_university_data.xlsx (never invent fake rooms!)

    history = []
    if algo_id == "auto":
        assigns, stats, history = solve_auto(sessions, rooms, hc_iter=body.hc_iter, seed=body.seed)
    elif algo_id == "greedy":
        assigns, stats = solve_greedy_best_first(sessions, rooms, seed=body.seed)
    elif algo_id == "dfs":
        assigns, stats = solve_dfs_backtracking(sessions, rooms, max_nodes=60000, seed=body.seed)
    elif algo_id == "hill_climbing":
        g_assigns, _ = solve_greedy_best_first(sessions, rooms, seed=body.seed)
        assigns, stats, history = solve_hill_climbing(g_assigns, rooms, max_iter=body.hc_iter, seed=body.seed)
    else:
        if len(sessions) > 180:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Genetic Algorithm (Week 9) is reserved for small jobs (<= 180 sessions; current scope has {len(sessions)}).",
            )
        assigns, stats, history = solve_genetic_algorithm(sessions, rooms, pop_size=26, generations=60, seed=body.seed)

    t_stats = {}
    if body.auto_assign_teachers and assigns:
        assigns, t_stats = assign_teachers(assigns, faculty)

    rooms_map = {r.name: r for r in rooms}
    hard_clashes, clash_msgs = check_hard_clashes(assigns, rooms_map)
    soft_cost = compute_soft_cost(assigns)

    cal_cfg = load_calendar_config(body.semester)
    makeups = load_makeup_bookings(body.semester)
    out_file = f"output/{body.semester}_Complete_University_Timetable.xlsx"
    stats.update(t_stats)
    stats["verified_clashes"] = hard_clashes
    stats["comfort_cost"] = soft_cost

    export_timetable_excel(assigns, out_file, semester=body.semester, stats=stats, cal_cfg=cal_cfg, rooms=rooms, makeup_bookings=makeups, fast=len(sessions) > 3000)
    set_active_schedule_meta(body.semester, out_file, scope=scope, stats=stats)

    day_counts = np.zeros(5, dtype=int)
    for a in assigns:
        if 0 <= a.day < 5:
            day_counts[a.day] += 1

    records, events = assignments_to_records_and_events(assigns, semester=body.semester, week_num=1)
    return {
        "ok": True,
        "semester": body.semester,
        "scope": scope,
        "stats": stats,
        "clash_messages": clash_msgs[:10],
        "convergence_history": history[:80],
        "daily_load": day_counts.tolist(),
        "avg_daily_load": float(np.mean(day_counts)),
        "total_classes": len(records),
        "week_monday": get_week_monday(body.semester, 1).isoformat(),
        "records": records,
        "events": events,
    }


@router.get("/active")
def get_active_timetable(
    semester: str = Query(default="Fall", pattern="^(Fall|Spring|Summer)$"),
    department: Optional[str] = Query(default=None),
    degree: Optional[str] = Query(default=None),
    curriculum_year: Optional[str] = Query(default=None),
    semester_num: Optional[str] = Query(default=None),
    section: Optional[str] = Query(default=None),
    teacher: Optional[str] = Query(default=None),
    room: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    week_num: int = Query(default=1, ge=1, le=18),
    user: Dict = Depends(require_staff),
):
    assigns, meta = load_active_assignments_if_generated(semester)
    if assigns is None:
        return {"generated": False, "semester": semester, "meta": None, "records": [], "events": [], "filters": {}}

    eff_dept = user["department"] if user["role"] != "Admin" else department
    all_records, all_events = assignments_to_records_and_events(assigns, semester=semester, week_num=week_num)
    filters = {
        "departments": sorted({r["department"] for r in all_records}),
        "degrees": sorted({r["degree"] for r in all_records if not eff_dept or eff_dept == "All" or r["department"] == eff_dept}),
        "curricula": sorted({r["curriculum_year"] for r in all_records if r.get("curriculum_year")}),
        "semesters": sorted({r["semester_num"] for r in all_records}, key=lambda x: int("".join(ch for ch in str(x) if ch.isdigit()) or 999)),
        "sections": sorted({r["section"] for r in all_records}),
        "teachers": sorted({r["teacher"] for r in all_records}),
        "rooms": sorted({r["room"] for r in all_records}),
    }

    filtered_records, filtered_events = [], []
    q = (search or "").strip().lower()
    for rec, ev in zip(all_records, all_events):
        if eff_dept and eff_dept != "All" and rec["department"] != eff_dept:
            continue
        if degree and degree != "All" and rec["degree"] != degree:
            continue
        if curriculum_year and curriculum_year != "All" and rec.get("curriculum_year") != curriculum_year:
            continue
        if semester_num and semester_num != "All" and rec["semester_num"] != semester_num:
            continue
        if section and section != "All" and rec["section"] != section:
            continue
        if teacher and teacher != "All" and rec["teacher"] != teacher:
            continue
        if room and room != "All" and rec["room"] != room:
            continue
        if q:
            hay = f"{rec['course_code']} {rec['course']} {rec['section']} {rec['room']} {rec['teacher']} {rec['degree']}".lower()
            if q not in hay:
                continue
        filtered_records.append(rec)
        filtered_events.append(ev)

    return {
        "generated": True,
        "semester": semester,
        "meta": meta,
        "week_num": week_num,
        "week_monday": get_week_monday(semester, week_num).isoformat(),
        "total_all": len(all_records),
        "total_filtered": len(filtered_records),
        "filters": filters,
        "records": filtered_records,
        "events": filtered_events,
    }


@router.delete("/active")
def clear_active_timetable(
    semester: str = Query(default="Fall", pattern="^(Fall|Spring|Summer)$"),
    user: Dict = Depends(require_staff),
):
    if user["role"] != "Admin":
        raise HTTPException(status_code=403, detail="Only Admin can clear the active university timetable.")
    clear_active_schedule_meta(semester)
    return {"ok": True, "message": f"Cleared active schedule state for {semester}."}


@router.get("/free-moves")
def get_free_moves(
    semester: str = Query(default="Fall", pattern="^(Fall|Spring|Summer)$"),
    session_index: int = Query(..., ge=0),
    user: Dict = Depends(require_staff),
):
    assigns, _ = load_active_assignments_if_generated(semester)
    if assigns is None:
        raise HTTPException(status_code=404, detail="No active timetable generated for this semester.")
    if session_index >= len(assigns):
        raise HTTPException(status_code=400, detail="Invalid session index.")
    target = assigns[session_index]
    enforce_dept_scope(user, target.session.department)
    rooms, _, _ = load_data(EXCEL_PATH, semester=semester)
    return {"session_index": session_index, "course": target.session.course_name, "moves": find_clash_free_moves(assigns, session_index, rooms)}


@router.post("/move")
def move_session_slot(body: MoveSessionRequest, user: Dict = Depends(require_admin)):
    assigns, meta = load_active_assignments_if_generated(body.semester)
    if assigns is None or meta is None:
        raise HTTPException(status_code=404, detail="No active timetable generated for this semester.")
    if body.session_index >= len(assigns):
        raise HTTPException(status_code=400, detail="Invalid session index.")

    target = assigns[body.session_index]
    enforce_dept_scope(user, target.session.department)
    old_day, old_sb, old_room = target.day, target.start_block, target.room
    target.day, target.start_block, target.room = body.new_day, body.new_start_block, body.new_room

    rooms, _, _ = load_data(EXCEL_PATH, semester=body.semester)
    clashes, msgs = check_hard_clashes(assigns, {r.name: r for r in rooms})
    if clashes > 0:
        target.day, target.start_block, target.room = old_day, old_sb, old_room
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Move rejected ({clashes} clash): {msgs[0] if msgs else ''}")

    cal_cfg = load_calendar_config(body.semester)
    makeups = load_makeup_bookings(body.semester)
    export_timetable_excel(assigns, meta["file"], semester=body.semester, cal_cfg=cal_cfg, rooms=rooms, makeup_bookings=makeups)
    return {"ok": True, "message": f"Rescheduled {target.session.course_code} ({target.session.section}) cleanly with 0 clashes.", "comfort_cost": compute_soft_cost(assigns)}


@router.post("/verify")
def verify_timetable_clashes(
    semester: str = Query(default="Fall", pattern="^(Fall|Spring|Summer)$"),
    user: Dict = Depends(require_staff),
):
    _, meta = load_active_assignments_if_generated(semester)
    if meta is None or not os.path.exists(meta["file"]):
        raise HTTPException(status_code=404, detail="No generated timetable file to verify.")
    rooms, _, _ = load_data(EXCEL_PATH, semester=semester)
    report = verify_excel_timetable_detailed(meta["file"], rooms_map={r.name: r for r in rooms})
    return {
        "semester": semester,
        "file": meta["file"],
        "clashes": report["total_clashes"],
        "checked_classes": report["checked_classes"],
        "room_clashes": report["room_clashes"],
        "group_clashes": report["group_clashes"],
        "teacher_clashes": report["teacher_clashes"],
        "policy_violations": report["policy_violations"],
        "issues": report["issues"],
        "passed": report["passed"],
    }


@router.get("/export/university")
def export_university_xlsx(
    semester: str = Query(default="Fall", pattern="^(Fall|Spring|Summer)$"),
    user: Dict = Depends(require_staff),
):
    _, meta = load_active_assignments_if_generated(semester)
    if meta is None or not os.path.exists(meta["file"]):
        raise HTTPException(status_code=404, detail="Generate a timetable first before exporting.")
    return FileResponse(meta["file"], filename=f"Iqra_University_{semester}_Complete_Timetable.xlsx")


@router.get("/export/department")
def export_department_xlsx(
    semester: str = Query(default="Fall", pattern="^(Fall|Spring|Summer)$"),
    department: str = Query(...),
    user: Dict = Depends(require_staff),
):
    enforce_dept_scope(user, department)
    assigns, _ = load_active_assignments_if_generated(semester)
    if assigns is None:
        raise HTTPException(status_code=404, detail="Generate a timetable first before exporting.")
    rooms, _, _ = load_data(EXCEL_PATH, semester=semester)
    cal_cfg = load_calendar_config(semester)
    makeups = load_makeup_bookings(semester)
    out_path = f"output/{department.replace(' ', '_')}_{semester}_Manager_Timetable.xlsx"
    export_department_excel(assigns, department, out_path, semester=semester, cal_cfg=cal_cfg, rooms=rooms, makeup_bookings=makeups)
    return FileResponse(out_path, filename=os.path.basename(out_path))


@router.get("/export/all-departments-zip")
def export_all_depts_zip(
    semester: str = Query(default="Fall", pattern="^(Fall|Spring|Summer)$"),
    user: Dict = Depends(require_staff),
):
    if user["role"] != "Admin":
        raise HTTPException(status_code=403, detail="Only Admin can export all department sheets ZIP.")
    assigns, _ = load_active_assignments_if_generated(semester)
    if assigns is None:
        raise HTTPException(status_code=404, detail="Generate a timetable first before exporting.")
    rooms, _, _ = load_data(EXCEL_PATH, semester=semester)
    cal_cfg = load_calendar_config(semester)
    makeups = load_makeup_bookings(semester)
    out_zip = f"output/{semester}_All_Department_Manager_Sheets.zip"
    export_all_departments_zip(assigns, out_zip, semester=semester, cal_cfg=cal_cfg, rooms=rooms, makeup_bookings=makeups)
    return FileResponse(out_zip, media_type="application/zip", filename=os.path.basename(out_zip))


@router.delete("/session/{session_index}")
def delete_single_session(
    session_index: int,
    semester: str = Query(default="Fall", pattern="^(Fall|Spring|Summer)$"),
    user: Dict = Depends(require_admin),
):
    """Removes a single scheduled class row from the active timetable table."""
    assigns, meta = load_active_assignments_if_generated(semester)
    if assigns is None or meta is None:
        raise HTTPException(status_code=404, detail="No active timetable generated for this semester.")
    if session_index < 0 or session_index >= len(assigns):
        raise HTTPException(status_code=400, detail="Invalid session index.")
    target = assigns[session_index]
    enforce_dept_scope(user, target.session.department)
    removed = assigns.pop(session_index)
    rooms, _, _ = load_data(EXCEL_PATH, semester=semester)
    cal_cfg = load_calendar_config(semester)
    makeups = load_makeup_bookings(semester)
    export_timetable_excel(assigns, meta["file"], semester=semester, cal_cfg=cal_cfg, rooms=rooms, makeup_bookings=makeups)
    return {"ok": True, "message": f"Removed {removed.session.course_code} ({removed.session.section}) from {semester} schedule."}


@router.delete("/section")
def delete_section_from_schedule(
    semester: str = Query(default="Fall", pattern="^(Fall|Spring|Summer)$"),
    section: str = Query(...),
    department: Optional[str] = Query(default=None),
    user: Dict = Depends(require_admin),
):
    """Removes all sessions belonging to a section from the active timetable."""
    assigns, meta = load_active_assignments_if_generated(semester)
    if assigns is None or meta is None:
        raise HTTPException(status_code=404, detail="No active timetable generated for this semester.")
    matched = [a for a in assigns if a.session.section == section and (not department or a.session.department == department)]
    if not matched:
        raise HTTPException(status_code=404, detail=f"Section '{section}' not found in active schedule.")
    enforce_dept_scope(user, matched[0].session.department)
    remaining = [a for a in assigns if not (a.session.section == section and (not department or a.session.department == department))]
    rooms, _, _ = load_data(EXCEL_PATH, semester=semester)
    cal_cfg = load_calendar_config(semester)
    makeups = load_makeup_bookings(semester)
    export_timetable_excel(remaining, meta["file"], semester=semester, cal_cfg=cal_cfg, rooms=rooms, makeup_bookings=makeups)
    return {"ok": True, "removed_count": len(matched), "message": f"Removed section '{section}' ({len(matched)} sessions) from {semester} timetable."}


@router.post("/session/add")
def add_session_to_schedule(
    body: AddScheduleSessionRequest,
    user: Dict = Depends(require_admin),
):
    """Adds a new section/class into the active timetable at the first clash-free slot."""
    from models import Assignment, CourseSession, UG_BLOCKS, VALID_LAB_PAIRS

    enforce_dept_scope(user, body.department)
    assigns, meta = load_active_assignments_if_generated(body.semester)
    if assigns is None or meta is None:
        raise HTTPException(status_code=404, detail="Generate a timetable first before adding an extra section/class.")

    rooms, _, _ = load_data(EXCEL_PATH, semester=body.semester)
    is_lab_or_studio = body.room_type in ("Computer Lab", "Science/Health Lab", "Studio")
    if body.level == "PhD":
        sessions_per_week, blocks_needed = 1, 1
    elif is_lab_or_studio:
        sessions_per_week, blocks_needed = 1, 2
    else:
        sessions_per_week, blocks_needed = 2, 1

    class_size = 45 if body.room_type == "Lecture" else 40
    # Match existing cohort if this section already exists in the schedule!
    clean_sec = body.section.strip()
    existing_grp = next((a.session.student_group for a in assigns if a.session.section == clean_sec), None)
    student_group = existing_grp or f"{body.department[:3].upper()}-{clean_sec}".replace(" ", "-")

    room_occ, group_occ, teacher_occ = set(), set(), set()
    for a in assigns:
        for b in a.blocks:
            room_occ.add((a.day, b, a.room))
            group_occ.add((a.day, b, a.session.student_group))
            if a.teacher and a.teacher != "TBD":
                teacher_occ.add((a.day, b, a.teacher))

    valid_starts = [7] if body.level == "PhD" else ([p[0] for p in VALID_LAB_PAIRS] if blocks_needed == 2 else list(UG_BLOCKS))
    cand_rooms = [r for r in rooms if r.room_type == body.room_type and r.capacity >= class_size]

    chosen_slots = []
    used_days = set()
    for _sn in range(sessions_per_week):
        pick = None
        for d in range(5):
            if d in used_days:
                continue
            for sb in valid_starts:
                blks = [sb, sb + 1] if blocks_needed == 2 else [sb]
                if any((d, b, student_group) in group_occ for b in blks):
                    continue
                if body.teacher and body.teacher != "TBD" and any((d, b, body.teacher) in teacher_occ for b in blks):
                    continue
                for r in cand_rooms:
                    if not any((d, b, r.name) in room_occ for b in blks):
                        pick = (d, sb, r.name, blks)
                        break
                if pick:
                    break
            if pick:
                break
        if pick is None:
            raise HTTPException(
                status_code=409,
                detail=f"Could only find {len(chosen_slots)}/{sessions_per_week} clash-free physical {body.room_type} slots for {clean_sec}.",
            )
        d, sb, rname, blks = pick
        chosen_slots.append((d, sb, rname))
        used_days.add(d)
        for b in blks:
            room_occ.add((d, b, rname))
            group_occ.add((d, b, student_group))
            if body.teacher and body.teacher != "TBD":
                teacher_occ.add((d, b, body.teacher))

    cid = f"ADD_{body.course_code.strip().upper()}_{len(assigns) + 1}"
    placed_notes = []
    for sn_idx, (d, sb, rname) in enumerate(chosen_slots, start=1):
        sess = CourseSession(
            session_id=f"{cid}_S{sn_idx}",
            course_id=cid,
            course_code=body.course_code.strip().upper(),
            course_name=f"{body.course_code.strip().upper()} - {body.course_title.strip()}",
            department=body.department,
            section=clean_sec,
            student_group=student_group,
            level=body.level,
            room_type=body.room_type,
            blocks_needed=blocks_needed,
            class_size=class_size,
            session_num=sn_idx,
            degree=body.degree,
            semester_num=body.semester_num,
            curriculum_year=body.curriculum_year,
        )
        new_a = Assignment(session=sess, day=d, start_block=sb, room=rname, teacher=body.teacher.strip() or "TBD")
        assigns.append(new_a)
        placed_notes.append(f"{['Mon','Tue','Wed','Thu','Fri'][d]} {new_a.time_label} ({rname})")

    cal_cfg = load_calendar_config(body.semester)
    makeups = load_makeup_bookings(body.semester)
    export_timetable_excel(assigns, meta["file"], semester=body.semester, cal_cfg=cal_cfg, rooms=rooms, makeup_bookings=makeups)
    return {
        "ok": True,
        "sessions_added": len(chosen_slots),
        "message": f"Added {body.course_code.strip().upper()} ({clean_sec}) — {', '.join(placed_notes)} (0 clashes).",
    }
