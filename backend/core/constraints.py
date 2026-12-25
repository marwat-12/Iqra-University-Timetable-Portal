from collections import defaultdict
from typing import List, Dict, Tuple
from models import Assignment, Room, VALID_LAB_PAIRS

def check_hard_clashes(assignments: List[Assignment], rooms_map: Dict[str, Room]) -> Tuple[int, List[str]]:
    """Independently checks all hard constraints and returns (clash_count, list_of_messages)."""
    clashes = []
    room_occ = {}
    group_occ = {}
    teacher_occ = {}

    for a in assignments:
        s = a.session
        # 1. Room exists & capacity & type
        r = rooms_map.get(a.room)
        if r is None:
            clashes.append(f"Unknown room {a.room} for {s.session_id}")
        else:
            if r.room_type != s.room_type and not (s.room_type == "Lecture" and r.room_type in ("Computer Lab", "Science/Health Lab")):
                clashes.append(f"Room type mismatch: {s.course_code} needs {s.room_type}, got {a.room} ({r.room_type})")
            if r.capacity < s.class_size:
                clashes.append(f"Capacity exceeded: {s.course_code} ({s.class_size}) in {a.room} ({r.capacity})")

        # 2. Level timing & lab continuity
        if s.level == "PhD" and a.start_block != 7:
            clashes.append(f"PhD course {s.course_code} scheduled outside 6-9 PM")
        if s.level != "PhD" and a.start_block == 7:
            clashes.append(f"UG/MS course {s.course_code} scheduled in PhD slot")
        if s.blocks_needed == 2 and (a.start_block, a.start_block + 1) not in VALID_LAB_PAIRS:
            clashes.append(f"Lab/Studio {s.course_code} not in valid continuous 3-hour pair")

        # 3. Overlap checks (room, student group, teacher)
        for b in a.blocks:
            rkey = (a.day, b, a.room)
            if rkey in room_occ:
                clashes.append(f"Room clash in {a.room} on day {a.day} block {b}: {room_occ[rkey]} vs {s.session_id}")
            else:
                room_occ[rkey] = s.session_id

            gkey = (a.day, b, s.student_group)
            if gkey in group_occ:
                clashes.append(f"Student group clash for {s.student_group} on day {a.day} block {b}: {group_occ[gkey]} vs {s.session_id}")
            else:
                group_occ[gkey] = s.session_id

            if a.teacher and a.teacher != "TBD":
                tkey = (a.day, b, a.teacher)
                if tkey in teacher_occ:
                    clashes.append(f"Teacher clash for {a.teacher} on day {a.day} block {b}: {teacher_occ[tkey]} vs {s.session_id}")
                else:
                    teacher_occ[tkey] = s.session_id

    return len(clashes), clashes

def compute_soft_cost(assignments: List[Assignment]) -> int:
    """
    Soft constraints (lower is better):
    1. Same course scheduled twice on the same day: +10
    2. Idle gaps in a student group's daily schedule: +2 per gap block
    3. Late Friday afternoon (block 5 or 6 on Friday): +1 (shorter Friday preference)
    """
    cost = 0
    course_days = defaultdict(list)
    group_day_blocks = defaultdict(list)

    for a in assignments:
        course_days[a.session.course_id].append(a.day)
        for b in a.blocks:
            if b <= 6:
                group_day_blocks[(a.session.student_group, a.day)].append(b)
            if a.day == 4 and b in (5, 6):
                cost += 1

    for cid, dlist in course_days.items():
        if len(dlist) != len(set(dlist)):
            cost += 10 * (len(dlist) - len(set(dlist)))

    for key, blist in group_day_blocks.items():
        if len(blist) > 1:
            bs = sorted(set(blist))
            span = bs[-1] - bs[0] + 1
            gaps = span - len(bs)
            if gaps > 0:
                cost += 2 * gaps

    return cost

def objective_score(assignments: List[Assignment], rooms_map: Dict[str, Room]) -> Tuple[int, int, int]:
    """Returns (total_cost, hard_clashes, soft_cost)."""
    hard, _ = check_hard_clashes(assignments, rooms_map)
    soft = compute_soft_cost(assignments)
    return hard * 1000 + soft, hard, soft
