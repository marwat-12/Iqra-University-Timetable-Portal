import os
from datetime import date
from typing import Dict, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse

from app.config import EXCEL_PATH, LOGO_PATH
from app.jwt_auth import enforce_dept_scope, require_admin, require_staff
from app.schemas import AddFacultyRequest, AddHolidayRequest, AddRoomRequest, CalendarConfigUpdateRequest, MakeupBookingRequest
from app.utils import load_active_assignments_if_generated
from calendar_pdf import generate_academic_calendar_pdf
from data_loader import (
    add_faculty_to_workbook, add_room_to_workbook, build_weekly_calendar_df,
    compute_auto_calendar_dates, compute_free_rooms_df, load_calendar_config,
    load_data, load_faculty_details, load_makeup_bookings, remove_faculty_from_workbook,
    remove_makeup_booking, remove_room_from_workbook, save_calendar_config, save_makeup_bookings,
)
from holidays_pk import add_holiday, get_holidays_in_range, load_holidays, remove_holiday

router = APIRouter(prefix="/api/campus", tags=["Campus Resources & Calendar"])


@router.get("/rooms")
def get_rooms(user: Dict = Depends(require_staff)):
    rooms, _, _ = load_data(EXCEL_PATH, semester="Fall")
    return {"total": len(rooms), "rooms": [{"name": r.name, "room_type": r.room_type, "capacity": r.capacity} for r in rooms]}


@router.post("/rooms")
def create_room(body: AddRoomRequest, user: Dict = Depends(require_admin)):
    if not add_room_to_workbook(EXCEL_PATH, body.name, body.room_type, body.capacity):
        raise HTTPException(status_code=400, detail=f"Room '{body.name}' already exists or is invalid.")
    return {"ok": True, "message": f"Added room '{body.name}' ({body.room_type}, cap {body.capacity})."}


@router.delete("/rooms/{room_name}")
def delete_room(room_name: str, user: Dict = Depends(require_admin)):
    # Referential Integrity Guard: block deleting a room currently used in any active timetable!
    for sem in ("Fall", "Spring", "Summer"):
        assigns, _ = load_active_assignments_if_generated(sem)
        if assigns:
            in_use = sum(1 for a in assigns if a.room.strip().lower() == room_name.strip().lower())
            if in_use > 0:
                raise HTTPException(
                    status_code=409,
                    detail=f"Cannot delete room '{room_name}': it is currently assigned to {in_use} class(es) in the active {sem} timetable. Move those classes or clear the active schedule first.",
                )
    if not remove_room_from_workbook(EXCEL_PATH, room_name):
        raise HTTPException(status_code=404, detail=f"Room '{room_name}' not found.")
    return {"ok": True, "message": f"Removed room '{room_name}'."}


@router.get("/faculty")
def get_faculty(user: Dict = Depends(require_staff)):
    all_rows = load_faculty_details(EXCEL_PATH)
    if user["role"] != "Admin":
        all_rows = [r for r in all_rows if r["department"] == user["department"]]
    by_dept = {}
    for r in all_rows:
        by_dept.setdefault(r["department"], []).append(r["teacher"])
    visiting_count = sum(1 for r in all_rows if r["faculty_type"] == "Visiting")
    return {
        "total": len(all_rows),
        "visiting_count": visiting_count,
        "permanent_count": len(all_rows) - visiting_count,
        "faculty_by_dept": by_dept,
        "rows": all_rows,
    }


@router.post("/faculty")
def create_faculty(body: AddFacultyRequest, user: Dict = Depends(require_staff)):
    enforce_dept_scope(user, body.department)
    if not add_faculty_to_workbook(EXCEL_PATH, body.department, body.teacher_name, faculty_type=body.faculty_type, email=body.email):
        raise HTTPException(status_code=400, detail=f"Faculty member '{body.teacher_name}' already exists in {body.department}.")
    return {"ok": True, "message": f"Added {body.faculty_type} Faculty '{body.teacher_name}' to {body.department}."}


@router.delete("/faculty")
def delete_faculty(department: str = Query(...), teacher_name: str = Query(...), user: Dict = Depends(require_staff)):
    enforce_dept_scope(user, department)
    for sem in ("Fall", "Spring", "Summer"):
        assigns, _ = load_active_assignments_if_generated(sem)
        if assigns:
            in_use = sum(1 for a in assigns if (a.teacher or "").strip().lower() == teacher_name.strip().lower())
            if in_use > 0:
                raise HTTPException(
                    status_code=409,
                    detail=f"Cannot delete '{teacher_name}': currently assigned to {in_use} scheduled session(s) in {sem}. Unassign them on the Teachers page first.",
                )
    if not remove_faculty_from_workbook(EXCEL_PATH, department, teacher_name):
        raise HTTPException(status_code=404, detail="Faculty member not found.")
    return {"ok": True, "message": f"Removed {teacher_name} from {department}."}


@router.get("/calendar")
def get_calendar(semester: str = Query(default="Fall", pattern="^(Fall|Spring|Summer)$"), user: Dict = Depends(require_staff)):
    cfg = load_calendar_config(semester)
    df_cal = build_weekly_calendar_df(cfg, num_weeks=8 if semester.lower() == "summer" else 18)
    return {"semester": semester, "config": cfg, "pdf_exists": os.path.exists(f"output/{semester}_Academic_Calendar.pdf"), "weeks": df_cal.fillna("").to_dict(orient="records")}


@router.post("/calendar")
def update_calendar(body: CalendarConfigUpdateRequest, user: Dict = Depends(require_admin)):
    cfg = load_calendar_config(body.semester)
    if body.auto_cascade_from:
        cfg = compute_auto_calendar_dates(date.fromisoformat(body.auto_cascade_from), existing_cfg=cfg, semester=body.semester)
    if body.config:
        cfg.update(body.config)
    save_calendar_config(body.semester, cfg)
    return {"ok": True, "config": cfg, "message": f"Updated {body.semester} academic calendar milestones."}


@router.post("/calendar/generate-pdf")
def build_calendar_pdf(semester: str = Query(default="Fall", pattern="^(Fall|Spring|Summer)$"), user: Dict = Depends(require_admin)):
    cfg = load_calendar_config(semester)
    out_pdf = f"output/{semester}_Academic_Calendar.pdf"
    t_start = date.fromisoformat(cfg["old_students_start"])
    f_end = date.fromisoformat(cfg["final_end"])
    generate_academic_calendar_pdf(
        out_path=out_pdf, semester_name=f"{semester} {t_start.year}",
        teaching_start=t_start, teaching_end=date.fromisoformat(cfg["teaching_end"]),
        mid_start=date.fromisoformat(cfg["mid_start"]), mid_end=date.fromisoformat(cfg["mid_end"]),
        final_start=date.fromisoformat(cfg["final_start"]), final_end=f_end,
        new_sem_start=date.fromisoformat(cfg["new_sem_start"]), logo_path=LOGO_PATH,
        entry_test_date=date.fromisoformat(cfg["entry_test_date"]),
        new_comers_start=date.fromisoformat(cfg["new_comers_start"]),
        mid_result_date=date.fromisoformat(cfg["mid_result_date"]),
        final_result_date=date.fromisoformat(cfg["final_result_date"]),
        phd_timing=cfg.get("phd_timing", "06:00 PM - 09:00 PM"),
        holidays_in_term=get_holidays_in_range(t_start, f_end),
        all_holidays=load_holidays(),
    )
    return {"ok": True, "pdf_path": out_pdf, "message": f"Generated official {semester} Academic Calendar PDF."}


@router.get("/calendar/pdf")
def download_calendar_pdf(semester: str = Query(default="Fall", pattern="^(Fall|Spring|Summer)$"), user: Dict = Depends(require_staff)):
    out_pdf = f"output/{semester}_Academic_Calendar.pdf"
    if not os.path.exists(out_pdf):
        raise HTTPException(status_code=404, detail="Generate the Academic Calendar PDF first.")
    return FileResponse(out_pdf, media_type="application/pdf", filename=f"Iqra_University_{semester}_Academic_Calendar.pdf")


@router.get("/holidays")
def list_holidays(user: Dict = Depends(require_staff)):
    return {"holidays": load_holidays()}


@router.post("/holidays")
def create_holiday(body: AddHolidayRequest, user: Dict = Depends(require_admin)):
    ok, msg = add_holiday(date.fromisoformat(body.date), body.name, category=body.category)
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    return {"ok": True, "message": msg}


@router.delete("/holidays")
def delete_holiday(h_date: str = Query(...), name: str = Query(...), user: Dict = Depends(require_admin)):
    ok, msg = remove_holiday(h_date, name)
    if not ok:
        raise HTTPException(status_code=404, detail=msg)
    return {"ok": True, "message": msg}


@router.get("/free-rooms")
def get_free_rooms(
    semester: str = Query(default="Fall", pattern="^(Fall|Spring|Summer)$"),
    week_num: int = Query(default=1, ge=1, le=18),
    day: Optional[str] = Query(default=None),
    room_type: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    user: Dict = Depends(require_staff),
):
    assigns, _ = load_active_assignments_if_generated(semester)
    rooms, _, _ = load_data(EXCEL_PATH, semester=semester)
    cal_cfg = load_calendar_config(semester)
    bookings = load_makeup_bookings(semester)
    df_free = compute_free_rooms_df(assigns or [], rooms, cal_cfg, week_num=week_num, makeup_bookings=bookings)
    if day and day != "All":
        df_free = df_free[df_free["Day"] == day]
    if room_type and room_type != "All":
        df_free = df_free[df_free["RoomType"] == room_type]
    if search and search.strip():
        q = search.strip().lower()
        df_free = df_free[df_free["Room"].astype(str).str.lower().str.contains(q, regex=False) | df_free["Time"].astype(str).str.lower().str.contains(q, regex=False)]
    return {
        "semester": semester, "week_num": week_num, "generated_schedule_used": assigns is not None,
        "total_free_slots": len(df_free), "free_slots": df_free.head(300).fillna("").to_dict(orient="records"), "bookings": bookings,
    }


@router.post("/makeup-bookings")
def book_makeup_class(body: MakeupBookingRequest, user: Dict = Depends(require_staff)):
    enforce_dept_scope(user, body.department)
    bookings = load_makeup_bookings(body.semester)
    for b in bookings:
        if b.get("Date") == body.date and b.get("Time") == body.time and b.get("Room") == body.room:
            raise HTTPException(status_code=409, detail="This room and slot is already booked for a makeup class.")
    entry = {
        "Week": body.week, "Date": body.date, "Day": body.day, "Time": body.time, "Room": body.room,
        "Department": body.department, "Course_Section": body.course_section, "Teacher": body.teacher,
        "Reason": body.reason, "Booked_By": user["full_name"],
    }
    bookings.append(entry)
    save_makeup_bookings(body.semester, bookings)
    return {"ok": True, "booking": entry, "message": f"Booked {body.room} on {body.date} ({body.time})."}


@router.delete("/makeup-bookings/{index}")
def cancel_makeup_booking(index: int, semester: str = Query(default="Fall", pattern="^(Fall|Spring|Summer)$"), user: Dict = Depends(require_staff)):
    bookings = load_makeup_bookings(semester)
    if 0 <= index < len(bookings):
        enforce_dept_scope(user, bookings[index].get("Department", "All"))
    ok, msg = remove_makeup_booking(semester, index)
    if not ok:
        raise HTTPException(status_code=404, detail=msg)
    return {"ok": True, "message": msg}
