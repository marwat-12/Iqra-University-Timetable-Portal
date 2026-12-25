from dataclasses import dataclass, field
from typing import List, Dict, Optional

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]

BLOCK_WINDOWS: Dict[int, List[str]] = {
    1: ["08:00 - 08:30", "08:31 - 09:00", "09:01 - 09:30"],
    2: ["09:35 - 10:05", "10:06 - 10:35", "10:36 - 11:05"],
    3: ["11:10 - 11:40", "11:41 - 12:10", "12:11 - 12:40"],
    4: ["01:15 - 01:45", "01:46 - 02:15", "02:16 - 02:45"],
    5: ["02:50 - 03:20", "03:21 - 03:50", "03:51 - 04:20"],
    6: ["04:25 - 04:55", "04:56 - 05:25", "05:26 - 05:55"],
    7: ["06:00 - 09:00"],
}

ALL_WINDOWS_ORDERED: List[str] = [
    "08:00 - 08:30", "08:31 - 09:00", "09:01 - 09:30",
    "09:35 - 10:05", "10:06 - 10:35", "10:36 - 11:05",
    "11:10 - 11:40", "11:41 - 12:10", "12:11 - 12:40",
    "12:41 - 01:14",
    "01:15 - 01:45", "01:46 - 02:15", "02:16 - 02:45",
    "02:50 - 03:20", "03:21 - 03:50", "03:51 - 04:20",
    "04:25 - 04:55", "04:56 - 05:25", "05:26 - 05:55",
    "06:00 - 09:00",
]

BLOCK_LABELS: Dict[int, str] = {
    1: "08:00 - 09:30",
    2: "09:35 - 11:05",
    3: "11:10 - 12:40",
    4: "01:15 - 02:45",
    5: "02:50 - 04:20",
    6: "04:25 - 05:55",
    7: "06:00 - 09:00",
}

VALID_LAB_PAIRS = [(1, 2), (2, 3), (4, 5), (5, 6)]
UG_BLOCKS = [1, 2, 3, 4, 5, 6]
PHD_BLOCKS = [7]

@dataclass
class Room:
    name: str
    room_type: str
    capacity: int

@dataclass
class CourseSession:
    session_id: str
    course_id: str
    course_code: str
    course_name: str
    department: str
    section: str
    student_group: str
    level: str
    room_type: str
    blocks_needed: int
    class_size: int
    session_num: int
    is_combined: bool = False
    preferred_teacher: str = ""
    degree: str = ""
    semester_num: str = ""
    curriculum_year: str = ""

@dataclass
class Assignment:
    session: CourseSession
    day: int
    start_block: int
    room: str
    teacher: str = "TBD"

    @property
    def blocks(self) -> List[int]:
        if self.session.blocks_needed == 2:
            return [self.start_block, self.start_block + 1]
        return [self.start_block]

    @property
    def time_label(self) -> str:
        if self.session.blocks_needed == 2:
            s = BLOCK_LABELS[self.start_block].split(" - ")[0]
            e = BLOCK_LABELS[self.start_block + 1].split(" - ")[1]
            return f"{s} - {e}"
        return BLOCK_LABELS[self.start_block]

    @property
    def windows(self) -> List[str]:
        wins = []
        for b in self.blocks:
            wins.extend(BLOCK_WINDOWS[b])
        return wins
