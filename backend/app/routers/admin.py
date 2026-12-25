import os
from datetime import datetime
from typing import Dict
from fastapi import APIRouter, Depends, HTTPException, Query

from app.config import EXCEL_PATH
from app.jwt_auth import enforce_dept_scope, require_admin, require_staff
from app.schemas import AnnouncementUpdateRequest, ApplyChangeRequestBody, CreateUserRequest, PublishActionRequest, SubmitChangeRequestBody, UpdateChangeRequestBody
from auth import AUDIT_LOG_PATH, add_staff_user, load_change_requests, load_users, remove_change_request, remove_staff_user, submit_change_request, update_request_status
from data_loader import load_active_schedule_meta, load_data, load_term_archives, remove_term_archive_entry, save_term_archive_entry
from publish_manager import load_publish_state, publish_calendar, publish_exam, publish_timetable, unpublish_exam, unpublish_timetable, update_public_announcement

router = APIRouter(prefix="/api/admin", tags=["Admin Governance & Publish Center"])


@router.get("/dashboard-summary")
def dashboard_summary(semester: str = Query(default="Fall", pattern="^(Fall|Spring|Summer)$"), user: Dict = Depends(require_staff)):
    from app.config import CATALOG_PATH
    from data_loader import load_catalog, load_confirmations, load_section_plan

    rooms, _, faculty = load_data(EXCEL_PATH, semester=semester)
    catalog = load_catalog(CATALOG_PATH)
    plan = load_section_plan(semester, catalog)
    conf = load_confirmations(semester)
    pub_state = load_publish_state()
    meta_all = load_active_schedule_meta()
    reqs = load_change_requests()
    if user["role"] != "Admin":
        reqs = [r for r in reqs if r.get("department") == user["department"]]

    confirmed_depts = set(conf.get("departments", []))
    confirmed_deg_map = conf.get("degrees", {})
    matrix = []
    total_active_sections = 0
    for dept, degs in catalog.items():
        if user["role"] != "Admin" and dept != user["department"]:
            continue
        d_secs = 0
        for deg in degs.keys():
            dp = plan.get(dept, {}).get(deg, {})
            for v in dp.values():
                if isinstance(v, dict):
                    d_secs += sum(int(x) for x in v.values())
                elif isinstance(v, (int, float)):
                    d_secs += int(v)
        total_active_sections += d_secs
        c_degs = len(set(confirmed_deg_map.get(dept, []))) if dept not in confirmed_depts else len(degs)
        matrix.append({
            "department": dept,
            "degrees": len(degs),
            "confirmed_degrees": c_degs,
            "active_sections": d_secs,
            "confirmed": dept in confirmed_depts,
        })

    term_pub = pub_state["terms"].get(semester, {})
    return {
        "semester": semester, "user": user, "schedule_generated": semester in meta_all,
        "schedule_meta": meta_all.get(semester),
        "timetable_published": bool(term_pub.get("timetable_published")),
        "midterm_published": bool(term_pub.get("midterm_published")),
        "final_published": bool(term_pub.get("final_published")),
        "calendar_published": bool(term_pub.get("calendar_published")),
        "total_rooms": len(rooms), "total_faculty": sum(len(v) for v in faculty.values()),
        "departments_count": len(catalog),
        "confirmed_departments": sum(1 for m in matrix if m["confirmed"]),
        "pending_departments": [m["department"] for m in matrix if not m["confirmed"]],
        "total_active_sections": total_active_sections,
        "department_matrix": matrix,
        "pending_requests": sum(1 for r in reqs if r.get("status") == "Pending"),
        "total_requests": len(reqs),
    }


@router.get("/publish/state")
def get_publish_state(user: Dict = Depends(require_admin)):
    state = load_publish_state()
    meta = load_active_schedule_meta()
    availability = {}
    for sem in ("Fall", "Spring", "Summer"):
        tt_path = meta.get(sem, {}).get("file") or f"output/{sem}_Complete_University_Timetable.xlsx"
        availability[sem] = {
            "timetable_ready": os.path.exists(tt_path),
            "midterm_ready": os.path.exists(f"output/{sem}_Midterm_Exam_Timetable.xlsx"),
            "final_ready": os.path.exists(f"output/{sem}_Final_Exam_Timetable.xlsx"),
            "calendar_ready": os.path.exists(f"output/{sem}_Academic_Calendar.pdf"),
        }
    return {"state": state, "availability": availability}


@router.post("/publish/action")
def publish_action(body: PublishActionRequest, user: Dict = Depends(require_admin)):
    sem = body.semester
    meta = load_active_schedule_meta()
    if body.target == "timetable":
        if body.publish:
            tt_path = meta.get(sem, {}).get("file") or f"output/{sem}_Complete_University_Timetable.xlsx"
            if not os.path.exists(tt_path):
                raise HTTPException(status_code=400, detail=f"Generate the {sem} timetable first before publishing.")
            state = publish_timetable(sem, tt_path, published_by=user["full_name"], calendar_pdf_path=f"output/{sem}_Academic_Calendar.pdf")
            return {"ok": True, "state": state, "message": f"Published {sem} Timetable to Student Portal."}
        return {"ok": True, "state": unpublish_timetable(sem), "message": f"Unpublished {sem} Timetable."}

    if body.target in ("midterm", "final"):
        etype = "Midterm" if body.target == "midterm" else "Final"
        if body.publish:
            fpath = f"output/{sem}_{etype}_Exam_Timetable.xlsx"
            if not os.path.exists(fpath):
                raise HTTPException(status_code=400, detail=f"Generate {sem} {etype} Date Sheet first.")
            return {"ok": True, "state": publish_exam(sem, etype, fpath, published_by=user["full_name"]), "message": f"Published {sem} {etype} Date Sheet."}
        return {"ok": True, "state": unpublish_exam(sem, etype), "message": f"Unpublished {sem} {etype} Date Sheet."}

    cal_path = f"output/{sem}_Academic_Calendar.pdf"
    if not os.path.exists(cal_path):
        raise HTTPException(status_code=400, detail=f"Generate {sem} Academic Calendar PDF first.")
    return {"ok": True, "state": publish_calendar(sem, cal_path, published_by=user["full_name"]), "message": f"Published {sem} Academic Calendar PDF."}


@router.post("/publish/announcement")
def save_announcement(body: AnnouncementUpdateRequest, user: Dict = Depends(require_admin)):
    return {"ok": True, "state": update_public_announcement(body.title, body.body), "message": "Public announcement updated."}


@router.get("/requests")
def get_requests(user: Dict = Depends(require_staff)):
    reqs = load_change_requests()
    if user["role"] != "Admin":
        reqs = [r for r in reqs if r.get("department") == user["department"]]
    return {"requests": reqs}


@router.post("/requests")
def create_request(body: SubmitChangeRequestBody, user: Dict = Depends(require_staff)):
    enforce_dept_scope(user, body.department)
    details = {
        "target": body.target,
        "requested_change": body.requested_change,
        "session_index": body.session_index,
        "course_code": body.course_code,
        "section": body.section,
        "student_group": body.student_group,
        "desired_day": body.desired_day,
        "desired_block": body.desired_block,
        "desired_teacher": body.desired_teacher,
    }
    entry = submit_change_request(
        req_type=body.req_type, submitted_by=user["full_name"], role=user["role"],
        department=body.department, semester=body.semester,
        details=details, reason=body.reason,
    )
    return {"ok": True, "request": entry}


@router.post("/requests/{req_id}/analyze")
def analyze_request_feasibility(req_id: str, user: Dict = Depends(require_admin)):
    """
    Inspects the active timetable to check if a HOD/Manager timing or teacher request
    is directly feasible with 0 clashes — and if blocked, finds the closest clash-free
    alternative slots & teachers so Admin can approve and apply in one click!
    """
    from app.utils import (
        build_rooms_map_with_overflow,
        count_teacher_courses_map,
        find_clash_free_moves,
        find_free_teachers,
        load_active_assignments_if_generated,
    )
    from data_loader import load_faculty_details
    from models import DAYS

    reqs = load_change_requests()
    req = next((r for r in reqs if r.get("id") == req_id), None)
    if not req:
        raise HTTPException(status_code=404, detail="Request not found.")

    sem = req.get("semester", "Fall")
    assigns, _ = load_active_assignments_if_generated(sem)
    if assigns is None:
        return {
            "schedule_ready": False,
            "feasible": False,
            "summary": f"No active timetable generated for {sem} yet. Generate the timetable first to check slot possibilities.",
            "matched_sessions": [],
            "direct_match": None,
            "suggested_slots": [],
            "suggested_teachers": [],
        }

    det = req.get("details", {}) or {}
    dept = req.get("department", "")
    target_txt = str(det.get("target", "")).lower()
    req_code = str(det.get("course_code") or "").strip().upper()
    req_sec = str(det.get("section") or "").strip()
    req_idx = det.get("session_index")

    matched_indices = []
    if req_idx is not None and 0 <= int(req_idx) < len(assigns):
        matched_indices = [int(req_idx)]
    else:
        for i, a in enumerate(assigns):
            if dept and a.session.department != dept:
                continue
            if req_code and a.session.course_code.upper() == req_code and (not req_sec or a.session.section == req_sec):
                matched_indices.append(i)
            elif not req_code and target_txt:
                if (
                    a.session.course_code.lower() in target_txt
                    or (a.teacher and a.teacher != "TBD" and a.teacher.lower() in target_txt)
                    or a.session.section.lower() in target_txt
                ):
                    matched_indices.append(i)

    rooms, _, _ = load_data(EXCEL_PATH, semester=sem)
    all_rooms = list(build_rooms_map_with_overflow(rooms, assigns).values())

    matched_sessions = []
    for i in matched_indices[:10]:
        a = assigns[i]
        matched_sessions.append({
            "index": i,
            "course_code": a.session.course_code,
            "course": a.session.course_name,
            "section": a.session.section,
            "student_group": a.session.student_group,
            "day": DAYS[a.day],
            "day_idx": a.day,
            "time": a.time_label,
            "start_block": a.start_block,
            "room": a.room,
            "teacher": a.teacher,
        })

    if not matched_indices:
        return {
            "schedule_ready": True,
            "feasible": False,
            "summary": "Could not auto-match a specific class from this request text. Use Reschedule Classes in Timetable Studio, or ask HOD/Manager to select the exact class when submitting.",
            "matched_sessions": [],
            "direct_match": None,
            "suggested_slots": [],
            "suggested_teachers": [],
        }

    primary_idx = matched_indices[0]
    primary_a = assigns[primary_idx]
    free_moves = find_clash_free_moves(assigns, primary_idx, all_rooms)

    desired_day = det.get("desired_day")
    desired_block = det.get("desired_block")
    direct_match = None
    if desired_day is not None or desired_block is not None:
        for mv in free_moves:
            day_ok = (desired_day is None) or (mv["day_idx"] == int(desired_day))
            blk_ok = (desired_block is None) or (mv["start_block"] == int(desired_block))
            if day_ok and blk_ok:
                direct_match = mv
                break

    # Also compute clash-free faculty suggestions (respecting <= 4 course cap)
    fac_rows = load_faculty_details(EXCEL_PATH)
    dept_pool = [f["teacher"] for f in fac_rows if f["department"] == primary_a.session.department]
    free_t = find_free_teachers(assigns, primary_a.session.course_code, primary_a.session.section, primary_a.session.student_group, dept_pool)
    counts = count_teacher_courses_map(assigns)
    suggested_teachers = [
        {"name": t, "current_courses": counts.get(t, 0)}
        for t in free_t
        if counts.get(t, 0) < 4
    ][:12]

    if direct_match:
        summary = f"DIRECTLY FEASIBLE: Requested slot ({direct_match['day']} {direct_match['time']} in {direct_match['room']}) is 100% clash-free and ready to apply!"
    elif free_moves:
        summary = f"Requested exact slot is occupied/unspecified — found {len(free_moves)} clash-free alternative slot(s) where this class can be adjusted cleanly."
    else:
        summary = "No direct free slot available without moving another class."

    return {
        "schedule_ready": True,
        "feasible": bool(direct_match or free_moves or suggested_teachers),
        "summary": summary,
        "primary_index": primary_idx,
        "matched_sessions": matched_sessions,
        "direct_match": direct_match,
        "suggested_slots": free_moves[:15],
        "suggested_teachers": suggested_teachers,
    }


@router.post("/requests/{req_id}/approve-and-apply")
def approve_and_apply_request(
    req_id: str,
    body: ApplyChangeRequestBody,
    user: Dict = Depends(require_admin),
):
    """Approves a change request AND immediately applies the clash-free slot or teacher adjustment to the live timetable."""
    from app.utils import (
        build_rooms_map_with_overflow,
        count_teacher_courses_map,
        load_active_assignments_if_generated,
    )
    from constraints import check_hard_clashes
    from data_loader import load_calendar_config, load_makeup_bookings
    from exporter import export_timetable_excel
    from models import DAYS

    reqs = load_change_requests()
    req = next((r for r in reqs if r.get("id") == req_id), None)
    if not req:
        raise HTTPException(status_code=404, detail="Request not found.")

    sem = req.get("semester", "Fall")
    assigns, meta = load_active_assignments_if_generated(sem)
    if assigns is None or meta is None:
        raise HTTPException(status_code=400, detail=f"Generate the {sem} timetable first before applying changes.")

    idx = body.session_index
    if idx is None or idx < 0 or idx >= len(assigns):
        raise HTTPException(status_code=400, detail="Valid session_index is required to apply schedule change.")

    target = assigns[idx]
    old_day, old_sb, old_rm = target.day, target.start_block, target.room
    same_course = [
        a for a in assigns
        if (a.session.course_code, a.session.section, a.session.student_group)
        == (target.session.course_code, target.session.section, target.session.student_group)
    ]
    old_teachers = [a.teacher for a in same_course]

    applied_parts = []
    if body.new_day is not None and body.new_start_block is not None and body.new_room:
        target.day = body.new_day
        target.start_block = body.new_start_block
        target.room = body.new_room
        applied_parts.append(f"Moved to {DAYS[body.new_day]} {target.time_label} ({body.new_room})")

    if body.new_teacher:
        nt = body.new_teacher.strip()
        counts = count_teacher_courses_map(assigns)
        proj = counts.get(nt, 0) + (0 if same_course[0].teacher == nt else 1)
        if proj > 5 or (proj > 4 and not body.allow_fifth_course):
            target.day, target.start_block, target.room = old_day, old_sb, old_rm
            raise HTTPException(status_code=400, detail=f"{nt} already has {counts.get(nt, 0)} courses (max 4 standard, 5 with Admin override).")
        for a in same_course:
            a.teacher = nt
        applied_parts.append(f"Teacher -> {nt}")

    rooms, _, _ = load_data(EXCEL_PATH, semester=sem)
    rooms_map = build_rooms_map_with_overflow(rooms, assigns)
    clashes, msgs = check_hard_clashes(assigns, rooms_map)
    if clashes > 0:
        target.day, target.start_block, target.room = old_day, old_sb, old_rm
        for a, ot in zip(same_course, old_teachers):
            a.teacher = ot
        raise HTTPException(status_code=409, detail=f"Change rejected — creates clash: {msgs[0] if msgs else ''}")

    cal_cfg = load_calendar_config(sem)
    makeups = load_makeup_bookings(sem)
    export_timetable_excel(assigns, meta["file"], semester=sem, cal_cfg=cal_cfg, rooms=rooms, makeup_bookings=makeups)

    note = f"{body.admin_note} ({'; '.join(applied_parts)})" if applied_parts else body.admin_note
    update_request_status(req_id, "Approved", admin_note=note)
    return {"ok": True, "message": f"Approved {req_id} and updated live {sem} timetable: {'; '.join(applied_parts)} (0 clashes)."}


@router.patch("/requests/{req_id}")
def review_request(req_id: str, body: UpdateChangeRequestBody, user: Dict = Depends(require_admin)):
    if not update_request_status(req_id, body.status, admin_note=body.admin_note):
        raise HTTPException(status_code=404, detail="Request not found.")
    return {"ok": True, "message": f"Updated {req_id} -> {body.status}."}


@router.delete("/requests/{req_id}")
def delete_request(req_id: str, user: Dict = Depends(require_staff)):
    reqs = load_change_requests()
    match = next((r for r in reqs if r.get("id") == req_id), None)
    if not match:
        raise HTTPException(status_code=404, detail="Request not found.")
    if user["role"] != "Admin" and match.get("department") != user["department"]:
        raise HTTPException(status_code=403, detail="Not authorized to remove this request.")
    ok, msg = remove_change_request(req_id, actor=user["username"])
    if not ok:
        raise HTTPException(status_code=404, detail=msg)
    return {"ok": True, "message": msg}


@router.get("/users")
def list_users(user: Dict = Depends(require_admin)):
    users = load_users()
    safe_list = [
        {"username": u["username"], "full_name": u.get("full_name", u["username"]), "role": u["role"], "department": u.get("department", "All"), "created_at": u.get("created_at", "-")}
        for u in users.values()
    ]
    audit_lines = []
    if os.path.exists(AUDIT_LOG_PATH):
        with open(AUDIT_LOG_PATH, "r", encoding="utf-8") as f:
            audit_lines = [ln.strip() for ln in f.readlines()[-60:] if ln.strip()][::-1]
    return {"users": safe_list, "audit_log": audit_lines}


@router.post("/users")
def create_user(body: CreateUserRequest, user: Dict = Depends(require_admin)):
    ok, msg = add_staff_user(body.username, body.password, body.role, body.full_name, body.department)
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    return {"ok": True, "message": msg}


@router.delete("/users/{username}")
def delete_user(username: str, user: Dict = Depends(require_admin)):
    ok, msg = remove_staff_user(username)
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    return {"ok": True, "message": msg}


@router.get("/archives")
def list_archives(user: Dict = Depends(require_admin)):
    return {"archives": load_term_archives()}


@router.post("/archives")
def create_archive(semester: str = Query(default="Fall", pattern="^(Fall|Spring|Summer)$"), label: str = Query(default="Official Snapshot"), user: Dict = Depends(require_admin)):
    meta = load_active_schedule_meta().get(semester, {})
    entry = {
        "semester": semester, "label": label.strip() or f"{semester} Snapshot",
        "saved_at": datetime.now().strftime("%d %b %Y, %I:%M %p"), "saved_by": user["full_name"],
        "file": meta.get("file", f"output/{semester}_Complete_University_Timetable.xlsx"),
        "scope": meta.get("scope", "All"),
    }
    save_term_archive_entry(entry)
    return {"ok": True, "entry": entry}


@router.delete("/archives/{index}")
def delete_archive(index: int, user: Dict = Depends(require_admin)):
    ok, msg = remove_term_archive_entry(index)
    if not ok:
        raise HTTPException(status_code=404, detail=msg)
    return {"ok": True, "message": msg}
