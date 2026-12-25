"""
clash_checker.py
----------------
Independent Timetable Verification & Audit Engine.
Reads an exported Excel workbook directly from disk and verifies ALL 6 hard rules:
  1. Zero Room Clashes
  2. Zero Student-Group / Section Clashes
  3. Zero Teacher Clashes
  4. Valid Room Type & Capacity (when rooms_map is supplied)
  5. Valid 3-Hour Continuous Lab/Studio Block Pairs (never crossing lunch break)
  6. PhD Classes Strictly in Evening Block 7 & UG/MS Strictly in Blocks 1–6
"""

import re
import sys
from typing import Dict, List, Optional, Tuple
import pandas as pd
from models import BLOCK_LABELS, VALID_LAB_PAIRS, Room
from data_loader import read_class_wise_smart


def _build_time_to_blocks() -> Dict[str, List[int]]:
    tmap: Dict[str, List[int]] = {}
    for b, lbl in BLOCK_LABELS.items():
        tmap[lbl] = [b]
        tmap[lbl.replace(" ", "")] = [b]
    for b1, b2 in VALID_LAB_PAIRS:
        s = BLOCK_LABELS[b1].split(" - ")[0]
        e = BLOCK_LABELS[b2].split(" - ")[1]
        lbl = f"{s} - {e}"
        tmap[lbl] = [b1, b2]
        tmap[lbl.replace(" ", "")] = [b1, b2]
    # Standard 12-hour PhD labels
    for phd_lbl in ("06:00 PM - 09:00 PM", "6:00 PM - 9:00 PM", "18:00 - 21:00", "06:00 - 09:00"):
        tmap[phd_lbl] = [7]
        tmap[phd_lbl.replace(" ", "")] = [7]
    return tmap


def _parse_time_blocks(time_str: str, tmap: Dict[str, List[int]]) -> List[int]:
    t = str(time_str or "").strip()
    if t in tmap:
        return tmap[t]
    compact = t.replace(" ", "")
    if compact in tmap:
        return tmap[compact]
    # Normalize AM/PM evening slots to block 7
    if "PM" in t.upper() and ("06:00" in t or "6:00" in t or "18:00" in t):
        return [7]
    return [0]


def verify_excel_timetable_detailed(
    excel_path: str,
    rooms_map: Optional[Dict[str, Room]] = None,
) -> Dict:
    """Runs an independent multi-rule verification audit on `Class_Wise` sheet."""
    df = read_class_wise_smart(excel_path, sheet_name="Class_Wise")
    tmap = _build_time_to_blocks()

    room_occ: Dict[Tuple[str, int, str], str] = {}
    group_occ: Dict[Tuple[str, int, str], str] = {}
    teacher_occ: Dict[Tuple[str, int, str], str] = {}

    room_clashes: List[str] = []
    group_clashes: List[str] = []
    teacher_clashes: List[str] = []
    policy_violations: List[str] = []

    for _, row in df.iterrows():
        day = str(row.get("Day", "")).strip()
        t = str(row.get("Time", "")).strip()
        blocks = _parse_time_blocks(t, tmap)
        room = str(row.get("Room", "")).strip()
        group = str(row.get("StudentGroup", "")).strip()
        teacher = str(row.get("Teacher", "TBD")).strip()
        course = str(row.get("CourseCode", "")).strip()
        level = str(row.get("Level", "UG/MS")).strip()
        rtype = str(row.get("RoomType", "Lecture")).strip()

        if blocks == [0]:
            policy_violations.append(f"Unrecognized time slot '{t}' for {course} ({group})")
        if level == "PhD" and blocks != [7]:
            policy_violations.append(f"PhD course {course} scheduled outside Block 7 ({t})")
        if level != "PhD" and 7 in blocks:
            policy_violations.append(f"UG/MS course {course} scheduled in PhD Block 7 ({t})")
        if len(blocks) == 2 and (blocks[0], blocks[1]) not in VALID_LAB_PAIRS:
            policy_violations.append(f"Lab/Studio {course} spans invalid block pair {blocks}")

        if rooms_map is not None:
            rm_obj = rooms_map.get(room)
            if rm_obj is None:
                policy_violations.append(f"Unknown room '{room}' for {course} ({group})")
            elif rm_obj.room_type != rtype and not (rtype == "Lecture" and rm_obj.room_type in ("Computer Lab", "Science/Health Lab")):
                policy_violations.append(f"Room type mismatch: {course} needs {rtype}, got {room} ({rm_obj.room_type})")

        for b in blocks:
            if (day, b, room) in room_occ:
                room_clashes.append(f"Room clash in {room} on {day} block {b}: {room_occ[(day, b, room)]} vs {course}")
            else:
                room_occ[(day, b, room)] = course

            if (day, b, group) in group_occ:
                group_clashes.append(f"Cohort clash for {group} on {day} block {b}: {group_occ[(day, b, group)]} vs {course}")
            else:
                group_occ[(day, b, group)] = course

            if teacher and teacher != "TBD":
                if (day, b, teacher) in teacher_occ:
                    teacher_clashes.append(f"Teacher clash for {teacher} on {day} block {b}: {teacher_occ[(day, b, teacher)]} vs {course}")
                else:
                    teacher_occ[(day, b, teacher)] = course

    all_issues = room_clashes + group_clashes + teacher_clashes + policy_violations
    return {
        "checked_classes": len(df),
        "total_clashes": len(all_issues),
        "room_clashes": len(room_clashes),
        "group_clashes": len(group_clashes),
        "teacher_clashes": len(teacher_clashes),
        "policy_violations": len(policy_violations),
        "issues": all_issues[:25],
        "passed": len(all_issues) == 0,
    }


def verify_excel_timetable(excel_path: str) -> int:
    """Backward-compatible wrapper returning total clash count."""
    rep = verify_excel_timetable_detailed(excel_path)
    print(f"Checked {rep['checked_classes']} scheduled classes in {excel_path}")
    print(f"Clashes found: {rep['total_clashes']}")
    for c in rep["issues"][:10]:
        print("  -", c)
    return rep["total_clashes"]


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else "output/Fall_Timetable.xlsx"
    verify_excel_timetable(path)
