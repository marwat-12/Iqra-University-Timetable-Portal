import os
from datetime import date
from typing import Optional
import pandas as pd
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse

from app.utils import dataframe_to_records_and_events, get_week_monday
from data_loader import load_calendar_config, read_class_wise_smart
from holidays_pk import get_holidays_in_range, load_holidays
from publish_manager import get_published_semester, load_publish_state

router = APIRouter(prefix="/api/public", tags=["Public Student Portal"])


@router.get("/status")
def public_status():
    state = load_publish_state()
    pub_sem = get_published_semester()
    term_info = state["terms"].get(pub_sem, {}) if pub_sem else {}
    cal_cfg = load_calendar_config(pub_sem) if pub_sem else None
    return {
        "published_semester": pub_sem,
        "announcement_title": state.get("announcement_title", "Semester Schedule Announcement"),
        "announcement_body": state.get("announcement_body", ""),
        "term_info": term_info,
        "calendar_config": cal_cfg,
    }


@router.get("/timetable")
def public_timetable(
    semester: Optional[str] = Query(default=None),
    department: Optional[str] = Query(default=None),
    degree: Optional[str] = Query(default=None),
    curriculum_year: Optional[str] = Query(default=None),
    semester_num: Optional[str] = Query(default=None),
    section: Optional[str] = Query(default=None),
    day: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    week_num: int = Query(default=1, ge=1, le=18),
):
    state = load_publish_state()
    sem = semester or get_published_semester()
    if not sem:
        return {"published": False, "records": [], "events": [], "filters": {}}
    tinfo = state["terms"].get(sem, {})
    if not tinfo.get("timetable_published"):
        return {"published": False, "semester": sem, "records": [], "events": [], "filters": {}}

    fpath = tinfo.get("timetable_file", "")
    if not fpath or not os.path.exists(fpath):
        return {"published": False, "semester": sem, "records": [], "events": [], "filters": {}}

    df = read_class_wise_smart(fpath, sheet_name="Class_Wise")
    def _sem_sort_key(val: str) -> int:
        digits = "".join(ch for ch in str(val) if ch.isdigit())
        return int(digits) if digits else 999

    df_for_deg = df[df["Department"].astype(str) == department] if (department and department != "All" and "Department" in df.columns) else df
    df_for_sem = df_for_deg[df_for_deg["Degree"].astype(str) == degree] if (degree and degree != "All" and "Degree" in df_for_deg.columns) else df_for_deg

    filters = {
        "departments": sorted(df["Department"].dropna().astype(str).unique().tolist()) if "Department" in df.columns else [],
        "degrees": sorted(df_for_deg["Degree"].dropna().astype(str).unique().tolist()) if "Degree" in df_for_deg.columns else [],
        "curricula": sorted(df_for_sem["Curriculum"].dropna().astype(str).unique().tolist()) if "Curriculum" in df_for_sem.columns else [],
        "semesters": sorted(df_for_sem["Semester"].dropna().astype(str).unique().tolist(), key=_sem_sort_key) if "Semester" in df_for_sem.columns else [],
        "sections": sorted(df_for_sem["Section"].dropna().astype(str).unique().tolist()) if "Section" in df_for_sem.columns else [],
    }

    sub = df.copy()
    if department and department != "All":
        sub = sub[sub["Department"].astype(str) == department]
    if degree and degree != "All":
        sub = sub[sub["Degree"].astype(str) == degree]
    if curriculum_year and curriculum_year != "All" and "Curriculum" in sub.columns:
        sub = sub[sub["Curriculum"].astype(str) == curriculum_year]
    if semester_num and semester_num != "All":
        sub = sub[sub["Semester"].astype(str) == semester_num]
    if section and section != "All":
        sub = sub[sub["Section"].astype(str) == section]
    if day and day != "All":
        sub = sub[sub["Day"].astype(str) == day]
    if search and search.strip():
        q = search.strip().lower()
        mask = sub.astype(str).apply(lambda col: col.str.lower().str.contains(q, regex=False)).any(axis=1)
        sub = sub[mask]

    records, events = dataframe_to_records_and_events(sub, semester=sem, week_num=week_num)
    mon = get_week_monday(sem, week_num=week_num)
    return {
        "published": True,
        "semester": sem,
        "week_num": week_num,
        "week_monday": mon.isoformat(),
        "published_at": tinfo.get("timetable_published_at", ""),
        "total_classes": len(records),
        "filters": filters,
        "records": records,
        "events": events,
    }


@router.get("/exams")
def public_exams(
    semester: Optional[str] = Query(default=None),
    exam_type: str = Query(default="Midterm", pattern="^(Midterm|Final)$"),
    department: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
):
    state = load_publish_state()
    sem = semester or state.get("active_public_semester", "Fall")
    tinfo = state["terms"].get(sem, {})
    key = "midterm" if exam_type.lower() == "midterm" else "final"
    if not tinfo.get(f"{key}_published"):
        return {"published": False, "semester": sem, "exam_type": exam_type, "records": [], "departments": []}

    fpath = tinfo.get(f"{key}_file", "")
    if not fpath or not os.path.exists(fpath):
        return {"published": False, "semester": sem, "exam_type": exam_type, "records": [], "departments": []}

    xls = pd.ExcelFile(fpath)
    sheet = "Complete_DateSheet" if "Complete_DateSheet" in xls.sheet_names else xls.sheet_names[0]
    preview = pd.read_excel(fpath, sheet_name=sheet, header=None, nrows=4)
    hdr = 1 if len(preview) > 1 and str(preview.iloc[0, 0]).upper().startswith("IQRA") else 0
    df = pd.read_excel(fpath, sheet_name=sheet, header=hdr).dropna(how="all")

    depts = sorted(df["Department"].dropna().astype(str).unique().tolist()) if "Department" in df.columns else []
    if department and department != "All" and "Department" in df.columns:
        df = df[df["Department"].astype(str) == department]
    if search and search.strip():
        q = search.strip().lower()
        mask = df.astype(str).apply(lambda col: col.str.lower().str.contains(q, regex=False)).any(axis=1)
        df = df[mask]

    return {
        "published": True,
        "semester": sem,
        "exam_type": exam_type,
        "published_at": tinfo.get(f"{key}_published_at", ""),
        "departments": depts,
        "records": df.fillna("").to_dict(orient="records"),
    }


@router.get("/holidays")
def public_holidays(semester: Optional[str] = Query(default=None)):
    state = load_publish_state()
    sem = semester or get_published_semester() or state.get("active_public_semester", "Fall")
    cal_cfg = load_calendar_config(sem)
    start_d = date.fromisoformat(cal_cfg["old_students_start"])
    end_d = date.fromisoformat(cal_cfg["final_end"])
    return {
        "semester": sem,
        "term_range": {"start": start_d.isoformat(), "end": end_d.isoformat()},
        "term_holidays": get_holidays_in_range(start_d, end_d),
        "all_holidays": load_holidays(),
    }


@router.get("/download/timetable")
def download_public_timetable(semester: Optional[str] = Query(default=None)):
    state = load_publish_state()
    sem = semester or get_published_semester()
    if not sem:
        raise HTTPException(status_code=404, detail="No timetable is currently published.")
    tinfo = state["terms"].get(sem, {})
    fpath = tinfo.get("timetable_file", "")
    if not tinfo.get("timetable_published") or not fpath or not os.path.exists(fpath):
        raise HTTPException(status_code=404, detail="Published timetable file not found.")
    return FileResponse(fpath, filename=f"Iqra_University_{sem}_Timetable.xlsx")


@router.get("/download/exam")
def download_public_exam(
    semester: Optional[str] = Query(default=None),
    exam_type: str = Query(default="Midterm", pattern="^(Midterm|Final)$"),
):
    state = load_publish_state()
    sem = semester or state.get("active_public_semester", "Fall")
    tinfo = state["terms"].get(sem, {})
    key = "midterm" if exam_type.lower() == "midterm" else "final"
    fpath = tinfo.get(f"{key}_file", "")
    if not tinfo.get(f"{key}_published") or not fpath or not os.path.exists(fpath):
        raise HTTPException(status_code=404, detail=f"Published {exam_type} date sheet not found.")
    return FileResponse(fpath, filename=f"Iqra_University_{sem}_{exam_type}_DateSheet.xlsx")


@router.get("/download/calendar-pdf")
def download_public_calendar(semester: Optional[str] = Query(default=None)):
    state = load_publish_state()
    sem = semester or get_published_semester() or state.get("active_public_semester", "Fall")
    tinfo = state["terms"].get(sem, {})
    fpath = tinfo.get("calendar_pdf", "")
    if not tinfo.get("calendar_published") or not fpath or not os.path.exists(fpath):
        raise HTTPException(status_code=404, detail="Published Academic Calendar PDF not found.")
    return FileResponse(fpath, media_type="application/pdf", filename=f"Iqra_University_{sem}_Academic_Calendar.pdf")
