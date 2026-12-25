import os
from collections import defaultdict
from datetime import date
from typing import Dict, Optional
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse

from app.config import CATALOG_PATH, EXCEL_PATH
from app.jwt_auth import require_admin
from app.schemas import GenerateExamRequest
from app.utils import load_active_assignments_if_generated
from data_loader import (
    build_sessions_from_plan,
    get_degree_versions_map,
    load_calendar_config,
    load_catalog,
    load_data,
    load_section_plan,
)
from exam_scheduler import export_exam_datesheet_excel, generate_exam_timetable
from holidays_pk import get_holiday_map

router = APIRouter(prefix="/api/exams", tags=["Exams (Admin Only)"])


def _audit_exam_dataframe(df_exam: pd.DataFrame, max_per_day: int = 2) -> Dict:
    """Independently verifies 0 student clashes, 0 room clashes, and <= max_per_day exams/day."""
    if df_exam is None or df_exam.empty:
        return {"passed": True, "room_clashes": 0, "group_clashes": 0, "max_per_group_day": 0, "holiday_hits": 0}
    room_occ, grp_occ = set(), set()
    grp_day_cnt = defaultdict(int)
    r_clashes, g_clashes = 0, 0
    for _, row in df_exam.iterrows():
        dt = str(row.get("Date", "")).strip()
        tm = str(row.get("Time", "")).strip()
        rm = str(row.get("Room", "")).strip()
        grp = str(row.get("StudentGroup", row.get("Student Group", ""))).strip()
        if (dt, tm, rm) in room_occ:
            r_clashes += 1
        else:
            room_occ.add((dt, tm, rm))
        if (dt, tm, grp) in grp_occ:
            g_clashes += 1
        else:
            grp_occ.add((dt, tm, grp))
        grp_day_cnt[(dt, grp)] += 1
    max_obs = max(grp_day_cnt.values(), default=0)
    return {
        "passed": (r_clashes == 0 and g_clashes == 0 and max_obs <= max_per_day),
        "room_clashes": r_clashes,
        "group_clashes": g_clashes,
        "max_per_group_day": max_obs,
    }


@router.post("/generate")
def generate_exams(body: GenerateExamRequest, user: Dict = Depends(require_admin)):
    rooms, _, _ = load_data(EXCEL_PATH, semester=body.semester)
    catalog = load_catalog(CATALOG_PATH)
    versions = get_degree_versions_map(catalog)
    plan = load_section_plan(body.semester, catalog, versions)
    sessions = build_sessions_from_plan(catalog, plan, dept_filter="All", versions_data=versions)
    if not sessions:
        raise HTTPException(
            status_code=400,
            detail=f"No active sections configured for {body.semester}. Create sections in Departments first.",
        )

    # Pull REAL assigned teachers from active timetable so Exam Date Sheets reflect actual faculty!
    active_assigns, _ = load_active_assignments_if_generated(body.semester)
    if active_assigns:
        teacher_lookup = {}
        for a in active_assigns:
            if a.teacher and a.teacher != "TBD":
                teacher_lookup[(a.session.course_code, a.session.student_group)] = a.teacher
                teacher_lookup[(a.session.course_code, a.session.section)] = a.teacher
        for s in sessions:
            t_found = teacher_lookup.get((s.course_code, s.student_group)) or teacher_lookup.get((s.course_code, s.section))
            if t_found:
                s.preferred_teacher = t_found

    cal_cfg = load_calendar_config(body.semester)
    start_d = (
        date.fromisoformat(body.start_date)
        if body.start_date
        else date.fromisoformat(cal_cfg["mid_start" if body.exam_type == "Midterm" else "final_start"])
    )
    df_exam, stats = generate_exam_timetable(
        sessions,
        rooms,
        exam_type=body.exam_type,
        num_days=body.num_days,
        start_date=start_d,
        holiday_map=get_holiday_map(),
        max_per_day=body.max_per_day,
        seed=body.seed,
    )
    audit = _audit_exam_dataframe(df_exam, max_per_day=body.max_per_day)
    stats["verified_audit"] = audit

    out_path = f"output/{body.semester}_{body.exam_type}_Exam_Timetable.xlsx"
    export_exam_datesheet_excel(df_exam, out_path, semester=body.semester, exam_type=body.exam_type)
    return {
        "ok": True,
        "semester": body.semester,
        "exam_type": body.exam_type,
        "file": out_path,
        "stats": stats,
        "audit": audit,
        "records": df_exam.fillna("").to_dict(orient="records"),
    }


@router.get("/view")
def view_exams(
    semester: str = Query(default="Fall", pattern="^(Fall|Spring|Summer)$"),
    exam_type: str = Query(default="Midterm", pattern="^(Midterm|Final)$"),
    department: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    user: Dict = Depends(require_admin),
):
    fpath = f"output/{semester}_{exam_type}_Exam_Timetable.xlsx"
    if not os.path.exists(fpath):
        return {"exists": False, "semester": semester, "exam_type": exam_type, "records": [], "departments": []}
    xls = pd.ExcelFile(fpath)
    sheet = "Complete_DateSheet" if "Complete_DateSheet" in xls.sheet_names else xls.sheet_names[0]
    preview = pd.read_excel(fpath, sheet_name=sheet, header=None, nrows=4)
    hdr = 1 if len(preview) > 1 and str(preview.iloc[0, 0]).upper().startswith("IQRA") else 0
    df = pd.read_excel(fpath, sheet_name=sheet, header=hdr).dropna(how="all")
    audit = _audit_exam_dataframe(df, max_per_day=2)

    depts = sorted(df["Department"].dropna().astype(str).unique().tolist()) if "Department" in df.columns else []
    if department and department != "All" and "Department" in df.columns:
        df = df[df["Department"].astype(str) == department]
    if search and search.strip():
        q = search.strip().lower()
        mask = df.astype(str).apply(lambda col: col.str.lower().str.contains(q, regex=False)).any(axis=1)
        df = df[mask]

    return {
        "exists": True,
        "semester": semester,
        "exam_type": exam_type,
        "file": fpath,
        "total": len(df),
        "audit": audit,
        "departments": depts,
        "records": df.fillna("").to_dict(orient="records"),
    }


@router.get("/export")
def export_exam_excel(
    semester: str = Query(default="Fall", pattern="^(Fall|Spring|Summer)$"),
    exam_type: str = Query(default="Midterm", pattern="^(Midterm|Final)$"),
    user: Dict = Depends(require_admin),
):
    fpath = f"output/{semester}_{exam_type}_Exam_Timetable.xlsx"
    if not os.path.exists(fpath):
        raise HTTPException(status_code=404, detail=f"Generate {semester} {exam_type} date sheet first.")
    return FileResponse(fpath, filename=f"Iqra_University_{semester}_{exam_type}_DateSheet.xlsx")
