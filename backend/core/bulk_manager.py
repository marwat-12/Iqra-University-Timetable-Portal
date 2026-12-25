import re
import pandas as pd
from typing import Dict

DEPT_PREFIX = {
    "Computing": "CS",
    "Business Administration": "MSD",
    "Pharmacy": "DPD",
    "Nursing": "DND",
    "Allied Health Sciences": "AHS",
    "Social Sciences": "SS",
    "Fashion and Design": "FD",
    "Media Studies": "DMS",
}

def extract_year_label(course_code: str, level: str) -> str:
    if str(level).strip() == "PhD":
        return "PhD"
    m = re.search(r"(\d)", str(course_code))
    d = m.group(1) if m else "1"
    if d in ("5", "6", "7"):
        return "MS"
    if d in ("1", "2", "3", "4"):
        return f"Year {d}"
    return "Year 1"

def rebuild_student_groups(df: pd.DataFrame) -> pd.DataFrame:
    """Assigns clean clash-safe StudentGroup cohorts after any bulk section update."""
    groups = []
    group_load = {}
    for _, row in df.iterrows():
        code = str(row["CourseCode"])
        sec = str(row["Section"]).replace(" LAB", "").replace(" STUDIO", "").strip()
        m = re.search(r"(\d)", code)
        yr = m.group(1) if m else "1"
        is_phd = str(row["Level"]).strip() == "PhD"
        if is_phd:
            cohort, cap = "PhD", 4
        elif yr in ("5", "6", "7"):
            cohort, cap = "MS", 12
        elif yr in ("1", "2", "3", "4"):
            cohort, cap = f"Y{yr}", 14
        else:
            cohort, cap = "Y1", 14

        base = f"{str(row['Department'])[:3].upper()}-{sec}-{cohort}"
        needed = int(row["SessionsPerWeek"]) * int(row["BlocksPerSession"])
        sub = 1
        while True:
            gname = f"{base}-G{sub}" if sub > 1 else base
            if group_load.get(gname, 0) + needed <= cap:
                group_load[gname] = group_load.get(gname, 0) + needed
                groups.append(gname)
                break
            sub += 1
    out = df.copy()
    out["StudentGroup"] = groups
    return out

def apply_bulk_sections_by_dept(df_courses: pd.DataFrame, dept_section_counts: Dict[str, int]) -> pd.DataFrame:
    """
    Rebuilds sections in bulk for all courses in departments specified in dept_section_counts.
    Each unique (Department, CourseName) gets N sections: A, B, C...
    """
    new_rows = []
    templates = df_courses.drop_duplicates(subset=["Department", "CourseName", "RoomType"], keep="first")
    counter = 1
    for _, tpl in templates.iterrows():
        dept = str(tpl["Department"])
        n_sec = max(1, min(10, int(dept_section_counts.get(dept, 1))))
        prefix = DEPT_PREFIX.get(dept, str(tpl["Section"]).split()[0] if str(tpl["Section"]).strip() else "GEN")
        rtype = str(tpl["RoomType"])
        suffix = " LAB" if "Lab" in rtype else (" STUDIO" if rtype == "Studio" else "")

        for i in range(n_sec):
            letter = chr(ord("A") + i)
            r = tpl.copy()
            r["CourseID"] = f"C{counter:04d}"
            r["Section"] = f"{prefix} {letter}{suffix}"
            new_rows.append(r)
            counter += 1

    df_out = pd.DataFrame(new_rows)
    return rebuild_student_groups(df_out)

def apply_bulk_sections_by_filter(
    df_courses: pd.DataFrame,
    department: str,
    year_filter: str,
    num_sections: int,
) -> pd.DataFrame:
    """Sets section count for all courses matching (department, year_filter) in one click."""
    df_work = df_courses.copy()
    df_work["_YearLabel"] = [extract_year_label(c, l) for c, l in zip(df_work["CourseCode"], df_work["Level"])]
    mask = (df_work["Department"] == department)
    if year_filter != "All Levels":
        mask = mask & (df_work["_YearLabel"] == year_filter)

    df_untouched = df_work[~mask].drop(columns=["_YearLabel"])
    df_target = df_work[mask].drop(columns=["_YearLabel"])

    if df_target.empty:
        return df_courses

    templates = df_target.drop_duplicates(subset=["Department", "CourseName", "RoomType"], keep="first")
    prefix = DEPT_PREFIX.get(department, "GEN")
    new_rows = []
    n_sec = max(1, min(10, int(num_sections)))
    idx = 1
    for _, tpl in templates.iterrows():
        rtype = str(tpl["RoomType"])
        suffix = " LAB" if "Lab" in rtype else (" STUDIO" if rtype == "Studio" else "")
        for i in range(n_sec):
            letter = chr(ord("A") + i)
            r = tpl.copy()
            r["CourseID"] = f"{tpl['CourseCode']}_{department[:2].upper()}_{letter}_{idx}"
            r["Section"] = f"{prefix} {letter}{suffix}"
            new_rows.append(r)
            idx += 1

    df_combined = pd.concat([df_untouched, pd.DataFrame(new_rows)], ignore_index=True)
    return rebuild_student_groups(df_combined)
