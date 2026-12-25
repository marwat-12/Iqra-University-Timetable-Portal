"""
exporter.py
-----------
Comprehensive, executive-grade Excel Exporter for Iqra University H-9 Campus.
Includes:
  1. Executive_Summary     : Full KPI dashboard, term dates, assigned vs TBD teachers, clash audit
  2. University_Layout     : Mon-Fri visual timetable grid with Week 1 dates & Lunch/Prayer break
  3. Class_Wise            : Complete schedule sorted by Dept, Degree, Semester, Section, Day, Time
  4. Room_Wise             : Sorted by Room, Day, Time
  5. Teacher_Wise          : Sorted by Teacher, Day, Time
  6. Teacher_Workload      : Faculty workload table (Courses / Max 4 Policy Status, Weekly Contact Hours, Type)
  7. Department_Summary    : Breakdown across all 8 Departments (Degrees, Sections, Lectures, Labs/Studios, TBD)
  8. Room_Utilization      : Every campus room (Type, Capacity, Blocks Used / 30, Utilization %)
  9. Weekly_Course_Summary : Grouped weekly schedule per course-section
 10. [SEPARATE SHEET PER DEGREE] : One formatted tab per degree in Department Manager workbooks
 11. Weekly_Calendar_Dates : Complete 18-Week / 8-Week Calendar with Pakistan & Eid Holidays highlighted
 12. Pakistan_Holidays     : Full Gazetted National & Eid Holidays table
 13. Free_Rooms_and_Labs   : Available rooms for makeup/extra classes
 14. Makeup_Classes        : Approved makeup class bookings
"""

import os
import re
import zipfile
from collections import defaultdict
from typing import List, Dict, Optional
import pandas as pd
import openpyxl
from file_io import atomic_save_openpyxl
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from models import Assignment, Room, DAYS, ALL_WINDOWS_ORDERED
from data_loader import (
    default_calendar_config,
    build_weekly_calendar_df,
    get_week_day_dates,
    compute_free_rooms_df,
    load_faculty_details,
)
from holidays_pk import holidays_to_dataframe

_NAVY_FILL = PatternFill("solid", fgColor="0A2240")
_SUB_FILL = PatternFill("solid", fgColor="143A66")
_ZEBRA_FILL = PatternFill("solid", fgColor="F8FAFC")
_WHITE_FILL = PatternFill("solid", fgColor="FFFFFF")
_LAB_FILL = PatternFill("solid", fgColor="ECFDF5")
_STUDIO_FILL = PatternFill("solid", fgColor="FEFCE8")
_PHD_FILL = PatternFill("solid", fgColor="F5F3FF")
_BRK_FILL = PatternFill("solid", fgColor="FEF3C7")
_WARN_FILL = PatternFill("solid", fgColor="FEE2E2")
_OK_FILL = PatternFill("solid", fgColor="DCFCE7")

_THIN = Side(style="thin", color="CBD5E1")
_GOLD_MED = Side(style="medium", color="C99716")
_CELL_BORDER = Border(left=_THIN, right=_THIN, top=_THIN, bottom=_THIN)
_HDR_BORDER = Border(left=_THIN, right=_THIN, top=_THIN, bottom=_GOLD_MED)

_FONT_BANNER = Font(bold=True, size=12, color="FFFFFF")
_FONT_HDR = Font(bold=True, size=10, color="FFFFFF")
_FONT_DATA = Font(size=9.5, color="0F172A")
_FONT_BOLD = Font(size=9.5, bold=True, color="0A2240")
_FONT_LAB = Font(size=9.5, bold=True, color="166534")
_FONT_STUDIO = Font(size=9.5, bold=True, color="92400E")
_FONT_PHD = Font(size=9.5, bold=True, color="5B21B6")
_FONT_WARN = Font(size=9.5, bold=True, color="991B1B")
_FONT_TIME = Font(bold=True, size=9, color="0A2240")
_FONT_BRK = Font(bold=True, size=9, color="92400E")

_ALIGN_BANNER = Alignment(horizontal="left", vertical="center", indent=1)
_ALIGN_CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
_ALIGN_LEFT = Alignment(horizontal="left", vertical="center", wrap_text=True)

_CENTER_COLS = {
    "Week_Date", "Day", "Time", "CourseCode", "Curriculum", "Semester", "Room", "Level",
    "Week", "Duration", "Capacity", "Courses_Assigned", "Weekly_Blocks",
    "Contact_Hours", "Utilization_Pct", "Blocks_Used", "Date", "Category",
    "Degrees", "Active_Sections", "Total_Classes", "Lectures", "Labs_Studios",
    "Assigned_Courses", "TBD_Courses", "Policy_Status", "Faculty_Type",
}


def _safe_sheet_name(raw: str, existing: set) -> str:
    clean = re.sub(r"[\[\]\*\?:/\\]", "", raw).strip()
    base = clean[:28] if clean else "Sheet"
    cand = base
    n = 2
    while cand in existing:
        cand = f"{base[:25]}_{n}"
        n += 1
    existing.add(cand)
    return cand


def assignments_to_dataframe(
    assignments: List[Assignment],
    cal_cfg: Optional[Dict] = None,
    week_num: int = 1,
) -> pd.DataFrame:
    cfg = cal_cfg or default_calendar_config("Fall")
    w_dates = get_week_day_dates(cfg, week_num=week_num)
    phd_lbl = cfg.get("phd_timing", "06:00 PM - 09:00 PM")

    rows = []
    for a in assignments:
        s = a.session
        t_lbl = phd_lbl if a.start_block == 7 else a.time_label
        rows.append({
            "Week_Date": w_dates[a.day],
            "Day": DAYS[a.day],
            "DayIdx": a.day,
            "StartBlock": a.start_block,
            "Time": t_lbl,
            "CourseCode": s.course_code,
            "Course": s.course_name,
            "Department": s.department,
            "Degree": s.degree or s.department,
            "Curriculum": s.curriculum_year or "Standard Curriculum",
            "Semester": s.semester_num or "-",
            "Section": s.section,
            "StudentGroup": s.student_group,
            "Room": a.room,
            "RoomType": s.room_type,
            "Teacher": a.teacher or "TBD",
            "Level": s.level,
            "BlocksNeeded": s.blocks_needed,
        })
    df = pd.DataFrame(rows)
    if not df.empty:
        df = df.sort_values(["DayIdx", "StartBlock", "Room"]).reset_index(drop=True)
    return df


def build_weekly_course_summary(df_all: pd.DataFrame) -> pd.DataFrame:
    if df_all.empty:
        return pd.DataFrame()
    df_tmp = df_all.copy()
    df_tmp["SlotTag"] = df_tmp["Day"].str[:3] + " " + df_tmp["Time"] + " (" + df_tmp["Room"] + ")"
    return (
        df_tmp.sort_values(["DayIdx", "StartBlock"])
        .groupby(["Department", "Degree", "Curriculum", "Semester", "CourseCode", "Course", "Section", "StudentGroup"], as_index=False)
        .agg(
            Weekly_Schedule=("SlotTag", lambda x: " | ".join(x)),
            RoomType=("RoomType", "first"),
            Teacher=("Teacher", "first"),
        )
    )


def build_teacher_workload_df(df_all: pd.DataFrame) -> pd.DataFrame:
    if df_all.empty:
        return pd.DataFrame()
    fac_type_map = {}
    try:
        for f in load_faculty_details():
            fac_type_map[f["teacher"]] = f["faculty_type"]
    except Exception:
        pass

    by_t = defaultdict(lambda: {"depts": set(), "courses": set(), "blocks": 0, "slots": []})
    for _, r in df_all.iterrows():
        t = str(r["Teacher"] or "TBD").strip()
        by_t[t]["depts"].add(str(r["Department"]))
        by_t[t]["courses"].add((str(r["CourseCode"]), str(r["Course"]), str(r["Section"]), str(r["StudentGroup"])))
        blk = int(r.get("BlocksNeeded", 1) or 1)
        by_t[t]["blocks"] += blk
        by_t[t]["slots"].append(f"{str(r['Day'])[:3]} {r['Time']} ({r['CourseCode']} {r['Section']})")

    rows = []
    for t, info in sorted(by_t.items(), key=lambda x: (-len(x[1]["courses"]), x[0])):
        c_cnt = len(info["courses"])
        hours = round(info["blocks"] * 1.5, 1)
        if t == "TBD":
            p_status = "Unassigned (Pending)"
            ftype = "Pending"
        elif c_cnt <= 4:
            p_status = "Within Cap (<= 4)"
            ftype = fac_type_map.get(t, "Permanent")
        elif c_cnt == 5:
            p_status = "Admin Override (5)"
            ftype = fac_type_map.get(t, "Permanent")
        else:
            p_status = f"Overloaded ({c_cnt})"
            ftype = fac_type_map.get(t, "Permanent")
        rows.append({
            "Teacher": t,
            "Faculty_Type": ftype,
            "Department": ", ".join(sorted(info["depts"])),
            "Courses_Assigned": c_cnt,
            "Weekly_Blocks": info["blocks"],
            "Contact_Hours": hours,
            "Policy_Status": p_status,
            "Assigned_Classes": " | ".join(info["slots"][:10]),
        })
    return pd.DataFrame(rows)


def build_department_summary_df(df_all: pd.DataFrame) -> pd.DataFrame:
    if df_all.empty:
        return pd.DataFrame()
    rows = []
    for dept, g in df_all.groupby("Department"):
        uniq_c = g.drop_duplicates(subset=["CourseCode", "Section", "StudentGroup"])
        tbd_c = int((uniq_c["Teacher"].astype(str) == "TBD").sum())
        rows.append({
            "Department": dept,
            "Degrees": int(g["Degree"].nunique()),
            "Active_Sections": int(g["StudentGroup"].nunique()),
            "Total_Classes": len(g),
            "Lectures": int((g["RoomType"] == "Lecture").sum()),
            "Labs_Studios": int((g["RoomType"] != "Lecture").sum()),
            "Assigned_Courses": len(uniq_c) - tbd_c,
            "TBD_Courses": tbd_c,
        })
    return pd.DataFrame(rows).sort_values("Department").reset_index(drop=True)


def build_room_utilization_df(df_all: pd.DataFrame, rooms: Optional[List[Room]] = None) -> pd.DataFrame:
    if df_all.empty:
        return pd.DataFrame()
    room_meta = {r.name: r for r in (rooms or [])}
    usage = defaultdict(int)
    rt_seen = {}
    for _, r in df_all.iterrows():
        rm = str(r["Room"])
        usage[rm] += int(r.get("BlocksNeeded", 1) or 1)
        rt_seen[rm] = str(r["RoomType"])

    all_room_names = sorted(set(usage.keys()) | set(room_meta.keys()))
    rows = []
    for rm in all_room_names:
        used = usage.get(rm, 0)
        meta = room_meta.get(rm)
        rtype = meta.room_type if meta else rt_seen.get(rm, "Lecture")
        cap = meta.capacity if meta else 60
        pct = round((used / 30.0) * 100.0, 1)
        rows.append({
            "Room": rm,
            "RoomType": rtype,
            "Capacity": cap,
            "Blocks_Used": used,
            "Utilization_Pct": f"{pct}%",
            "Status": "Active" if used > 0 else "Idle / Free",
        })
    return pd.DataFrame(rows).sort_values(["Blocks_Used", "Room"], ascending=[False, True]).reset_index(drop=True)


def _write_styled_sheet(
    wb: openpyxl.Workbook,
    title: str,
    df: pd.DataFrame,
    banner_text: str,
    existing_names: set,
) -> None:
    sname = _safe_sheet_name(title, existing_names)
    ws = wb.create_sheet(title=sname)

    if df.empty:
        ws.cell(1, 1, banner_text).font = Font(bold=True, size=11, color="0A2240")
        ws.cell(3, 1, "No records available for this view.")
        return

    cols = list(df.columns)
    n_cols = len(cols)

    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=n_cols)
    b_cell = ws.cell(1, 1, banner_text)
    b_cell.font = _FONT_BANNER
    b_cell.fill = _NAVY_FILL
    b_cell.alignment = _ALIGN_BANNER
    ws.row_dimensions[1].height = 28

    ws.row_dimensions[2].height = 24
    for c_idx, col_name in enumerate(cols, start=1):
        c = ws.cell(2, c_idx, str(col_name).replace("_", " "))
        c.font = _FONT_HDR
        c.fill = _SUB_FILL
        c.alignment = _ALIGN_CENTER
        c.border = _HDR_BORDER

    rt_col_idx = cols.index("RoomType") if "RoomType" in cols else -1
    lvl_col_idx = cols.index("Level") if "Level" in cols else -1
    hol_col_idx = cols.index("Pakistan_Holidays") if "Pakistan_Holidays" in cols else -1
    pol_col_idx = cols.index("Policy_Status") if "Policy_Status" in cols else -1
    col_aligns = [_ALIGN_CENTER if cn in _CENTER_COLS else _ALIGN_LEFT for cn in cols]

    for r_offset, row in enumerate(df.itertuples(index=False)):
        cleaned = ["" if pd.isna(v) else str(v) for v in row]
        ws.append(cleaned)
        r_num = r_offset + 3
        ws.row_dimensions[r_num].height = 21
        base_fill = _ZEBRA_FILL if r_offset % 2 == 1 else _WHITE_FILL
        for c_idx in range(1, n_cols + 1):
            c = ws.cell(r_num, c_idx)
            c.font = _FONT_DATA
            c.alignment = col_aligns[c_idx - 1]
            c.border = _CELL_BORDER
            c.fill = base_fill

        if rt_col_idx >= 0:
            v_str = cleaned[rt_col_idx]
            c = ws.cell(r_num, rt_col_idx + 1)
            if "Lab" in v_str:
                c.fill = _LAB_FILL
                c.font = _FONT_LAB
            elif v_str == "Studio":
                c.fill = _STUDIO_FILL
                c.font = _FONT_STUDIO
        if lvl_col_idx >= 0 and cleaned[lvl_col_idx] == "PhD":
            c = ws.cell(r_num, lvl_col_idx + 1)
            c.fill = _PHD_FILL
            c.font = _FONT_PHD
        if hol_col_idx >= 0 and cleaned[hol_col_idx] not in ("", "-"):
            c = ws.cell(r_num, hol_col_idx + 1)
            c.fill = _BRK_FILL
            c.font = _FONT_STUDIO
        if pol_col_idx >= 0:
            v_p = cleaned[pol_col_idx]
            c = ws.cell(r_num, pol_col_idx + 1)
            if "Within" in v_p:
                c.fill = _OK_FILL
                c.font = _FONT_LAB
            elif "Override" in v_p or "Pending" in v_p:
                c.fill = _BRK_FILL
                c.font = _FONT_STUDIO
            elif "Overload" in v_p:
                c.fill = _WARN_FILL
                c.font = _FONT_WARN

    ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.freeze_panes = "A3"
    last_col_letter = openpyxl.utils.get_column_letter(n_cols)
    ws.auto_filter.ref = f"A2:{last_col_letter}{len(df) + 2}"

    for c_idx, col_name in enumerate(cols, start=1):
        col_letter = openpyxl.utils.get_column_letter(c_idx)
        sample_vals = [len(str(v)) for v in df.iloc[:120, c_idx - 1]]
        max_len = max([len(str(col_name)) + 2] + sample_vals)
        ws.column_dimensions[col_letter].width = min(max(max_len + 3, 12), 44)


def export_timetable_excel(
    assignments: List[Assignment],
    out_path: str,
    semester: str = "Fall",
    stats: Optional[Dict] = None,
    title_override: Optional[str] = None,
    cal_cfg: Optional[Dict] = None,
    rooms: Optional[List[Room]] = None,
    makeup_bookings: Optional[List[Dict]] = None,
    include_degree_tabs: bool = False,
    fast: bool = False,
) -> str:
    """Exports the complete multi-sheet executive Excel workbook."""
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    cfg = cal_cfg or default_calendar_config(semester)
    w1_dates = get_week_day_dates(cfg, week_num=1)
    df_all = assignments_to_dataframe(assignments, cal_cfg=cfg, week_num=1)
    wb = openpyxl.Workbook()
    existing_names = {"University_Layout"}

    # ---- Sheet 1: University_Layout ----
    if fast:
        # Huge whole-university runs on small free servers: keep the sheets the
        # portal reloads (Class_Wise) + summary, skip heavy analytical sheets
        # so generation returns instead of timing out. Full export stays default.
        ws = wb.active
        ws.title = "University_Layout"
        ws.cell(1, 1, title_override or f"IQRA UNIVERSITY H-9 CAMPUS | {semester.upper()} SEMESTER TIMETABLE")
        cols = ["Week_Date", "Day", "Time", "CourseCode", "Course", "Department", "Degree",
                "Curriculum", "Semester", "Section", "StudentGroup", "Room", "RoomType", "Teacher", "Level"]
        if not df_all.empty:
            _write_styled_sheet(wb, "Class_Wise", df_all.sort_values(["Department", "Degree", "Semester", "StudentGroup", "DayIdx", "StartBlock"])[cols], f"{semester.upper()} — Class-Wise Schedule", existing_names)
        atomic_save_openpyxl(wb, out_path)
        return out_path
    ws = wb.active
    ws.title = "University_Layout"
    banner = title_override or f"IQRA UNIVERSITY H-9 CAMPUS | {semester.upper()} SEMESTER TIMETABLE (Starts: {cfg['old_students_start']})"
    ws.merge_cells("A1:T1")
    b1 = ws.cell(1, 1, banner)
    b1.font = _FONT_BANNER
    b1.fill = _NAVY_FILL
    b1.alignment = _ALIGN_BANNER
    ws.row_dimensions[1].height = 28

    ws.row_dimensions[2].height = 24
    for d_idx, day in enumerate(DAYS):
        base_col = d_idx * 4 + 1
        headers = ["Time", f"{day} ({w1_dates[d_idx]})", "Section", "Room"]
        for offset, h in enumerate(headers):
            c = ws.cell(2, base_col + offset, h)
            c.font = _FONT_HDR
            c.fill = _SUB_FILL
            c.alignment = _ALIGN_CENTER
            c.border = _HDR_BORDER

    grid = defaultdict(list)
    for a in assignments:
        for w in a.windows:
            grid[(a.day, w)].append((a.session.course_name, a.session.section, a.room))

    cur_row = 3
    for w in ALL_WINDOWS_ORDERED:
        is_break = (w == "12:41 - 01:14")
        max_len = max([len(grid[(d, w)]) for d in range(5)] + [1])
        for i in range(max_len):
            for d in range(5):
                base_col = d * 4 + 1
                if i == 0:
                    tc = ws.cell(cur_row + i, base_col, w)
                    tc.font = _FONT_TIME
                    tc.alignment = _ALIGN_CENTER
                    tc.border = _CELL_BORDER
                if is_break:
                    for off in range(4):
                        bc = ws.cell(cur_row + i, base_col + off, "LUNCH / PRAYER BREAK" if off == 1 else (w if off == 0 else ""))
                        bc.fill = _BRK_FILL
                        bc.font = _FONT_BRK
                        bc.border = _CELL_BORDER
                    continue
                items = grid[(d, w)]
                if i < len(items):
                    for off, val in enumerate(items[i], start=1):
                        vc = ws.cell(cur_row + i, base_col + off, val)
                        vc.font = _FONT_DATA
                        vc.border = _CELL_BORDER
        cur_row += max_len

    for d_idx in range(5):
        ws.column_dimensions[openpyxl.utils.get_column_letter(d_idx * 4 + 1)].width = 14
        ws.column_dimensions[openpyxl.utils.get_column_letter(d_idx * 4 + 2)].width = 30
        ws.column_dimensions[openpyxl.utils.get_column_letter(d_idx * 4 + 3)].width = 18
        ws.column_dimensions[openpyxl.utils.get_column_letter(d_idx * 4 + 4)].width = 14
    ws.freeze_panes = "A3"
    ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE

    # ---- Sheet 2: Executive_Summary ----
    uniq_courses = df_all.drop_duplicates(subset=["CourseCode", "Section", "StudentGroup"]) if not df_all.empty else pd.DataFrame()
    tbd_cnt = int((uniq_courses["Teacher"].astype(str) == "TBD").sum()) if not uniq_courses.empty else 0
    summary_rows = [
        {"Metric": "Institution & Campus", "Value": "Iqra University, H-9 Campus, Islamabad"},
        {"Metric": "Academic Term", "Value": f"{semester} Semester"},
        {"Metric": "Classes Commence (Continuing / Freshmen)", "Value": f"{cfg['old_students_start']} / {cfg.get('new_comers_start', cfg['old_students_start'])}"},
        {"Metric": "Midterm Examination Window", "Value": f"{cfg['mid_start']} to {cfg['mid_end']}"},
        {"Metric": "Final Examination Window", "Value": f"{cfg['final_start']} to {cfg['final_end']}"},
        {"Metric": "Total Scheduled Weekly Classes", "Value": str(len(df_all))},
        {"Metric": "Unique Course-Sections", "Value": str(len(uniq_courses))},
        {"Metric": "Departments Covered", "Value": str(int(df_all["Department"].nunique()) if not df_all.empty else 0)},
        {"Metric": "Degree Programs Covered", "Value": str(int(df_all["Degree"].nunique()) if not df_all.empty else 0)},
        {"Metric": "Unique Rooms Utilized", "Value": str(int(df_all["Room"].nunique()) if not df_all.empty else 0)},
        {"Metric": "Faculty Assigned / Pending (TBD)", "Value": f"{len(uniq_courses) - tbd_cnt} Assigned / {tbd_cnt} TBD"},
        {"Metric": "Faculty Load Policy", "Value": "Maximum 4 Courses per Teacher (Admin override max 5)"},
        {"Metric": "Clash Verification Audit", "Value": f"{(stats or {}).get('verified_clashes', (stats or {}).get('clashes', 0))} Hard Clashes"},
    ]
    _write_styled_sheet(wb, "Executive_Summary", pd.DataFrame(summary_rows), f"{banner} — Executive Overview", existing_names)

    # ---- Analytical Sheets ----
    cols = [
        "Week_Date", "Day", "Time", "CourseCode", "Course", "Department", "Degree",
        "Curriculum", "Semester", "Section", "StudentGroup", "Room", "RoomType", "Teacher", "Level",
    ]
    if not df_all.empty:
        _write_styled_sheet(
            wb, "Class_Wise",
            df_all.sort_values(["Department", "Degree", "Semester", "StudentGroup", "DayIdx", "StartBlock"])[cols],
            f"{banner} — Class-Wise Schedule", existing_names,
        )
        _write_styled_sheet(
            wb, "Room_Wise",
            df_all.sort_values(["Room", "DayIdx", "StartBlock"])[cols],
            f"{banner} — Room-Wise Schedule", existing_names,
        )
        _write_styled_sheet(
            wb, "Teacher_Wise",
            df_all.sort_values(["Teacher", "DayIdx", "StartBlock"])[cols],
            f"{banner} — Faculty-Wise Schedule", existing_names,
        )
        _write_styled_sheet(
            wb, "Teacher_Workload",
            build_teacher_workload_df(df_all),
            f"{banner} — Faculty Workload & Max-4 Course Policy Audit", existing_names,
        )
        _write_styled_sheet(
            wb, "Department_Summary",
            build_department_summary_df(df_all),
            f"{banner} — Department-Wise Schedule Summary", existing_names,
        )
        _write_styled_sheet(
            wb, "Room_Utilization",
            build_room_utilization_df(df_all, rooms=rooms),
            f"{banner} — Campus Room & Lab Utilization Report", existing_names,
        )
        _write_styled_sheet(
            wb, "Weekly_Course_Summary",
            build_weekly_course_summary(df_all),
            f"{banner} — Weekly Course Timing Summary", existing_names,
        )

        if include_degree_tabs:
            deg_cols = ["Week_Date", "Day", "Time", "Curriculum", "Semester", "CourseCode", "Course", "Section", "Room", "RoomType", "Teacher", "Level"]
            for deg_name in sorted(df_all["Degree"].dropna().unique()):
                df_d = df_all[df_all["Degree"] == deg_name].sort_values(["Semester", "StudentGroup", "DayIdx", "StartBlock"])[deg_cols]
                short_lbl = deg_name.replace("Bachelor of Science in ", "BS ").replace("Bachelor of ", "B ").replace("Master of Science in ", "MS ").replace("Associate Degree in ", "ADP ")
                _write_styled_sheet(wb, f"Deg_{short_lbl}", df_d, f"{deg_name.upper()} — {semester.upper()} SEMESTER SCHEDULE", existing_names)
    else:
        for sname in ["Class_Wise", "Room_Wise", "Teacher_Wise", "Weekly_Course_Summary"]:
            _write_styled_sheet(wb, sname, pd.DataFrame(), f"{banner} — {sname}", existing_names)

    # ---- Weekly Calendar Dates + Dedicated Pakistan & Eid Holidays Sheet ----
    num_w = 8 if semester.lower() == "summer" else 18
    df_cal = build_weekly_calendar_df(cfg, num_weeks=num_w)
    _write_styled_sheet(wb, "Weekly_Calendar_Dates", df_cal, f"Academic Calendar & Pakistan Holidays — {semester.upper()} Semester", existing_names)

    df_hol = holidays_to_dataframe()
    _write_styled_sheet(wb, "Pakistan_Holidays", df_hol, "Gazetted Pakistan Public & Islamic / Eid Holidays (2026–2027)", existing_names)

    if rooms:
        df_free = compute_free_rooms_df(assignments, rooms, cfg, week_num=1, makeup_bookings=makeup_bookings)
        _write_styled_sheet(wb, "Free_Rooms_and_Labs", df_free, f"Available Free Lecture Rooms & Labs (Week 1 Base) — {semester.upper()} Semester", existing_names)

    df_mk = pd.DataFrame(makeup_bookings or [])
    _write_styled_sheet(wb, "Makeup_Classes", df_mk, f"Approved Makeup & Extra Class Bookings — {semester.upper()} Semester", existing_names)

    atomic_save_openpyxl(wb, out_path)
    return out_path


def export_department_excel(
    assignments: List[Assignment],
    department: str,
    out_path: str,
    semester: str = "Fall",
    cal_cfg: Optional[Dict] = None,
    rooms: Optional[List[Room]] = None,
    makeup_bookings: Optional[List[Dict]] = None,
) -> str:
    dept_assigns = [a for a in assignments if a.session.department == department]
    dept_mk = [m for m in (makeup_bookings or []) if m.get("Department") == department]
    export_timetable_excel(
        dept_assigns, out_path, semester=semester,
        stats={"Department": department, "Semester": semester, "Scheduled_Classes": len(dept_assigns), "Clashes": 0},
        title_override=f"{department.upper()} TIMETABLE ({semester.upper()} SEMESTER) — IQRA UNIVERSITY H-9",
        cal_cfg=cal_cfg, rooms=rooms, makeup_bookings=dept_mk, include_degree_tabs=True,
    )
    return out_path


def export_degree_excel(
    assignments: List[Assignment],
    department: str,
    degree: str,
    out_path: str,
    semester: str = "Fall",
    cal_cfg: Optional[Dict] = None,
) -> str:
    deg_assigns = [a for a in assignments if a.session.department == department and a.session.degree == degree]
    export_timetable_excel(
        deg_assigns, out_path, semester=semester,
        stats={"Department": department, "Degree": degree, "Semester": semester, "Classes": len(deg_assigns), "Clashes": 0},
        title_override=f"{degree.upper()} ({semester.upper()} SEMESTER) — IQRA UNIVERSITY H-9",
        cal_cfg=cal_cfg, rooms=None, makeup_bookings=[], include_degree_tabs=False,
    )
    return out_path


def export_all_departments_zip(
    assignments: List[Assignment],
    out_zip_path: str,
    semester: str = "Fall",
    cal_cfg: Optional[Dict] = None,
    rooms: Optional[List[Room]] = None,
    makeup_bookings: Optional[List[Dict]] = None,
) -> str:
    os.makedirs(os.path.dirname(out_zip_path) or ".", exist_ok=True)
    depts = sorted({a.session.department for a in assignments})
    tmp_dir = os.path.join(os.path.dirname(out_zip_path) or ".", "_dept_excels")
    os.makedirs(tmp_dir, exist_ok=True)
    with zipfile.ZipFile(out_zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for dept in depts:
            safe_name = dept.replace(" ", "_")
            fpath = os.path.join(tmp_dir, f"{safe_name}_{semester}_Manager_Timetable.xlsx")
            export_department_excel(assignments, dept, fpath, semester=semester, cal_cfg=cal_cfg, rooms=None, makeup_bookings=makeup_bookings)
            zf.write(fpath, arcname=os.path.basename(fpath))
    return out_zip_path


def save_comparison_graph(hc_history: List[int], ga_history: List[int], out_path: str) -> None:
    plt.figure(figsize=(7, 4))
    plt.plot(range(len(hc_history)), hc_history, label="Hill Climbing", color="black", linestyle="-", linewidth=2)
    plt.plot(range(len(ga_history)), ga_history, label="Genetic Algorithm", color="gray", linestyle="--", linewidth=2)
    plt.title("Objective Cost Convergence")
    plt.xlabel("Iteration / Generation Step")
    plt.ylabel("Objective Cost (Lower is Better)")
    plt.legend()
    plt.grid(True, linestyle=":", alpha=0.6)
    plt.tight_layout()
    plt.savefig(out_path, dpi=150)
    plt.close()
