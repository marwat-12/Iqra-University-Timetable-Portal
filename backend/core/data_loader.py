"""
data_loader.py
--------------
Complete data persistence and scheduling utility layer for Iqra University
Academic Timetable Portal (H-9 Campus, Islamabad).

Features:
- Fall, Spring, AND Summer semester support (16-week regular + 8-week Summer)
- Full Add & Remove CRUD for Rooms/Labs, Faculty, and Courses
- Curriculum Versioning / Batch Profiles (Old Batch vs New Intake curriculums)
- Auto-cascading Academic Calendar Dates + Pakistan & Eid Holidays integration
- Free Rooms/Labs inventory (>= 1.5 hrs), Makeup Bookings, and Term Archives
"""

import os
import json
from file_io import atomic_write_json as _atomic_write_json_impl, atomic_save_openpyxl

def _atomic_write_json(path: str, payload) -> None:
    _atomic_write_json_impl(path, payload)
import copy
from datetime import date, timedelta
from typing import List, Dict, Tuple, Optional
import pandas as pd
import openpyxl
from models import Room, CourseSession, Assignment, DAYS, BLOCK_LABELS, VALID_LAB_PAIRS
from holidays_pk import get_holiday_map

DEPT_SHORT: Dict[str, str] = {
    "Computing": "CS",
    "Business Administration": "BUS",
    "Pharmacy": "PHARM",
    "Nursing": "BSN",
    "Allied Health Sciences": "AHS",
    "Social Sciences": "SS",
    "Fashion and Design": "FD",
    "Media Studies": "DMS",
}


# ----------------------------------------------------------------------------
# MASTER WORKBOOK I/O (ROOMS, FACULTY, COURSES)
# ----------------------------------------------------------------------------
def load_data(
    excel_path: str = "data/iqra_university_data.xlsx",
    semester: str = "Fall",
) -> Tuple[List[Room], List[CourseSession], Dict[str, List[str]]]:
    """Loads campus rooms, default course sessions (Fall/Spring/Summer), and faculty."""
    df_rooms = pd.read_excel(excel_path, sheet_name="Rooms")
    df_fac = pd.read_excel(excel_path, sheet_name="Faculty")
    sem_low = semester.lower()
    sheet = "Courses_Spring" if sem_low == "spring" else "Courses_Fall"
    df_courses = pd.read_excel(excel_path, sheet_name=sheet)

    rooms = [
        Room(
            name=str(r["Room"]).strip(),
            room_type=str(r["Type"]).strip(),
            capacity=int(r["Capacity"]),
        )
        for _, r in df_rooms.iterrows()
    ]

    faculty_by_dept: Dict[str, List[str]] = {}
    for _, f in df_fac.iterrows():
        dept = str(f["Department"]).strip()
        tname = str(f["Teacher"]).strip()
        faculty_by_dept.setdefault(dept, []).append(tname)

    sessions: List[CourseSession] = []
    for _, c in df_courses.iterrows():
        n_sess = int(c["SessionsPerWeek"])
        for sn in range(1, n_sess + 1):
            sessions.append(
                CourseSession(
                    session_id=f"{c['CourseID']}_S{sn}",
                    course_id=str(c["CourseID"]),
                    course_code=str(c["CourseCode"]),
                    course_name=str(c["CourseName"]),
                    department=str(c["Department"]),
                    section=str(c["Section"]),
                    student_group=str(c["StudentGroup"]),
                    level=str(c["Level"]),
                    room_type=str(c["RoomType"]),
                    blocks_needed=int(c["BlocksPerSession"]),
                    class_size=int(c["ClassSize"]),
                    session_num=sn,
                    is_combined=bool(c.get("IsCombined", False)),
                    preferred_teacher=""
                    if pd.isna(c.get("PreferredTeacher", ""))
                    else str(c.get("PreferredTeacher", "")).strip(),
                    degree=str(c.get("Degree", "")),
                    semester_num=str(c.get("Semester", "")),
                )
            )
    return rooms, sessions, faculty_by_dept


def _save_sheet_atomic(excel_path: str, sheet_name: str, df_new: pd.DataFrame) -> None:
    """Safely updates a single sheet in iqra_university_data.xlsx without BadZipFile errors."""
    all_sheets = pd.read_excel(excel_path, sheet_name=None)
    all_sheets[sheet_name] = df_new
    wb = openpyxl.Workbook()
    first = True
    for sname, df_s in all_sheets.items():
        ws = wb.active if first else wb.create_sheet(title=sname)
        ws.title = sname
        first = False
        cols = list(df_s.columns)
        for ci, c in enumerate(cols, 1):
            ws.cell(1, ci, str(c))
        for ri, row in enumerate(df_s.itertuples(index=False), 2):
            for ci, val in enumerate(row, 1):
                ws.cell(ri, ci, "" if pd.isna(val) else val)
    atomic_save_openpyxl(wb, excel_path)


def add_room_to_workbook(
    excel_path: str,
    room_name: str,
    room_type: str,
    capacity: int,
) -> bool:
    df_rooms = pd.read_excel(excel_path, sheet_name="Rooms")
    r_clean = room_name.strip()
    if not r_clean:
        return False
    if r_clean.lower() in [str(x).strip().lower() for x in df_rooms["Room"]]:
        return False
    new_row = pd.DataFrame([{"Room": r_clean, "Type": room_type, "Capacity": int(capacity)}])
    df_updated = pd.concat([df_rooms, new_row], ignore_index=True)
    _save_sheet_atomic(excel_path, "Rooms", df_updated)
    return True


def remove_room_from_workbook(excel_path: str, room_name: str) -> bool:
    """Removes a Lecture Room, Lab, or Studio from the Rooms sheet."""
    df_rooms = pd.read_excel(excel_path, sheet_name="Rooms")
    r_clean = room_name.strip().lower()
    mask = df_rooms["Room"].astype(str).str.strip().str.lower() != r_clean
    if mask.sum() == len(df_rooms):
        return False
    _save_sheet_atomic(excel_path, "Rooms", df_rooms[mask].reset_index(drop=True))
    return True


def add_faculty_to_workbook(
    excel_path: str,
    department: str,
    teacher_name: str,
    faculty_type: str = "Permanent",
    email: str = "",
) -> bool:
    df_fac = pd.read_excel(excel_path, sheet_name="Faculty")
    t_clean = teacher_name.strip()
    if not t_clean:
        return False
    dup = (
        (df_fac["Department"].astype(str).str.strip() == department)
        & (df_fac["Teacher"].astype(str).str.strip().str.lower() == t_clean.lower())
    )
    if dup.any():
        return False
    src_val = "Visiting Faculty" if str(faculty_type).strip().lower().startswith("visit") else "Permanent Faculty"
    row_dict = {"Teacher": t_clean, "Department": department}
    if "Email" in df_fac.columns:
        row_dict["Email"] = str(email or "").strip()
    if "Source" in df_fac.columns:
        row_dict["Source"] = src_val
    new_row = pd.DataFrame([row_dict])
    df_updated = pd.concat([df_fac, new_row], ignore_index=True)
    _save_sheet_atomic(excel_path, "Faculty", df_updated)
    return True


def load_faculty_details(excel_path: str = "data/iqra_university_data.xlsx") -> List[Dict]:
    """Returns full faculty list with Permanent / Visiting classification."""
    df_fac = pd.read_excel(excel_path, sheet_name="Faculty")
    out = []
    for _, r in df_fac.iterrows():
        tname = str(r.get("Teacher", "")).strip()
        dept = str(r.get("Department", "")).strip()
        if not tname:
            continue
        src = "" if pd.isna(r.get("Source", "")) else str(r.get("Source", "")).strip()
        email = "" if pd.isna(r.get("Email", "")) else str(r.get("Email", "")).strip()
        ftype = "Visiting" if "visit" in src.lower() else "Permanent"
        out.append({
            "teacher": tname,
            "department": dept,
            "email": email,
            "faculty_type": ftype,
            "source": src or "Department Directory",
        })
    return out


def remove_faculty_from_workbook(
    excel_path: str,
    department: str,
    teacher_name: str,
) -> bool:
    """Removes a faculty member from a specific department in the Faculty sheet."""
    df_fac = pd.read_excel(excel_path, sheet_name="Faculty")
    t_clean = teacher_name.strip().lower()
    keep = ~(
        (df_fac["Department"].astype(str).str.strip() == department)
        & (df_fac["Teacher"].astype(str).str.strip().str.lower() == t_clean)
    )
    if keep.sum() == len(df_fac):
        return False
    _save_sheet_atomic(excel_path, "Faculty", df_fac[keep].reset_index(drop=True))
    return True


# ----------------------------------------------------------------------------
# CURRICULUM CATALOG + CURRICULUM VERSIONING (OLD VS NEW BATCHES)
# ----------------------------------------------------------------------------
VERSIONS_PATH = "data/curriculum_versions.json"


def load_catalog(catalog_path: str = "data/curriculum_catalog.json") -> Dict:
    with open(catalog_path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_catalog(catalog: Dict, catalog_path: str = "data/curriculum_catalog.json") -> None:
    os.makedirs(os.path.dirname(catalog_path) or ".", exist_ok=True)
    _atomic_write_json(catalog_path, catalog)


def add_course_to_catalog(
    catalog: Dict,
    department: str,
    degree: str,
    semester_str: str,
    code: str,
    title: str,
    credits: str = "3+0",
    room_type: str = "Lecture",
    level: str = "UG/MS",
    sections_override: int = 0,
    catalog_path: str = "data/curriculum_catalog.json",
) -> Dict:
    catalog.setdefault(department, {}).setdefault(degree, {}).setdefault(str(semester_str), [])
    entry = {
        "code": code.strip().upper(),
        "title": title.strip(),
        "credits": credits.strip(),
        "room_type": room_type,
        "level": level,
        "sections_override": int(sections_override),
    }
    catalog[department][degree][str(semester_str)].append(entry)
    save_catalog(catalog, catalog_path)
    return catalog


def remove_course_from_catalog(
    catalog: Dict,
    department: str,
    degree: str,
    semester_str: str,
    course_code: str,
    catalog_path: str = "data/curriculum_catalog.json",
) -> Tuple[Dict, bool]:
    """Removes a course by code from a specific Degree & Semester."""
    crs_list = catalog.get(department, {}).get(degree, {}).get(str(semester_str), [])
    target = course_code.strip().upper()
    new_list = [c for c in crs_list if str(c.get("code", "")).strip().upper() != target]
    if len(new_list) == len(crs_list):
        return catalog, False
    catalog[department][degree][str(semester_str)] = new_list
    save_catalog(catalog, catalog_path)
    return catalog, True


def load_curriculum_versions() -> Dict:
    """
    Stores named curriculum versions per Degree so Continuing/Old Batch students
    can keep their original curriculum while New Intake students use an updated one.
    Structure: { "Dept||Degree": { "active_new": "2026 New Intake", "versions": { "ver_name": {sem_str: [courses]} } } }
    """
    if os.path.exists(VERSIONS_PATH):
        with open(VERSIONS_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_curriculum_versions(vdata: Dict) -> None:
    os.makedirs(os.path.dirname(VERSIONS_PATH) or ".", exist_ok=True)
    _atomic_write_json(VERSIONS_PATH, vdata)


def clone_curriculum_version(
    catalog: Dict,
    department: str,
    degree: str,
    version_name: str,
    apply_to_batch: str = "New Intake (Sem 1-2)",
) -> Tuple[bool, str]:
    """Saves a snapshot/version of a degree's curriculum (e.g., Old Batch 2024 vs New Batch 2026)."""
    vname = version_name.strip()
    if not vname:
        return False, "Version name is required."
    vdata = load_curriculum_versions()
    dkey = f"{department}||{degree}"
    entry = vdata.setdefault(dkey, {"versions": {}})
    # Auto-archive the original catalog as "Legacy / Old Batch" if first time
    if not entry["versions"]:
        entry["versions"]["Legacy / Old Batch Curriculum"] = {
            "batch_scope": "Continuing / Old Students",
            "semesters": copy.deepcopy(catalog[department][degree]),
        }
    entry["versions"][vname] = {
        "batch_scope": apply_to_batch,
        "semesters": copy.deepcopy(catalog[department][degree]),
    }
    save_curriculum_versions(vdata)
    return True, f"Saved curriculum version '{vname}' ({apply_to_batch}) while preserving Old Batch curriculum."


def restore_curriculum_version(
    catalog: Dict,
    department: str,
    degree: str,
    version_name: str,
    catalog_path: str = "data/curriculum_catalog.json",
) -> Tuple[Dict, bool]:
    """Sets active curriculum version and syncs active catalog."""
    vdata = load_curriculum_versions()
    dkey = f"{department}||{degree}"
    ver = vdata.get(dkey, {}).get("versions", {}).get(version_name)
    if not ver:
        return catalog, False
    vdata[dkey]["active_version"] = version_name
    save_curriculum_versions(vdata)
    catalog.setdefault(department, {})[degree] = copy.deepcopy(ver["semesters"])
    save_catalog(catalog, catalog_path)
    return catalog, True


def get_degree_versions_map(catalog: Dict, vdata: Optional[Dict] = None) -> Dict:
    """Ensures every degree in catalog has structured curriculum versions (2017, 2023, 2025, 2026)."""
    vd = vdata if vdata is not None else load_curriculum_versions()
    changed = False
    for dept, degs in catalog.items():
        for deg, sems in degs.items():
            dkey = f"{dept}||{deg}"
            if dkey not in vd or not vd[dkey].get("versions"):
                vd[dkey] = {
                    "active_version": "2025",
                    "versions": {
                        yr: {
                            "year": yr,
                            "label": f"{yr} Curriculum",
                            "batch_scope": f"{yr} Batch",
                            "semesters": copy.deepcopy(sems),
                        }
                        for yr in ("2017", "2023", "2025", "2026")
                    },
                }
                changed = True
    if changed:
        save_curriculum_versions(vd)
    return vd


# ----------------------------------------------------------------------------
# SECTION PLANS & CONFIRMATIONS (FALL, SPRING, SUMMER)
# ----------------------------------------------------------------------------
def plan_file_path(semester: str) -> str:
    return f"data/section_plan_{semester.lower()}.json"


def load_section_plan(semester: str, catalog: Dict, vdata: Optional[Dict] = None) -> Dict:
    """
    Loads multi-version section plan:
      plan[dept][degree][version_key][sem_str] = int
    Supports simultaneous offerings across multiple curriculum years (e.g. 2023 Sem 5-8 + 2025 Sem 1-4).
    Starts strictly at 0 sections for EVERY curriculum year & semester until explicitly created.
    """
    vd = get_degree_versions_map(catalog, vdata)
    path = plan_file_path(semester)
    saved: Dict = {}
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            saved = json.load(f)

    plan: Dict = {}
    for dept, degs in catalog.items():
        plan[dept] = {}
        for deg, base_sems in degs.items():
            dkey = f"{dept}||{deg}"
            vers = vd.get(dkey, {}).get("versions", {})
            saved_deg = saved.get(dept, {}).get(deg, {})
            # Detect legacy flat format { "1": 2, "2": 2 } vs new multi-version format { "2023": {"1": 2}, ... }
            is_legacy_flat = bool(saved_deg) and all(isinstance(v, (int, float)) for v in saved_deg.values())

            plan[dept][deg] = {}
            for ver_key, ver_obj in vers.items():
                v_sems = ver_obj.get("semesters", base_sems)
                plan[dept][deg][ver_key] = {}
                for s_str in v_sems:
                    if is_legacy_flat:
                        val = int(saved_deg.get(str(s_str), 0)) if ver_key == "2025" else 0
                    else:
                        val = int(saved_deg.get(ver_key, {}).get(str(s_str), 0))
                    plan[dept][deg][ver_key][str(s_str)] = val
    return plan


def save_section_plan(semester: str, plan: Dict) -> None:
    path = plan_file_path(semester)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    _atomic_write_json(path, plan)


def reset_section_plan(semester: str, catalog: Dict) -> Dict:
    vd = get_degree_versions_map(catalog)
    fresh: Dict = {}
    for dept, degs in catalog.items():
        fresh[dept] = {}
        for deg, base_sems in degs.items():
            vers = vd.get(f"{dept}||{deg}", {}).get("versions", {})
            fresh[dept][deg] = {
                vk: {str(s): 0 for s in vobj.get("semesters", base_sems)}
                for vk, vobj in vers.items()
            }
    save_section_plan(semester, fresh)
    save_confirmations(semester, {"departments": [], "degrees": {}})
    return fresh


def confirmation_file_path(semester: str) -> str:
    return f"data/confirmations_{semester.lower()}.json"


def load_confirmations(semester: str) -> Dict:
    path = confirmation_file_path(semester)
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"departments": [], "degrees": {}}


def save_confirmations(semester: str, conf: Dict) -> None:
    path = confirmation_file_path(semester)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    _atomic_write_json(path, conf)


def _short_degree(deg: str) -> str:
    words = [
        w for w in deg.replace("(", "").replace(")", "").split()
        if w.lower() not in ("of", "in", "and", "&", "the")
    ]
    if len(words) <= 2:
        return "".join(w[:4].upper() for w in words)
    return "".join(w[0].upper() for w in words[:5])


def build_sessions_from_plan(
    catalog: Dict,
    section_plan: Dict,
    dept_filter: str = "All",
    versions_data: Optional[Dict] = None,
) -> List[CourseSession]:
    """
    Builds CourseSession objects across ALL active curriculum years (2017, 2023, 2025, 2026, etc.).
    Every session is tagged with its exact `curriculum_year` (e.g., '2023 Curriculum', '2025 Curriculum')
    and clash-safe cohort/section labels so multiple curriculum years can run simultaneously!
    """
    vd = get_degree_versions_map(catalog, versions_data)
    sessions: List[CourseSession] = []
    cid_counter = 1

    for dept, degs in catalog.items():
        if dept_filter != "All" and dept != dept_filter:
            continue
        dept_plan = section_plan.get(dept, {})
        for deg, base_sems in degs.items():
            deg_plan = dept_plan.get(deg, {})
            if not deg_plan:
                continue
            deg_code = _short_degree(deg)
            dkey = f"{dept}||{deg}"
            vers = vd.get(dkey, {}).get("versions", {})

            # Support both multi-version plan {ver_key: {sem_str: n}} and flat test plan {sem_str: n}
            is_flat = all(isinstance(v, (int, float)) for v in deg_plan.values())
            ver_iter = [("2025", base_sems, deg_plan)] if is_flat else [
                (vk, vers.get(vk, {}).get("semesters", base_sems), sem_counts)
                for vk, sem_counts in deg_plan.items()
                if isinstance(sem_counts, dict)
            ]

            for ver_key, v_sems, sem_counts in ver_iter:
                curr_label = f"{ver_key} Curriculum" if "curriculum" not in str(ver_key).lower() else str(ver_key)
                short_yr = "".join(ch for ch in str(ver_key) if ch.isdigit()) or str(ver_key)[:4]
                for s_str, courses in v_sems.items():
                    base_sec = int(sem_counts.get(str(s_str), 0))
                    for c in courses:
                        raw_ov = c.get("sections_override", None)
                        if raw_ov is None or raw_ov == "" or int(raw_ov) == 0:
                            n_sec = base_sec
                        elif int(raw_ov) < 0:
                            n_sec = 0
                        else:
                            n_sec = int(raw_ov)
                        if n_sec <= 0:
                            continue
                        rtype = c["room_type"]
                        level = c["level"]
                        suffix = " LAB" if "Lab" in rtype else (" STUDIO" if rtype == "Studio" else "")
                        if level == "PhD":
                            n_sess, blks = 1, 1
                        elif rtype in ("Computer Lab", "Science/Health Lab", "Studio"):
                            n_sess, blks = 1, 2
                        else:
                            n_sess, blks = 2, 1

                        for sec_i in range(n_sec):
                            sec_letter = chr(ord("A") + sec_i)
                            student_group = f"{DEPT_SHORT.get(dept, dept[:3].upper())}-{deg_code}-{short_yr}-S{s_str}-{sec_letter}"
                            sec_label = f"{deg_code} [{short_yr}] S{s_str}-{sec_letter}{suffix}"
                            cid = f"P{cid_counter:05d}"
                            cid_counter += 1
                            for sn in range(1, n_sess + 1):
                                sessions.append(
                                    CourseSession(
                                        session_id=f"{cid}_S{sn}",
                                        course_id=cid,
                                        course_code=c["code"],
                                        course_name=f"{c['code']} - {c['title']}",
                                        department=dept,
                                        section=sec_label,
                                        student_group=student_group,
                                        level=level,
                                        room_type=rtype,
                                        blocks_needed=blks,
                                        class_size=45 if rtype == "Lecture" else 40,
                                        session_num=sn,
                                        is_combined=False,
                                        preferred_teacher="",
                                        degree=deg,
                                        semester_num=f"Semester {s_str}",
                                        curriculum_year=curr_label,
                                    )
                                )
    return sessions


# ----------------------------------------------------------------------------
# ACADEMIC CALENDAR CONFIG (FALL, SPRING, SUMMER) + PAKISTAN HOLIDAYS
# ----------------------------------------------------------------------------
def calendar_config_path(semester: str) -> str:
    return f"data/calendar_config_{semester.lower()}.json"


def _to_monday(d: date) -> date:
    return d - timedelta(days=d.weekday())


def compute_auto_calendar_dates(
    start_date: date,
    existing_cfg: Optional[Dict] = None,
    semester: str = "Fall",
) -> Dict:
    """
    Auto-calculates all semester milestones from a chosen Start Date.
    - Fall / Spring: 16 teaching weeks + 2 final exam weeks.
    - Summer: 8-week intensive term (Midterms Week 4, Finals Week 8).
    """
    base_mon = _to_monday(start_date)
    if semester.lower() == "summer":
        entry_test = base_mon - timedelta(days=9)
        new_comers = base_mon
        mid_start = base_mon + timedelta(weeks=3)
        mid_end = mid_start + timedelta(days=4)
        mid_result = mid_end + timedelta(days=5)
        teaching_end = base_mon + timedelta(weeks=7, days=4)
        final_start = base_mon + timedelta(weeks=8)
        final_end = final_start + timedelta(days=4)
        final_result = final_end + timedelta(days=7)
        new_sem = base_mon + timedelta(weeks=11)
    else:
        entry_test = base_mon - timedelta(days=16)
        new_comers = base_mon + timedelta(days=7)
        mid_start = base_mon + timedelta(weeks=8)
        mid_end = mid_start + timedelta(days=11)
        mid_result = mid_end + timedelta(days=10)
        teaching_end = base_mon + timedelta(weeks=15, days=4)
        final_start = base_mon + timedelta(weeks=16)
        final_end = final_start + timedelta(days=11)
        final_result = final_end + timedelta(days=10)
        new_sem = base_mon + timedelta(weeks=20)

    out = dict(existing_cfg or {})
    out.update({
        "entry_test_date": entry_test.isoformat(),
        "old_students_start": start_date.isoformat(),
        "new_comers_start": new_comers.isoformat(),
        "mid_start": mid_start.isoformat(),
        "mid_end": mid_end.isoformat(),
        "mid_result_date": mid_result.isoformat(),
        "teaching_end": teaching_end.isoformat(),
        "final_start": final_start.isoformat(),
        "final_end": final_end.isoformat(),
        "final_result_date": final_result.isoformat(),
        "new_sem_start": new_sem.isoformat(),
    })
    out.setdefault("phd_timing", "06:00 PM - 09:00 PM")
    out.setdefault("phd_mode", "Evening (06:00 PM - 09:00 PM)")
    return out


def default_calendar_config(semester: str) -> Dict:
    sem_low = semester.lower()
    if sem_low == "fall":
        return compute_auto_calendar_dates(date(2026, 9, 14), semester="Fall")
    if sem_low == "spring":
        return compute_auto_calendar_dates(date(2027, 2, 1), semester="Spring")
    return compute_auto_calendar_dates(date(2027, 6, 21), semester="Summer")


def load_calendar_config(semester: str) -> Dict:
    path = calendar_config_path(semester)
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return default_calendar_config(semester)


def save_calendar_config(semester: str, cfg: Dict) -> None:
    path = calendar_config_path(semester)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    _atomic_write_json(path, cfg)


def build_weekly_calendar_df(cal_cfg: Dict, num_weeks: int = 18) -> pd.DataFrame:
    """Builds the week-by-week master calendar with Pakistan & Eid Holidays flagged."""
    old_start = date.fromisoformat(cal_cfg["old_students_start"])
    new_start = date.fromisoformat(cal_cfg["new_comers_start"])
    mid_s = date.fromisoformat(cal_cfg["mid_start"])
    mid_e = date.fromisoformat(cal_cfg["mid_end"])
    fin_s = date.fromisoformat(cal_cfg["final_start"])
    fin_e = date.fromisoformat(cal_cfg["final_end"])
    entry_d = date.fromisoformat(cal_cfg["entry_test_date"])
    hmap = get_holiday_map()

    base_mon = _to_monday(old_start)
    rows = [
        {
            "Week": "Pre-Term",
            "Monday": entry_d.strftime("%d-%b-%Y"),
            "Tuesday": "-",
            "Wednesday": "-",
            "Thursday": "-",
            "Friday": "-",
            "Pakistan_Holidays": hmap.get(entry_d.isoformat(), "-"),
            "Academic_Status": f"Admissions Entry Test ({entry_d.strftime('%a, %d %b %Y')})",
        }
    ]

    for w in range(1, num_weeks + 1):
        mon = base_mon + timedelta(days=(w - 1) * 7)
        fri = mon + timedelta(days=4)
        status_tags = []
        if mon <= old_start <= fri:
            status_tags.append(f"Continuing Students Start ({old_start.strftime('%d %b')})")
        if mon <= new_start <= fri:
            status_tags.append(f"New Comers Start ({new_start.strftime('%d %b')})")
        if not (fri < mid_s or mon > mid_e):
            status_tags.append("Midterm Examinations")
        elif not (fri < fin_s or mon > fin_e):
            status_tags.append("Final Examinations")
        else:
            status_tags.append("Regular Teaching Classes")

        # Check all 7 days of this week for Pakistan / Eid Holidays
        wk_hols = []
        for off in range(7):
            d_i = mon + timedelta(days=off)
            if d_i.isoformat() in hmap:
                wk_hols.append(f"{d_i.strftime('%d-%b')}: {hmap[d_i.isoformat()]}")

        rows.append({
            "Week": f"Week {w}",
            "Monday": (mon + timedelta(days=0)).strftime("%d-%b-%Y"),
            "Tuesday": (mon + timedelta(days=1)).strftime("%d-%b-%Y"),
            "Wednesday": (mon + timedelta(days=2)).strftime("%d-%b-%Y"),
            "Thursday": (mon + timedelta(days=3)).strftime("%d-%b-%Y"),
            "Friday": (mon + timedelta(days=4)).strftime("%d-%b-%Y"),
            "Pakistan_Holidays": " | ".join(wk_hols) if wk_hols else "-",
            "Academic_Status": " | ".join(status_tags),
        })

    mid_res_d = cal_cfg.get("mid_result_date", "")
    fin_res_d = cal_cfg.get("final_result_date", "")
    if mid_res_d:
        rows.append({
            "Week": "Milestone",
            "Monday": date.fromisoformat(mid_res_d).strftime("%d-%b-%Y"),
            "Tuesday": "-", "Wednesday": "-", "Thursday": "-", "Friday": "-",
            "Pakistan_Holidays": "-",
            "Academic_Status": f"Midterm Result Announcement ({mid_res_d})",
        })
    if fin_res_d:
        rows.append({
            "Week": "Post-Term",
            "Monday": date.fromisoformat(fin_res_d).strftime("%d-%b-%Y"),
            "Tuesday": "-", "Wednesday": "-", "Thursday": "-", "Friday": "-",
            "Pakistan_Holidays": "-",
            "Academic_Status": f"Final Result Announcement ({fin_res_d})",
        })
    return pd.DataFrame(rows)


def get_week_day_dates(cal_cfg: Dict, week_num: int = 1) -> Dict[int, str]:
    old_start = date.fromisoformat(cal_cfg["old_students_start"])
    mon = _to_monday(old_start) + timedelta(days=(week_num - 1) * 7)
    return {d: (mon + timedelta(days=d)).strftime("%d-%b-%Y") for d in range(5)}


# ----------------------------------------------------------------------------
# FREE ROOMS / LABS INVENTORY & MAKEUP CLASS BOOKINGS
# ----------------------------------------------------------------------------
def makeup_file_path(semester: str) -> str:
    return f"data/makeup_bookings_{semester.lower()}.json"


def load_makeup_bookings(semester: str) -> List[Dict]:
    path = makeup_file_path(semester)
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def save_makeup_bookings(semester: str, bookings: List[Dict]) -> None:
    path = makeup_file_path(semester)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    _atomic_write_json(path, bookings)


def compute_free_rooms_df(
    assignments: List[Assignment],
    rooms: List[Room],
    cal_cfg: Dict,
    week_num: int = 1,
    makeup_bookings: Optional[List[Dict]] = None,
) -> pd.DataFrame:
    occupied = set()
    for a in assignments:
        for b in a.blocks:
            occupied.add((a.day, b, a.room))

    week_dates = get_week_day_dates(cal_cfg, week_num=week_num)
    phd_lbl = cal_cfg.get("phd_timing", "06:00 PM - 09:00 PM")

    booked_set = set()
    for mb in (makeup_bookings or []):
        booked_set.add((mb.get("Date"), mb.get("Time"), mb.get("Room")))

    rows = []
    for d_idx, day_name in enumerate(DAYS):
        d_date = week_dates[d_idx]
        for b in [1, 2, 3, 4, 5, 6, 7]:
            t_lbl = phd_lbl if b == 7 else BLOCK_LABELS[b]
            dur = "3.0 Hours" if b == 7 else "1.5 Hours"
            for r in rooms:
                if (d_idx, b, r.name) not in occupied and (d_date, t_lbl, r.name) not in booked_set:
                    rows.append({
                        "Week": f"Week {week_num}",
                        "Date": d_date,
                        "Day": day_name,
                        "Time": t_lbl,
                        "Duration": dur,
                        "Room": r.name,
                        "RoomType": r.room_type,
                        "Capacity": r.capacity,
                        "Availability": "Available for Makeup / Extra Class",
                    })
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------
# TERM ARCHIVE / HISTORY (FALL, SPRING, SUMMER)
# ----------------------------------------------------------------------------
ARCHIVE_PATH = "data/term_archives.json"


def load_term_archives() -> List[Dict]:
    if os.path.exists(ARCHIVE_PATH):
        with open(ARCHIVE_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def save_term_archive_entry(entry: Dict) -> None:
    archives = load_term_archives()
    archives.insert(0, entry)
    os.makedirs(os.path.dirname(ARCHIVE_PATH) or ".", exist_ok=True)
    _atomic_write_json(ARCHIVE_PATH, archives)


# ----------------------------------------------------------------------------
# RELOAD EXPORTED EXCEL TIMETABLE (FOR PUBLIC VIEW OR STAGE-2 FACULTY EDIT)
# ----------------------------------------------------------------------------
def read_class_wise_smart(excel_source, sheet_name: str = "Class_Wise") -> pd.DataFrame:
    """
    Safely reads a timetable sheet whether Row 1 contains headers (legacy output)
    or Row 1 is a merged title banner and Row 2 contains headers (styled output).
    Also normalizes spaced header names (e.g., 'Week Date' -> 'Week_Date').
    """
    def _rewind():
        if hasattr(excel_source, "seek"):
            try:
                excel_source.seek(0)
            except Exception:
                pass

    _rewind()
    preview = pd.read_excel(excel_source, sheet_name=sheet_name, header=None, nrows=6)
    hdr_idx = 0
    for r_i in range(len(preview)):
        row_vals = {str(v).strip().lower().replace("_", " ") for v in preview.iloc[r_i].tolist() if not pd.isna(v)}
        if "department" in row_vals and ("coursecode" in row_vals or "course code" in row_vals or "day" in row_vals):
            hdr_idx = r_i
            break

    _rewind()
    df = pd.read_excel(excel_source, sheet_name=sheet_name, header=hdr_idx)
    rename_map = {}
    for col in df.columns:
        c_clean = str(col).strip()
        c_key = c_clean.lower().replace("_", " ")
        if c_key == "week date":
            rename_map[col] = "Week_Date"
        elif c_key == "course code":
            rename_map[col] = "CourseCode"
        elif c_key == "student group":
            rename_map[col] = "StudentGroup"
        elif c_key == "room type":
            rename_map[col] = "RoomType"
        elif c_key == "blocks needed":
            rename_map[col] = "BlocksNeeded"
        elif c_key == "department":
            rename_map[col] = "Department"
        elif c_key == "course":
            rename_map[col] = "Course"
        elif c_key == "degree":
            rename_map[col] = "Degree"
        elif c_key == "semester":
            rename_map[col] = "Semester"
        elif c_key == "section":
            rename_map[col] = "Section"
        elif c_key == "room":
            rename_map[col] = "Room"
        elif c_key == "teacher":
            rename_map[col] = "Teacher"
        elif c_key == "day":
            rename_map[col] = "Day"
        elif c_key == "time":
            rename_map[col] = "Time"
        elif c_key == "level":
            rename_map[col] = "Level"
        elif c_key in ("curriculum", "curriculum year", "curriculum_year"):
            rename_map[col] = "Curriculum"
        else:
            rename_map[col] = c_clean
    df = df.rename(columns=rename_map)
    df = df.loc[:, ~df.columns.astype(str).str.startswith("Unnamed:")].copy()
    df = df.dropna(how="all").reset_index(drop=True)
    return df


def load_assignments_from_excel(excel_source) -> List[Assignment]:
    df = read_class_wise_smart(excel_source, sheet_name="Class_Wise")
    day_to_idx = {d: i for i, d in enumerate(DAYS)}

    time_map = {}
    for b, lbl in BLOCK_LABELS.items():
        time_map[lbl] = (b, 1)
    for b1, b2 in VALID_LAB_PAIRS:
        s = BLOCK_LABELS[b1].split(" - ")[0]
        e = BLOCK_LABELS[b2].split(" - ")[1]
        time_map[f"{s} - {e}"] = (b1, 2)

    assignments: List[Assignment] = []
    seen_course_count: Dict[Tuple[str, str, str, str], int] = {}

    for _, row in df.iterrows():
        day_str = str(row["Day"]).strip()
        day_idx = day_to_idx.get(day_str, 0)
        t_str = str(row["Time"]).strip()
        start_block, blocks_needed = time_map.get(t_str, (7, 1) if "PM" in t_str or "06:00" in t_str else (1, 1))

        code = str(row["CourseCode"]).strip()
        cname = str(row["Course"]).strip()
        sec = str(row["Section"]).strip()
        grp = str(row["StudentGroup"]).strip()
        ckey = (code, cname, sec, grp)
        seen_course_count[ckey] = seen_course_count.get(ckey, 0) + 1
        sn = seen_course_count[ckey]
        cid = f"EX_{code}_{abs(hash(cname)) % 100000}_{sec}_{grp}"

        sess = CourseSession(
            session_id=f"{cid}_S{sn}",
            course_id=cid,
            course_code=code,
            course_name=str(row["Course"]).strip(),
            department=str(row["Department"]).strip(),
            section=sec,
            student_group=grp,
            level=str(row.get("Level", "UG/MS")).strip(),
            room_type=str(row.get("RoomType", "Lecture")).strip(),
            blocks_needed=blocks_needed,
            class_size=45 if str(row.get("RoomType", "Lecture")) == "Lecture" else 40,
            session_num=sn,
            degree=str(row.get("Degree", row["Department"])).strip(),
            semester_num=str(row.get("Semester", "-")).strip(),
            curriculum_year=str(row.get("Curriculum", "")).strip(),
        )
        teacher = str(row.get("Teacher", "TBD")).strip()
        if teacher.lower() == "nan" or not teacher:
            teacher = "TBD"

        assignments.append(
            Assignment(
                session=sess,
                day=day_idx,
                start_block=start_block,
                room=str(row["Room"]).strip(),
                teacher=teacher,
            )
        )
    return assignments


def remove_curriculum_version(
    department: str,
    degree: str,
    version_name: str,
) -> Tuple[bool, str]:
    """Deletes a saved curriculum version snapshot."""
    vdata = load_curriculum_versions()
    dkey = f"{department}||{degree}"
    vers = vdata.get(dkey, {}).get("versions", {})
    if version_name not in vers:
        return False, "Version not found."
    del vers[version_name]
    save_curriculum_versions(vdata)
    return True, f"Removed curriculum version '{version_name}'."


def remove_makeup_booking(semester: str, index: int) -> Tuple[bool, str]:
    """Cancels / removes an approved makeup class booking by list index."""
    bookings = load_makeup_bookings(semester)
    if index < 0 or index >= len(bookings):
        return False, "Booking not found."
    removed = bookings.pop(index)
    save_makeup_bookings(semester, bookings)
    return True, f"Removed makeup booking for {removed.get('Course_Section', 'class')} ({removed.get('Room', '')})."


def remove_term_archive_entry(index: int) -> Tuple[bool, str]:
    """Removes a saved term archive history record by index."""
    archives = load_term_archives()
    if index < 0 or index >= len(archives):
        return False, "Archive entry not found."
    removed = archives.pop(index)
    os.makedirs(os.path.dirname(ARCHIVE_PATH) or ".", exist_ok=True)
    _atomic_write_json(ARCHIVE_PATH, archives)
    return True, f"Removed archive entry ({removed.get('semester', '')} - {removed.get('saved_at', '')})."


# ----------------------------------------------------------------------------
# ACTIVE GENERATED SCHEDULE TRACKER (PREVENTS GHOST-LOADING SAMPLE OUTPUT FILES)
# ----------------------------------------------------------------------------
ACTIVE_SCHEDULE_META_PATH = "data/active_schedule_meta.json"


def load_active_schedule_meta() -> Dict:
    """Returns dict of {semester: {file, generated_at, scope}} actually generated by Admin."""
    if os.path.exists(ACTIVE_SCHEDULE_META_PATH):
        with open(ACTIVE_SCHEDULE_META_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def set_active_schedule_meta(
    semester: str,
    excel_path: str,
    scope: str = "All",
    stats: Optional[Dict] = None,
) -> None:
    meta = load_active_schedule_meta()
    entry = {
        "file": excel_path,
        "scope": scope,
        "generated_at": date.today().isoformat(),
    }
    if stats:
        entry["stats"] = {
            "algorithm": stats.get("algorithm", "Auto"),
            "scheduled": int(stats.get("scheduled", 0)),
            "total": int(stats.get("total", 0)),
            "unscheduled": int(stats.get("unscheduled", 0)),
            "repaired": int(stats.get("repaired", 0)),
            "clashes": int(stats.get("verified_clashes", stats.get("clashes", 0))),
            "comfort_cost": int(stats.get("comfort_cost", 0)),
            "time_sec": float(stats.get("time_sec", 0.0)),
            "unscheduled_details": stats.get("unscheduled_details", [])[:50],
        }
    meta[semester] = entry
    _atomic_write_json(ACTIVE_SCHEDULE_META_PATH, meta)


def clear_active_schedule_meta(semester: str) -> None:
    meta = load_active_schedule_meta()
    if semester in meta:
        del meta[semester]
        _atomic_write_json(ACTIVE_SCHEDULE_META_PATH, meta)


def set_course_section_override(
    catalog: Dict,
    department: str,
    degree: str,
    semester_str: str,
    course_code: str,
    course_index: Optional[int],
    sections_override: int,
    catalog_path: str = "data/curriculum_catalog.json",
) -> Tuple[Dict, bool, str]:
    """
    Sets per-course section override:
      > 0 : explicit section count for this specific course (e.g., 3 sections A, B, C)
      = 0 : inherit semester default section count
      = -1: explicitly 0 sections (skip this course this term)
    """
    crs_list = catalog.get(department, {}).get(degree, {}).get(str(semester_str), [])
    target = None
    if course_index is not None and 0 <= course_index < len(crs_list):
        target = crs_list[course_index]
    else:
        cc = course_code.strip().upper()
        for c in crs_list:
            if str(c.get("code", "")).strip().upper() == cc:
                target = c
                break
    if target is None:
        return catalog, False, f"Course '{course_code}' not found in Semester {semester_str}."
    val = int(sections_override)
    if val == 0:
        target.pop("sections_override", None)
    else:
        target["sections_override"] = max(-1, min(15, val))
    save_catalog(catalog, catalog_path)
    lbl = "Semester Default" if val == 0 else ("0 (Skipped)" if val < 0 else f"{val} section(s)")
    return catalog, True, f"Updated {target['code']} ({target['title']}) -> {lbl}."


def apply_version_to_semesters(
    catalog: Dict,
    department: str,
    degree: str,
    version_name: str,
    semester_list: List[str],
    catalog_path: str = "data/curriculum_catalog.json",
) -> Tuple[Dict, bool, str]:
    """
    Applies a saved Curriculum Version ONLY to selected semesters
    (e.g., Semesters 1-4 = New HEC 2025 Intake, Semesters 5-8 = Old Batch Curriculum).
    """
    vdata = load_curriculum_versions()
    dkey = f"{department}||{degree}"
    ver = vdata.get(dkey, {}).get("versions", {}).get(version_name)
    if not ver:
        return catalog, False, f"Curriculum version '{version_name}' not found."
    ver_sems = ver.get("semesters", {})
    deg_cat = catalog.setdefault(department, {}).setdefault(degree, {})
    applied = []
    for s in semester_list:
        s_str = str(s)
        if s_str in ver_sems:
            deg_cat[s_str] = copy.deepcopy(ver_sems[s_str])
            applied.append(s_str)
    if not applied:
        return catalog, False, "None of the selected semesters exist in that curriculum version."
    ver_entry = vdata.setdefault(dkey, {"versions": {}})
    sem_map = ver_entry.setdefault("semester_mapping", {})
    for s_str in applied:
        sem_map[s_str] = version_name
    save_curriculum_versions(vdata)
    save_catalog(catalog, catalog_path)
    return catalog, True, f"Applied '{version_name}' to Semester(s) {', '.join(applied)} of {degree}."


def add_course_to_version(
    catalog: Dict,
    department: str,
    degree: str,
    version_key: str,
    semester_str: str,
    code: str,
    title: str,
    credits: str = "3+0",
    room_type: str = "Lecture",
    level: str = "UG/MS",
    sections_override: int = 0,
    include_lab: bool = False,
    lab_room_type: str = "Computer Lab",
    catalog_path: str = "data/curriculum_catalog.json",
) -> Tuple[bool, str]:
    vd = get_degree_versions_map(catalog)
    dkey = f"{department}||{degree}"
    ver = vd.get(dkey, {}).get("versions", {}).get(version_key)
    if not ver:
        return False, f"Curriculum '{version_key}' not found for {degree}."
    sems = ver.setdefault("semesters", {})
    crs_list = sems.setdefault(str(semester_str), [])
    clean_code = code.strip().upper()
    clean_title = title.strip()
    if any(str(c.get("code", "")).strip().upper() == clean_code for c in crs_list):
        return False, f"Course code '{clean_code}' already exists in Semester {semester_str} ({version_key} Curriculum). Please use a unique code."

    crs_list.append({
        "code": clean_code,
        "title": clean_title,
        "credits": credits.strip(),
        "room_type": room_type,
        "level": level,
        "sections_override": int(sections_override),
    })
    added_note = f"{clean_code} — {clean_title}"

    if include_lab and room_type == "Lecture":
        lab_code = f"{clean_code}L"
        if not any(str(c.get("code", "")).strip().upper() == lab_code for c in crs_list):
            crs_list.append({
                "code": lab_code,
                "title": f"{clean_title} (Lab)",
                "credits": "0+1",
                "room_type": lab_room_type if lab_room_type in ("Computer Lab", "Science/Health Lab", "Studio") else "Computer Lab",
                "level": level,
                "sections_override": int(sections_override),
            })
            added_note += f" + {lab_code} (Lab)"

    save_curriculum_versions(vd)
    if vd[dkey].get("active_version") == version_key:
        catalog[department][degree] = copy.deepcopy(sems)
        save_catalog(catalog, catalog_path)
    return True, f"Added {added_note} to {version_key} Curriculum (Semester {semester_str})."


def update_course_in_version(
    catalog: Dict,
    department: str,
    degree: str,
    version_key: str,
    semester_str: str,
    course_index: Optional[int],
    old_code: str,
    new_code: str,
    new_title: str,
    new_credits: str = "3+0",
    new_room_type: str = "Lecture",
    new_level: str = "UG/MS",
    catalog_path: str = "data/curriculum_catalog.json",
) -> Tuple[bool, str]:
    """
    Edits/customizes any existing course (e.g., renaming an Elective / Domain Elective
    with a custom Course Code, Title, Credits, Room Type, and Level) while preserving
    its per-course section override and enforcing unique codes per semester.
    """
    vd = get_degree_versions_map(catalog)
    dkey = f"{department}||{degree}"
    ver = vd.get(dkey, {}).get("versions", {}).get(version_key)
    if not ver:
        return False, f"Curriculum '{version_key}' not found for {degree}."
    crs_list = ver.get("semesters", {}).get(str(semester_str), [])
    target_idx = None
    if course_index is not None and 0 <= course_index < len(crs_list):
        target_idx = course_index
    else:
        oc = old_code.strip().upper()
        for i, c in enumerate(crs_list):
            if str(c.get("code", "")).strip().upper() == oc:
                target_idx = i
                break
    if target_idx is None:
        return False, f"Course '{old_code}' not found in Semester {semester_str} ({version_key} Curriculum)."

    nc = new_code.strip().upper()
    nt = new_title.strip()
    if not nc or not nt:
        return False, "Both Course Code and Course Title are required."

    # Check code uniqueness against all OTHER courses in the same semester
    for i, c in enumerate(crs_list):
        if i != target_idx and str(c.get("code", "")).strip().upper() == nc:
            return False, f"Another course in Semester {semester_str} already uses code '{nc}'. Please choose a unique code."

    target = crs_list[target_idx]
    prev_code = target.get("code", "")
    target["code"] = nc
    target["title"] = nt
    target["credits"] = new_credits.strip() or "3+0"
    target["room_type"] = new_room_type.strip() or "Lecture"
    target["level"] = new_level.strip() or "UG/MS"

    save_curriculum_versions(vd)
    if vd[dkey].get("active_version") == version_key:
        catalog[department][degree] = copy.deepcopy(ver["semesters"])
        save_catalog(catalog, catalog_path)
    return True, f"Updated {prev_code} -> {nc} — {nt} in {version_key} Curriculum (Semester {semester_str})."


def remove_course_from_version(
    catalog: Dict,
    department: str,
    degree: str,
    version_key: str,
    semester_str: str,
    course_code: str,
    catalog_path: str = "data/curriculum_catalog.json",
) -> Tuple[bool, str]:
    vd = get_degree_versions_map(catalog)
    dkey = f"{department}||{degree}"
    ver = vd.get(dkey, {}).get("versions", {}).get(version_key)
    if not ver:
        return False, f"Curriculum '{version_key}' not found."
    crs_list = ver.get("semesters", {}).get(str(semester_str), [])
    target = course_code.strip().upper()
    new_list = [c for c in crs_list if str(c.get("code", "")).strip().upper() != target]
    if len(new_list) == len(crs_list):
        return False, f"Course '{course_code}' not found in {version_key} Curriculum (Semester {semester_str})."
    ver["semesters"][str(semester_str)] = new_list
    save_curriculum_versions(vd)
    if vd[dkey].get("active_version") == version_key:
        catalog[department][degree] = copy.deepcopy(ver["semesters"])
        save_catalog(catalog, catalog_path)
    return True, f"Removed {target} from {version_key} Curriculum (Semester {semester_str})."


def set_course_section_override_in_version(
    catalog: Dict,
    department: str,
    degree: str,
    version_key: str,
    semester_str: str,
    course_code: str,
    course_index: Optional[int],
    sections_override: int,
    catalog_path: str = "data/curriculum_catalog.json",
) -> Tuple[bool, str]:
    vd = get_degree_versions_map(catalog)
    dkey = f"{department}||{degree}"
    ver = vd.get(dkey, {}).get("versions", {}).get(version_key)
    if not ver:
        return False, f"Curriculum '{version_key}' not found."
    crs_list = ver.get("semesters", {}).get(str(semester_str), [])
    target = None
    if course_index is not None and 0 <= course_index < len(crs_list):
        target = crs_list[course_index]
    else:
        cc = course_code.strip().upper()
        for c in crs_list:
            if str(c.get("code", "")).strip().upper() == cc:
                target = c
                break
    if target is None:
        return False, f"Course '{course_code}' not found in {version_key} Curriculum."
    val = int(sections_override)
    if val == 0:
        target.pop("sections_override", None)
    else:
        target["sections_override"] = max(-1, min(15, val))
    save_curriculum_versions(vd)
    if vd[dkey].get("active_version") == version_key:
        catalog[department][degree] = copy.deepcopy(ver["semesters"])
        save_catalog(catalog, catalog_path)
    lbl = "Semester Default" if val == 0 else ("0 (Skipped)" if val < 0 else f"{val} section(s)")
    return True, f"[{version_key} Curriculum] Updated {target['code']} -> {lbl}."
