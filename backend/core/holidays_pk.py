"""
holidays_pk.py
--------------
Pakistan Public Holidays & Islamic / Eid Holidays Calendar (2026–2027) for
Iqra University (H-9 Campus, Islamabad).

Used by:
- 18-Week / 8-Week Academic Calendar (flags holidays in every teaching week)
- Midterm & Final Exam Scheduler (automatically SKIPS all Pakistan & Eid holidays!)
- Official Academic Calendar PDF (prints full Pakistan & Eid Holiday schedule)
- Editable by Admin (Add or Remove holidays as moon-sighting / govt notifications update).
"""

import os
import json
from datetime import date
from typing import List, Dict, Set, Tuple
import pandas as pd
from file_io import atomic_write_json

HOLIDAYS_PATH = "data/pakistan_holidays.json"

DEFAULT_PK_HOLIDAYS: List[Dict] = [
    # 2026 Pakistan National & Islamic / Eid Holidays
    {"date": "2026-02-05", "name": "Kashmir Solidarity Day", "category": "National Holiday"},
    {"date": "2026-03-20", "name": "Eid-ul-Fitr (Day 1)", "category": "Eid Holiday"},
    {"date": "2026-03-21", "name": "Eid-ul-Fitr (Day 2)", "category": "Eid Holiday"},
    {"date": "2026-03-22", "name": "Eid-ul-Fitr (Day 3)", "category": "Eid Holiday"},
    {"date": "2026-03-23", "name": "Pakistan Day", "category": "National Holiday"},
    {"date": "2026-05-01", "name": "Labour Day", "category": "National Holiday"},
    {"date": "2026-05-27", "name": "Eid-ul-Adha (Day 1)", "category": "Eid Holiday"},
    {"date": "2026-05-28", "name": "Eid-ul-Adha (Day 2)", "category": "Eid Holiday"},
    {"date": "2026-05-29", "name": "Eid-ul-Adha (Day 3)", "category": "Eid Holiday"},
    {"date": "2026-06-25", "name": "Ashura (9th Muharram)", "category": "Islamic Holiday"},
    {"date": "2026-06-26", "name": "Ashura (10th Muharram)", "category": "Islamic Holiday"},
    {"date": "2026-08-14", "name": "Independence Day", "category": "National Holiday"},
    {"date": "2026-08-25", "name": "Eid Milad-un-Nabi (12 Rabi-ul-Awwal)", "category": "Islamic Holiday"},
    {"date": "2026-11-09", "name": "Iqbal Day", "category": "National Holiday"},
    {"date": "2026-12-25", "name": "Quaid-e-Azam Day / Christmas", "category": "National Holiday"},
    # 2027 Pakistan National & Islamic / Eid Holidays
    {"date": "2027-02-05", "name": "Kashmir Solidarity Day", "category": "National Holiday"},
    {"date": "2027-03-10", "name": "Eid-ul-Fitr (Day 1)", "category": "Eid Holiday"},
    {"date": "2027-03-11", "name": "Eid-ul-Fitr (Day 2)", "category": "Eid Holiday"},
    {"date": "2027-03-12", "name": "Eid-ul-Fitr (Day 3)", "category": "Eid Holiday"},
    {"date": "2027-03-23", "name": "Pakistan Day", "category": "National Holiday"},
    {"date": "2027-05-01", "name": "Labour Day", "category": "National Holiday"},
    {"date": "2027-05-17", "name": "Eid-ul-Adha (Day 1)", "category": "Eid Holiday"},
    {"date": "2027-05-18", "name": "Eid-ul-Adha (Day 2)", "category": "Eid Holiday"},
    {"date": "2027-05-19", "name": "Eid-ul-Adha (Day 3)", "category": "Eid Holiday"},
    {"date": "2027-06-15", "name": "Ashura (9th Muharram)", "category": "Islamic Holiday"},
    {"date": "2027-06-16", "name": "Ashura (10th Muharram)", "category": "Islamic Holiday"},
    {"date": "2027-08-14", "name": "Independence Day", "category": "National Holiday"},
    {"date": "2027-08-15", "name": "Eid Milad-un-Nabi (12 Rabi-ul-Awwal)", "category": "Islamic Holiday"},
    {"date": "2027-11-09", "name": "Iqbal Day", "category": "National Holiday"},
    {"date": "2027-12-25", "name": "Quaid-e-Azam Day / Christmas", "category": "National Holiday"},
]


def load_holidays() -> List[Dict]:
    if os.path.exists(HOLIDAYS_PATH):
        with open(HOLIDAYS_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    save_holidays(DEFAULT_PK_HOLIDAYS)
    return list(DEFAULT_PK_HOLIDAYS)


def save_holidays(holidays: List[Dict]) -> None:
    sorted_h = sorted(holidays, key=lambda x: x["date"])
    atomic_write_json(HOLIDAYS_PATH, sorted_h)


def add_holiday(h_date: date, name: str, category: str = "National Holiday") -> Tuple[bool, str]:
    clean_name = str(name or "").strip()
    if not clean_name:
        return False, "Holiday name is required."
    holidays = load_holidays()
    iso = h_date.isoformat()
    if any(h["date"] == iso and h["name"].lower() == clean_name.lower() for h in holidays):
        return False, "This holiday already exists on that date."
    holidays.append({"date": iso, "name": clean_name, "category": category})
    save_holidays(holidays)
    return True, f"Added holiday: {clean_name} ({iso})."


def remove_holiday(h_date_iso: str, name: str) -> Tuple[bool, str]:
    holidays = load_holidays()
    new_list = [h for h in holidays if not (h["date"] == h_date_iso and h["name"] == name)]
    if len(new_list) == len(holidays):
        return False, "Holiday not found."
    save_holidays(new_list)
    return True, f"Removed holiday: {name} ({h_date_iso})."


def get_holiday_map() -> Dict[str, str]:
    """Returns {YYYY-MM-DD: 'Holiday Name'} dictionary."""
    return {h["date"]: h["name"] for h in load_holidays()}


def get_holiday_dates_set() -> Set[str]:
    return set(get_holiday_map().keys())


def get_holidays_in_range(start_d: date, end_d: date) -> List[Dict]:
    s_iso, e_iso = start_d.isoformat(), end_d.isoformat()
    return [h for h in load_holidays() if s_iso <= h["date"] <= e_iso]


def holidays_to_dataframe() -> pd.DataFrame:
    rows = []
    for h in load_holidays():
        d_obj = date.fromisoformat(h["date"])
        rows.append({
            "Date": d_obj.strftime("%d-%b-%Y"),
            "ISO_Date": h["date"],
            "Day": d_obj.strftime("%A"),
            "Holiday_Name": h["name"],
            "Category": h.get("category", "National Holiday"),
        })
    return pd.DataFrame(rows)
