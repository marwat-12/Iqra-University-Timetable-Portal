"""
exam_scheduler.py
-----------------
AI-Powered Midterm & Final Examination Date Sheet Scheduler for
Iqra University (H-9 Campus, Islamabad).

Uses Course-Outline AI Algorithms:
  1. MRV Greedy Best-First Search (Week 4) — schedules largest/busiest semesters first
  2. Hill Climbing Local Search (Week 7) — spreads papers evenly across exam days

Hard Constraints (0 Violations):
  - Zero student-group time-slot clashes
  - Zero room clashes
  - STRICT DAILY LIMIT: Maximum 2 papers per day per student group / semester (never 3+!)
  - Automatically skips Saturdays, Sundays, and all Pakistan Public & Eid Holidays
  - PhD papers strictly in Evening slot (06:00 PM - 07:30 PM); UG/MS in daytime slots

Soft Constraints (Minimized by Heuristic + Hill Climbing):
  - Strongly prefers at most 1 paper per day (+60 penalty for a 2nd paper on the same day)
  - Prefers at least 1 rest day between exams (+10 penalty for back-to-back exam days)
  - If 2 papers share a day, forces a break slot between them (+25 penalty for adjacent slots)
  - Balances lecture room load evenly across all working exam days
"""

import time
import random
from collections import defaultdict
from datetime import date, timedelta
from typing import List, Dict, Tuple, Optional, Set
import pandas as pd
import openpyxl
from file_io import atomic_save_openpyxl
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from models import CourseSession, Room
from holidays_pk import get_holiday_map

EXAM_SLOTS = [
    "08:30 AM - 10:00 AM",
    "11:00 AM - 12:30 PM",
    "01:30 PM - 03:00 PM",
    "04:00 PM - 05:30 PM",
    "06:00 PM - 07:30 PM",
]


def _get_working_dates(
    start_date: date,
    num_days: int,
    holiday_map: Optional[Dict[str, str]] = None,
) -> Tuple[List[str], List[str]]:
    """
    Returns (working_date_strings, skipped_holiday_notes).
    Strictly skips Saturdays, Sundays, and all Pakistan National & Eid Holidays.
    """
    hmap = holiday_map if holiday_map is not None else get_holiday_map()
    dates: List[str] = []
    skipped: List[str] = []
    cur = start_date
    while len(dates) < num_days:
        iso = cur.isoformat()
        if cur.weekday() >= 5:
            cur += timedelta(days=1)
            continue
        if iso in hmap:
            skipped.append(f"{cur.strftime('%a, %d-%b-%Y')} ({hmap[iso]})")
            cur += timedelta(days=1)
            continue
        dates.append(cur.strftime("%a, %d-%b-%Y"))
        cur += timedelta(days=1)
    return dates, skipped


def _exam_soft_cost(
    grp_day_slots: Dict[Tuple[str, int], List[int]],
    grp_days: Dict[str, List[int]],
) -> int:
    """Computes total exam comfort cost (lower is better)."""
    cost = 0
    for (grp, d), slist in grp_day_slots.items():
        cnt = len(slist)
        if cnt > 1:
            cost += 60 * (cnt - 1)
            ss = sorted(slist)
            for i in range(len(ss) - 1):
                if ss[i + 1] - ss[i] == 1:
                    cost += 25  # adjacent back-to-back paper on same day
    for grp, dlist in grp_days.items():
        ud = sorted(set(dlist))
        for i in range(len(ud) - 1):
            if ud[i + 1] - ud[i] == 1:
                cost += 10  # consecutive exam days (no rest gap)
    return cost


def generate_exam_timetable(
    sessions: List[CourseSession],
    rooms: List[Room],
    exam_type: str = "Midterm",
    num_days: int = 10,
    start_date: Optional[date] = None,
    holiday_map: Optional[Dict[str, str]] = None,
    max_per_day: int = 2,
    seed: int = 42,
) -> Tuple[pd.DataFrame, Dict]:
    """
    AI Exam Date Sheet Scheduler (MRV Greedy Best-First + Hill Climbing):
    - Guarantees 0 student-group clashes & 0 room clashes
    - Enforces HARD CAP of `max_per_day` (default 2) papers per day per student group
    - Strongly spreads exams so each semester gets at most 1 paper/day whenever possible
    - Automatically skips weekends & Pakistan National / Eid Holidays
    """
    t0 = time.time()
    rng = random.Random(seed)
    max_per_day = max(1, min(2, int(max_per_day)))

    # 1. Deduplicate unique theory courses to examine
    unique_courses: Dict[str, CourseSession] = {}
    for s in sessions:
        if s.room_type == "Lecture" and s.course_id not in unique_courses:
            unique_courses[s.course_id] = s

    course_list = list(unique_courses.values())
    if not course_list:
        return pd.DataFrame(), {
            "exam_type": exam_type,
            "algorithm": "MRV Greedy Best-First + Hill Climbing",
            "total_exams": 0,
            "clashes": 0,
            "days_used": 0,
            "max_per_group_day": 0,
            "double_exam_days": 0,
            "comfort_cost": 0,
            "time_sec": 0.0,
            "skipped_holidays": [],
        }

    # Auto-extend working days ONLY if a single group has > num_days * max_per_day courses
    grp_course_counts = defaultdict(int)
    for s in course_list:
        grp_course_counts[s.student_group] += 1
    max_group_courses = max(grp_course_counts.values())
    effective_days = max(num_days, (max_group_courses + max_per_day - 1) // max_per_day)

    # MRV ordering: schedule groups with the most papers first (hardest cohorts first)
    course_list.sort(
        key=lambda s: (
            0 if s.level == "PhD" else 1,
            -grp_course_counts[s.student_group],
            s.department,
            s.student_group,
            s.course_code,
        )
    )

    lecture_rooms = [r.name for r in sorted([r for r in rooms if r.room_type == "Lecture" and r.capacity >= 40], key=lambda x: (-x.capacity, x.name))]
    skipped_holidays: List[str] = []
    if start_date is not None:
        day_names, skipped_holidays = _get_working_dates(start_date, effective_days, holiday_map=holiday_map)
    else:
        day_names = [f"{exam_type} Day {i+1}" for i in range(effective_days)]

    # 2. Phase A — MRV Greedy Best-First Search
    group_occ: Set[Tuple[int, int, str]] = set()
    room_occ: Set[Tuple[int, int, str]] = set()
    grp_day_slots: Dict[Tuple[str, int], List[int]] = defaultdict(list)
    grp_days: Dict[str, List[int]] = defaultdict(list)
    day_slot_load: Dict[Tuple[int, int], int] = defaultdict(int)

    placements: List[List] = []  # [CourseSession, day_idx, slot_idx, room_name]
    clashes = 0

    for s in course_list:
        slot_indices = [4] if s.level == "PhD" else [0, 1, 2, 3]
        grp = s.student_group
        best_opt = None
        best_score = (10**9, 10**9, 10**9)

        for d in range(effective_days):
            cur_day_slots = grp_day_slots[(grp, d)]
            # HARD CAP: NEVER allow more than `max_per_day` (2) exams on the same day!
            if len(cur_day_slots) >= max_per_day:
                continue

            # Heuristic cost for placing on day `d`
            same_day_pen = 60 * len(cur_day_slots)
            adj_day_pen = 0
            if (d - 1) in grp_days[grp]:
                adj_day_pen += 10
            if (d + 1) in grp_days[grp]:
                adj_day_pen += 10

            for si in slot_indices:
                if (d, si, grp) in group_occ:
                    continue
                # Find a free lecture room
                free_rm = None
                for rname in lecture_rooms:
                    if (d, si, rname) not in room_occ:
                        free_rm = rname
                        break
                if free_rm is None:
                    continue

                adj_slot_pen = 25 if any(abs(si - prev_si) == 1 for prev_si in cur_day_slots) else 0
                h_val = same_day_pen + adj_day_pen + adj_slot_pen
                key = (h_val, day_slot_load[(d, si)], d)
                if key < best_score:
                    best_score = key
                    best_opt = (d, si, free_rm)

        if best_opt is not None:
            d, si, rname = best_opt
            group_occ.add((d, si, grp))
            room_occ.add((d, si, rname))
            grp_day_slots[(grp, d)].append(si)
            grp_days[grp].append(d)
            day_slot_load[(d, si)] += 1
            placements.append([s, d, si, rname])
        else:
            clashes += 1

    # 3. Phase B — Hill Climbing Local Search (Minimize double-exam days & back-to-back fatigue)
    cur_cost = _exam_soft_cost(grp_day_slots, grp_days)
    deadline = time.time() + 0.35
    if placements and cur_cost > 0:
        for _ in range(800):
            if cur_cost == 0 or time.time() > deadline:
                break
            # Prefer targeting an exam whose group has either >1 paper that day or an adjacent-day paper
            idx = rng.randrange(len(placements))
            s, old_d, old_si, old_rm = placements[idx]
            grp = s.student_group
            has_issue = (
                len(grp_day_slots[(grp, old_d)]) > 1
                or ((old_d - 1) in grp_days[grp])
                or ((old_d + 1) in grp_days[grp])
            )
            if not has_issue and rng.random() < 0.75:
                continue

            slot_indices = [4] if s.level == "PhD" else [0, 1, 2, 3]
            nd = rng.randrange(effective_days)
            nsi = rng.choice(slot_indices)
            if nd == old_d and nsi == old_si:
                continue
            if nd != old_d and len(grp_day_slots[(grp, nd)]) >= max_per_day:
                continue
            if (nd, nsi, grp) in group_occ:
                continue

            free_rm = None
            for rname in lecture_rooms:
                if (nd, nsi, rname) not in room_occ:
                    free_rm = rname
                    break
            if free_rm is None:
                continue

            # Compute exact local delta for `grp`
            old_day_c = 0
            for dd in {old_d, nd}:
                sl = grp_day_slots[(grp, dd)]
                if len(sl) > 1:
                    old_day_c += 60 * (len(sl) - 1)
                    ss = sorted(sl)
                    old_day_c += sum(25 for k in range(len(ss) - 1) if ss[k + 1] - ss[k] == 1)
            old_ud = sorted(set(grp_days[grp]))
            old_adj = sum(10 for k in range(len(old_ud) - 1) if old_ud[k + 1] - old_ud[k] == 1)

            # Simulate move
            grp_day_slots[(grp, old_d)].remove(old_si)
            grp_day_slots[(grp, nd)].append(nsi)
            grp_days[grp].remove(old_d)
            grp_days[grp].append(nd)

            new_day_c = 0
            for dd in {old_d, nd}:
                sl = grp_day_slots[(grp, dd)]
                if len(sl) > 1:
                    new_day_c += 60 * (len(sl) - 1)
                    ss = sorted(sl)
                    new_day_c += sum(25 for k in range(len(ss) - 1) if ss[k + 1] - ss[k] == 1)
            new_ud = sorted(set(grp_days[grp]))
            new_adj = sum(10 for k in range(len(new_ud) - 1) if new_ud[k + 1] - new_ud[k] == 1)

            delta = (new_day_c + new_adj) - (old_day_c + old_adj)
            if delta < 0:
                group_occ.remove((old_d, old_si, grp))
                room_occ.remove((old_d, old_si, old_rm))
                group_occ.add((nd, nsi, grp))
                room_occ.add((nd, nsi, free_rm))
                placements[idx] = [s, nd, nsi, free_rm]
                cur_cost += delta
            else:
                # Revert
                grp_day_slots[(grp, nd)].remove(nsi)
                grp_day_slots[(grp, old_d)].append(old_si)
                grp_days[grp].remove(nd)
                grp_days[grp].append(old_d)

    # Sort cleanly by Date index -> Slot index -> Department -> StudentGroup
    placements.sort(key=lambda x: (x[1], x[2], x[0].department, x[0].student_group))

    rows = []
    for s, d, si, rname in placements:
        rows.append({
            "Exam": exam_type,
            "Date": day_names[d],
            "Time": EXAM_SLOTS[si],
            "CourseCode": s.course_code,
            "CourseName": s.course_name,
            "Department": s.department,
            "Degree": s.degree or s.department,
            "Curriculum": s.curriculum_year or "Standard Curriculum",
            "Semester": s.semester_num or "-",
            "Section": s.section,
            "StudentGroup": s.student_group,
            "Room": rname,
            "Teacher": s.preferred_teacher or "TBD",
        })

    df_exam = pd.DataFrame(rows)
    max_obs = max((len(v) for v in grp_day_slots.values() if v), default=0)
    dbl_days = sum(1 for v in grp_day_slots.values() if len(v) >= 2)
    elapsed = round(time.time() - t0, 3)

    return df_exam, {
        "exam_type": exam_type,
        "algorithm": "MRV Greedy Best-First + Hill Climbing",
        "total_exams": len(df_exam),
        "clashes": clashes,
        "days_used": int(df_exam["Date"].nunique()) if not df_exam.empty else 0,
        "max_per_group_day": max_obs,
        "double_exam_days": dbl_days,
        "comfort_cost": cur_cost,
        "time_sec": elapsed,
        "skipped_holidays": skipped_holidays,
    }


def export_exam_datesheet_excel(
    df_exam: pd.DataFrame,
    out_path: str,
    semester: str,
    exam_type: str,
) -> str:
    """Exports an executive-formatted Excel Date Sheet (Overall + Department sheets)."""
    wb = openpyxl.Workbook()
    navy = PatternFill("solid", fgColor="0A2240")
    sub = PatternFill("solid", fgColor="143A66")
    zebra = PatternFill("solid", fgColor="F8FAFC")
    white = PatternFill("solid", fgColor="FFFFFF")
    thin = Side(style="thin", color="CBD5E1")
    gold = Side(style="medium", color="C99716")
    bdr = Border(left=thin, right=thin, top=thin, bottom=thin)
    hbdr = Border(left=thin, right=thin, top=thin, bottom=gold)
    f_banner = Font(bold=True, size=12, color="FFFFFF")
    f_hdr = Font(bold=True, size=10, color="FFFFFF")
    f_data = Font(size=9.5, color="0F172A")
    al_c = Alignment(horizontal="center", vertical="center", wrap_text=True)
    al_l = Alignment(horizontal="left", vertical="center", wrap_text=True)

    def _write(ws, df_part: pd.DataFrame, banner_txt: str):
        cols = list(df_part.columns)
        n = max(1, len(cols))
        ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=n)
        c1 = ws.cell(1, 1, banner_txt)
        c1.font = f_banner
        c1.fill = navy
        c1.alignment = Alignment(horizontal="left", vertical="center", indent=1)
        ws.row_dimensions[1].height = 28

        if df_part.empty:
            ws.cell(3, 1, "No exams scheduled.")
            return

        ws.row_dimensions[2].height = 24
        for ci, cn in enumerate(cols, 1):
            c = ws.cell(2, ci, cn.replace("_", " "))
            c.font = f_hdr
            c.fill = sub
            c.alignment = al_c
            c.border = hbdr

        for ri, row in enumerate(df_part.itertuples(index=False), start=3):
            ws.row_dimensions[ri].height = 21
            fl = zebra if ri % 2 == 0 else white
            for ci, val in enumerate(row, 1):
                c = ws.cell(ri, ci, "" if pd.isna(val) else str(val))
                c.font = f_data
                c.fill = fl
                c.border = bdr
                c.alignment = al_c if cols[ci - 1] in ("Exam", "Date", "Time", "CourseCode", "Room", "Semester") else al_l

        ws.freeze_panes = "A3"
        ws.auto_filter.ref = f"A2:{openpyxl.utils.get_column_letter(n)}{len(df_part) + 2}"
        ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
        ws.page_setup.paperSize = ws.PAPERSIZE_A4
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        for ci, cn in enumerate(cols, 1):
            w = max([len(cn) + 3] + [len(str(v)) + 2 for v in df_part.iloc[:100, ci - 1]])
            ws.column_dimensions[openpyxl.utils.get_column_letter(ci)].width = min(max(w, 12), 40)

    ws0 = wb.active
    ws0.title = "Complete_DateSheet"
    _write(ws0, df_exam, f"IQRA UNIVERSITY H-9 CAMPUS | {semester.upper()} {exam_type.upper()} EXAMINATION DATE SHEET")

    used_sheets = {"Complete_DateSheet"}
    if not df_exam.empty and "Department" in df_exam.columns:
        for dept in sorted(df_exam["Department"].unique()):
            base_s = str(dept).replace(" ", "_")[:28] or "Department"
            safe = base_s
            n = 2
            while safe in used_sheets:
                safe = f"{base_s[:25]}_{n}"
                n += 1
            used_sheets.add(safe)
            ws_d = wb.create_sheet(title=safe)
            _write(ws_d, df_exam[df_exam["Department"] == dept], f"{dept.upper()} — {semester.upper()} {exam_type.upper()} DATE SHEET")

    atomic_save_openpyxl(wb, out_path)
    return out_path
