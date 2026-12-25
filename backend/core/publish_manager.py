"""
publish_manager.py
------------------
Controls what is officially published to the open Student / Public Portal.
Nothing is visible to students until the Admin explicitly publishes it.
Once the Admin publishes a semester timetable, Daily Classes, Degree Schedules,
and Term Holidays automatically activate on the Student Portal.
"""

import os
import json
from file_io import atomic_write_json as _atomic_write_json_impl

def _atomic_write_json(path: str, payload) -> None:
    _atomic_write_json_impl(path, payload)
from datetime import datetime
from typing import Dict, Optional

PUBLISH_STATE_PATH = "data/published_state.json"

DEFAULT_ANNOUNCEMENT = (
    "The academic timetable for the upcoming semester is currently being finalized "
    "by the Office of the Registrar. Once completed and officially approved, the "
    "complete class schedule, daily classes, exam date sheets, and gazetted holidays "
    "will be announced and made available for download right here."
)


def _blank_term() -> Dict:
    return {
        "timetable_published": False,
        "timetable_file": "",
        "timetable_published_at": "",
        "timetable_published_by": "",
        "midterm_published": False,
        "midterm_file": "",
        "midterm_published_at": "",
        "final_published": False,
        "final_file": "",
        "final_published_at": "",
        "calendar_published": False,
        "calendar_pdf": "",
        "holidays_published": False,
    }


def load_publish_state() -> Dict:
    if os.path.exists(PUBLISH_STATE_PATH):
        with open(PUBLISH_STATE_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
    else:
        data = {
            "active_public_semester": "Fall",
            "announcement_title": "Semester Schedule Announcement",
            "announcement_body": DEFAULT_ANNOUNCEMENT,
            "terms": {
                "Fall": _blank_term(),
                "Spring": _blank_term(),
                "Summer": _blank_term(),
            },
        }
        pass  # Read-only default in memory; only written when Admin publishes/edits

    data.setdefault("active_public_semester", "Fall")
    data.setdefault("announcement_title", "Semester Schedule Announcement")
    data.setdefault("announcement_body", DEFAULT_ANNOUNCEMENT)
    terms = data.setdefault("terms", {})
    for sem in ("Fall", "Spring", "Summer"):
        if sem not in terms:
            terms[sem] = _blank_term()
        else:
            for k, v in _blank_term().items():
                terms[sem].setdefault(k, v)
    return data


def save_publish_state(state: Dict) -> None:
    _atomic_write_json(PUBLISH_STATE_PATH, state)


def get_term_publish_info(semester: str) -> Dict:
    state = load_publish_state()
    return state["terms"].get(semester, _blank_term())


def publish_timetable(
    semester: str,
    excel_path: str,
    published_by: str = "Admin",
    calendar_pdf_path: str = "",
) -> Dict:
    """
    Officially publishes a semester timetable to the Student Portal.
    Automatically activates the Holidays & Daily Classes views for this semester.
    """
    state = load_publish_state()
    ts = datetime.now().strftime("%d %b %Y, %I:%M %p")
    t = state["terms"].setdefault(semester, _blank_term())
    t["timetable_published"] = True
    t["timetable_file"] = excel_path
    t["timetable_published_at"] = ts
    t["timetable_published_by"] = published_by
    t["holidays_published"] = True
    if calendar_pdf_path and os.path.exists(calendar_pdf_path):
        t["calendar_published"] = True
        t["calendar_pdf"] = calendar_pdf_path
    state["active_public_semester"] = semester
    save_publish_state(state)
    return state


def unpublish_timetable(semester: str) -> Dict:
    state = load_publish_state()
    t = state["terms"].setdefault(semester, _blank_term())
    t["timetable_published"] = False
    t["holidays_published"] = False
    save_publish_state(state)
    return state


def publish_exam(
    semester: str,
    exam_type: str,
    excel_path: str,
    published_by: str = "Admin",
) -> Dict:
    state = load_publish_state()
    ts = datetime.now().strftime("%d %b %Y, %I:%M %p")
    t = state["terms"].setdefault(semester, _blank_term())
    if exam_type.lower() == "midterm":
        t["midterm_published"] = True
        t["midterm_file"] = excel_path
        t["midterm_published_at"] = ts
    else:
        t["final_published"] = True
        t["final_file"] = excel_path
        t["final_published_at"] = ts
    save_publish_state(state)
    return state


def unpublish_exam(semester: str, exam_type: str) -> Dict:
    state = load_publish_state()
    t = state["terms"].setdefault(semester, _blank_term())
    if exam_type.lower() == "midterm":
        t["midterm_published"] = False
    else:
        t["final_published"] = False
    save_publish_state(state)
    return state


def publish_calendar(semester: str, pdf_path: str, published_by: str = "Admin") -> Dict:
    state = load_publish_state()
    t = state["terms"].setdefault(semester, _blank_term())
    t["calendar_published"] = True
    t["calendar_pdf"] = pdf_path
    t["holidays_published"] = True
    save_publish_state(state)
    return state


def update_public_announcement(title: str, body: str) -> Dict:
    state = load_publish_state()
    state["announcement_title"] = title.strip() or "Semester Schedule Announcement"
    state["announcement_body"] = body.strip() or DEFAULT_ANNOUNCEMENT
    save_publish_state(state)
    return state


def get_published_semester() -> Optional[str]:
    """Returns the currently published semester for students, or None if nothing is published."""
    state = load_publish_state()
    pref = state.get("active_public_semester", "Fall")
    if state["terms"].get(pref, {}).get("timetable_published"):
        return pref
    for sem in ("Fall", "Spring", "Summer"):
        if state["terms"].get(sem, {}).get("timetable_published"):
            return sem
    return None
