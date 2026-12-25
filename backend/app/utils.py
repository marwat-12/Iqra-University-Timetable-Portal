"""
utils.py — FullCalendar 24-hr ISO event conversion & clash-free helpers.
"""
import os
from datetime import date, timedelta
from typing import Dict, List, Optional, Tuple
import pandas as pd

from models import Assignment, Room, DAYS, BLOCK_LABELS, UG_BLOCKS, VALID_LAB_PAIRS
from data_loader import load_calendar_config, _to_monday, load_active_schedule_meta, load_assignments_from_excel

BLOCK_24H: Dict[int, Tuple[str, str]] = {
    1: ("08:00:00", "09:30:00"),
    2: ("09:35:00", "11:05:00"),
    3: ("11:10:00", "12:40:00"),
    4: ("13:15:00", "14:45:00"),
    5: ("14:50:00", "16:20:00"),
    6: ("16:25:00", "17:55:00"),
    7: ("18:00:00", "21:00:00"),
}

TIME_LABEL_TO_24H: Dict[str, Tuple[str, str]] = {}
for _b, _lbl in BLOCK_LABELS.items():
    TIME_LABEL_TO_24H[_lbl] = BLOCK_24H[_b]
for _b1, _b2 in VALID_LAB_PAIRS:
    _s = BLOCK_LABELS[_b1].split(" - ")[0]
    _e = BLOCK_LABELS[_b2].split(" - ")[1]
    TIME_LABEL_TO_24H[f"{_s} - {_e}"] = (BLOCK_24H[_b1][0], BLOCK_24H[_b2][1])
TIME_LABEL_TO_24H["06:00 PM - 09:00 PM"] = ("18:00:00", "21:00:00")


def get_week_monday(semester: str, week_num: int = 1) -> date:
    cfg = load_calendar_config(semester)
    start_d = date.fromisoformat(cfg["old_students_start"])
    return _to_monday(start_d) + timedelta(days=(max(1, week_num) - 1) * 7)


def _event_color(room_type: str, level: str) -> Tuple[str, str, str]:
    if str(level).strip() == "PhD":
        return ("#F3E8FF", "#7C3AED", "#4C1D95")
    rt = str(room_type or "").lower()
    if "computer lab" in rt:
        return ("#ECFDF5", "#059669", "#065F46")
    if "lab" in rt:
        return ("#ECFEFF", "#0891B2", "#155E75")
    if "studio" in rt:
        return ("#FEFCE8", "#CA8A04", "#854D0E")
    return ("#EFF6FF", "#1D4ED8", "#0A2240")


def assignments_to_records_and_events(
    assignments: List[Assignment],
    semester: str,
    week_num: int = 1,
) -> Tuple[List[Dict], List[Dict]]:
    mon = get_week_monday(semester, week_num=week_num)
    cfg = load_calendar_config(semester)
    phd_lbl = cfg.get("phd_timing", "06:00 PM - 09:00 PM")

    records: List[Dict] = []
    events: List[Dict] = []

    for idx, a in enumerate(assignments):
        s = a.session
        day_date = mon + timedelta(days=a.day)
        iso_date = day_date.isoformat()

        if s.blocks_needed == 2 and (a.start_block + 1) in BLOCK_24H:
            t_start = BLOCK_24H[a.start_block][0]
            t_end = BLOCK_24H[a.start_block + 1][1]
        else:
            t_start, t_end = BLOCK_24H.get(a.start_block, ("08:00:00", "09:30:00"))

        t_lbl = phd_lbl if a.start_block == 7 else a.time_label
        bg, bdr, fg = _event_color(s.room_type, s.level)

        rec = {
            "index": idx,
            "session_id": s.session_id,
            "course_id": s.course_id,
            "course_code": s.course_code,
            "course": s.course_name,
            "department": s.department,
            "degree": s.degree or s.department,
            "curriculum_year": s.curriculum_year or "Standard Curriculum",
            "semester_num": s.semester_num or "-",
            "section": s.section,
            "student_group": s.student_group,
            "day": DAYS[a.day],
            "day_idx": a.day,
            "date": day_date.strftime("%d-%b-%Y"),
            "start_block": a.start_block,
            "blocks_needed": s.blocks_needed,
            "time": t_lbl,
            "room": a.room,
            "room_type": s.room_type,
            "teacher": a.teacher,
            "level": s.level,
        }
        records.append(rec)
        events.append({
            "id": f"ev-{idx}-{s.session_id}",
            "title": s.course_name,
            "start": f"{iso_date}T{t_start}",
            "end": f"{iso_date}T{t_end}",
            "backgroundColor": bg,
            "borderColor": bdr,
            "textColor": fg,
            "extendedProps": rec,
        })

    return records, events


def dataframe_to_records_and_events(
    df: pd.DataFrame,
    semester: str,
    week_num: int = 1,
) -> Tuple[List[Dict], List[Dict]]:
    if df is None or df.empty:
        return [], []
    mon = get_week_monday(semester, week_num=week_num)
    day_to_idx = {d: i for i, d in enumerate(DAYS)}

    records: List[Dict] = []
    events: List[Dict] = []

    for idx, row in df.iterrows():
        day_str = str(row.get("Day", "Monday")).strip()
        d_idx = day_to_idx.get(day_str, 0)
        day_date = mon + timedelta(days=d_idx)
        iso_date = day_date.isoformat()

        t_lbl = str(row.get("Time", "08:00 - 09:30")).strip()
        t_start, t_end = TIME_LABEL_TO_24H.get(
            t_lbl,
            ("18:00:00", "21:00:00") if ("PM" in t_lbl or "06:00" in t_lbl) else ("08:00:00", "09:30:00"),
        )

        rt = str(row.get("RoomType", "Lecture")).strip()
        lvl = str(row.get("Level", "UG/MS")).strip()
        bg, bdr, fg = _event_color(rt, lvl)

        rec = {
            "index": int(idx),
            "course_code": str(row.get("CourseCode", "")).strip(),
            "course": str(row.get("Course", "")).strip(),
            "department": str(row.get("Department", "")).strip(),
            "degree": str(row.get("Degree", row.get("Department", ""))).strip(),
            "curriculum_year": str(row.get("Curriculum", "Standard Curriculum")).strip() or "Standard Curriculum",
            "semester_num": str(row.get("Semester", "-")).strip(),
            "section": str(row.get("Section", "")).strip(),
            "student_group": str(row.get("StudentGroup", "")).strip(),
            "day": day_str,
            "day_idx": d_idx,
            "date": day_date.strftime("%d-%b-%Y"),
            "time": t_lbl,
            "room": str(row.get("Room", "")).strip(),
            "room_type": rt,
            "teacher": str(row.get("Teacher", "TBD")).strip() or "TBD",
            "level": lvl,
        }
        records.append(rec)
        events.append({
            "id": f"pub-{idx}",
            "title": rec["course"],
            "start": f"{iso_date}T{t_start}",
            "end": f"{iso_date}T{t_end}",
            "backgroundColor": bg,
            "borderColor": bdr,
            "textColor": fg,
            "extendedProps": rec,
        })

    return records, events


def load_active_assignments_if_generated(semester: str) -> Tuple[Optional[List[Assignment]], Optional[Dict]]:
    meta_all = load_active_schedule_meta()
    info = meta_all.get(semester)
    if not info:
        return None, None
    fpath = info.get("file", "")
    if not fpath or not os.path.exists(fpath):
        return None, None
    return load_assignments_from_excel(fpath), info


def find_clash_free_moves(assignments: List[Assignment], target_idx: int, rooms: List[Room]) -> List[Dict]:
    if target_idx < 0 or target_idx >= len(assignments):
        return []
    target = assignments[target_idx]
    s = target.session

    room_occ, group_occ, teacher_occ = set(), set(), set()
    for i, a in enumerate(assignments):
        if i == target_idx:
            continue
        for b in a.blocks:
            room_occ.add((a.day, b, a.room))
            group_occ.add((a.day, b, a.session.student_group))
            if a.teacher and a.teacher != "TBD":
                teacher_occ.add((a.day, b, a.teacher))

    valid_starts = [7] if s.level == "PhD" else ([p[0] for p in VALID_LAB_PAIRS] if s.blocks_needed == 2 else list(UG_BLOCKS))
    cand_rooms = [r for r in rooms if r.room_type == s.room_type and r.capacity >= s.class_size]

    moves: List[Dict] = []
    for d in range(5):
        for sb in valid_starts:
            blks = [sb, sb + 1] if s.blocks_needed == 2 else [sb]
            if any((d, b, s.student_group) in group_occ for b in blks):
                continue
            if target.teacher and target.teacher != "TBD":
                if any((d, b, target.teacher) in teacher_occ for b in blks):
                    continue
            for r in cand_rooms:
                if not any((d, b, r.name) in room_occ for b in blks):
                    lbl = (
                        f"{BLOCK_LABELS[sb].split(' - ')[0]} - {BLOCK_LABELS[sb + 1].split(' - ')[1]}"
                        if s.blocks_needed == 2
                        else BLOCK_LABELS[sb]
                    )
                    moves.append({
                        "day_idx": d, "day": DAYS[d], "start_block": sb,
                        "time": lbl, "room": r.name, "capacity": r.capacity,
                    })
                    break
    return moves


def find_free_teachers(
    assignments: List[Assignment],
    course_code: str,
    section: str,
    student_group: str,
    candidate_teachers: List[str],
    course_name: str = "",
) -> List[str]:
    req_slots = []
    teacher_occ = set()
    for a in assignments:
        code_ok = a.session.course_code == course_code
        sec_ok = a.session.section == section and a.session.student_group == student_group
        name_ok = (not course_name) or (a.session.course_name == course_name)
        if code_ok and sec_ok and name_ok:
            for b in a.blocks:
                req_slots.append((a.day, b))
        elif a.teacher and a.teacher != "TBD":
            for b in a.blocks:
                teacher_occ.add((a.day, b, a.teacher))
    return [t for t in candidate_teachers if not any((d, b, t) in teacher_occ for d, b in req_slots)]


def build_rooms_map_with_overflow(rooms: List[Room], assignments: List[Assignment]) -> Dict[str, Room]:
    """
    Returns a complete rooms map including both physical H-9 rooms and any
    any real campus rooms present in loaded assignments.
    Prevents false 'Unknown room' clashes during Teacher Assignment or Rescheduling!
    """
    rmap: Dict[str, Room] = {r.name: r for r in rooms}
    for a in assignments:
        if a.room not in rmap:
            rmap[a.room] = Room(
                name=a.room,
                room_type=a.session.room_type,
                capacity=max(60, a.session.class_size),
            )
    return rmap


def count_teacher_courses_map(assignments: List[Assignment]) -> Dict[str, int]:
    """Counts unique (course_code, section, student_group) courses per teacher across the schedule."""
    seen: Dict[str, set] = {}
    for a in assignments:
        t = (a.teacher or "").strip()
        if not t or t == "TBD":
            continue
        seen.setdefault(t, set()).add((a.session.course_code, a.session.course_name, a.session.section, a.session.student_group))
    return {t: len(s) for t, s in seen.items()}
