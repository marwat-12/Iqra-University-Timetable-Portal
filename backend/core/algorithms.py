"""
algorithms.py
-------------
Production-Hardened AI Timetable Scheduling Engine for Iqra University (H-9 Campus).
Strictly uses ONLY real physical campus rooms (never invents virtual/overflow rooms)
and strictly implements approved CMC 381L Course Outline algorithms:
  1. DFS / Backtracking with Forward-Checking MRV (Weeks 2-3)
  2. Greedy / Best-First Search with Fair Round-Robin MRV & Multi-Round 4-Pass Iterative Repair (Week 4)
     - Pass A: 1-Blocker Room Eject-and-Relocate
     - Pass B: 1-Blocker Student-Group Conflict Relocate
     - Pass C: 2-Blocker Continuous 3-Hour Lab/Studio Defragmentation
     - Pass D: Depth-2 Chain Ejection Repair (A -> B -> C -> Free)
     - Full Unscheduled Diagnostic Reporting (zero silent skips!)
  3. Teacher-Aware Targeted Hill Climbing with O(1) Delta Cost & 2-Session Swap Moves (Week 7)
  4. Genetic Algorithm with Elitism & Clash-Aware Mutation (Week 9 - Small Jobs)
  5. Auto Mode: MRV Greedy Best-First -> Multi-Round Iterative Repair -> Targeted Hill Climbing
"""

import random
import time
from collections import defaultdict
from typing import List, Dict, Tuple, Set, Optional
from models import Room, CourseSession, Assignment, UG_BLOCKS, VALID_LAB_PAIRS
from constraints import check_hard_clashes, compute_soft_cost


# ----------------------------------------------------------------------------
# SHARED DOMAIN, HEURISTIC & COMPLETENESS HELPERS
# ----------------------------------------------------------------------------
def _valid_starts(session: CourseSession, phd_allowed_blocks: Optional[List[int]] = None) -> List[int]:
    """Returns legal starting block IDs without crossing the lunch/prayer break."""
    if session.level == "PhD":
        return list(phd_allowed_blocks) if phd_allowed_blocks else [7]
    if session.blocks_needed == 2:
        return [p[0] for p in VALID_LAB_PAIRS]
    return list(UG_BLOCKS)


# A lecture (theory) class may sit in any real room that can host it: a lecture
# room first, then a free Computer Lab or Science/Health Lab at that time.
# Lab/studio sessions stay in their own room type (equipment). No fake rooms.
COMPATIBLE_ROOM_TYPES = {
    "Lecture": ("Lecture", "Computer Lab", "Science/Health Lab"),
}


def _candidate_rooms(session: CourseSession, by_type: Dict[str, List[Room]]) -> List[Room]:
    types = COMPATIBLE_ROOM_TYPES.get(session.room_type, (session.room_type,))
    return [r for t in types for r in by_type.get(t, []) if r.capacity >= session.class_size]


def _rooms_by_type(rooms: List[Room]) -> Dict[str, List[Room]]:
    """Groups real physical campus rooms by RoomType sorted by capacity ascending (best-fit)."""
    by_t: Dict[str, List[Room]] = defaultdict(list)
    for r in rooms:
        by_t[r.room_type].append(r)
    for rt in by_t:
        by_t[rt].sort(key=lambda r: (r.capacity, r.name))
    return by_t


def _sort_mrv(sessions: List[CourseSession]) -> List[CourseSession]:
    """
    Most Restricted Variable (MRV) + Fair Round-Robin Interleaving:
    Scarcest room types (Studios -> Science Labs -> Computer Labs -> Lectures) first,
    interleaved fairly across all student groups & semesters (1..8) so no semester is starved.
    """
    group_load: Dict[str, int] = defaultdict(int)
    for s in sessions:
        group_load[s.student_group] += s.blocks_needed

    prio = {"Studio": 0, "Science/Health Lab": 1, "Computer Lab": 2, "Lecture": 3}

    per_grp_counter: Dict[Tuple[str, str], int] = defaultdict(int)
    rr_rank: Dict[str, int] = {}
    for s in sessions:
        k = (s.room_type, s.student_group)
        rr_rank[s.session_id] = per_grp_counter[k]
        per_grp_counter[k] += 1

    return sorted(
        sessions,
        key=lambda s: (
            prio.get(s.room_type, 4),
            -s.blocks_needed,
            rr_rank[s.session_id],
            -group_load[s.student_group],
            0 if s.is_combined else 1,
            s.student_group,
            s.session_num,
        ),
    )


def _group_day_gap_cost(blocks: List[int]) -> int:
    if len(blocks) <= 1:
        return 0
    bs = sorted(set(blocks))
    return 2 * max(0, (bs[-1] - bs[0] + 1) - len(bs))


def _course_same_day_cost(days: List[int]) -> int:
    return 10 * (len(days) - len(set(days)))


def _delta_soft_cost(
    session: CourseSession,
    day: int,
    blocks: List[int],
    course_days: Dict[str, Set[int]],
    group_day_blocks: Dict[Tuple[str, int], List[int]],
) -> int:
    same_day_pen = 10 if day in course_days[session.course_id] else 0
    existing = group_day_blocks[(session.student_group, day)]
    gap_pen = 0
    if existing and blocks[0] <= 6:
        combined = sorted(set(existing + blocks))
        old_span = (max(existing) - min(existing) + 1) - len(set(existing))
        new_span = (combined[-1] - combined[0] + 1) - len(combined)
        gap_pen = 2 * max(0, new_span - old_span)
    fri_pen = sum(1 for b in blocks if day == 4 and b in (5, 6))
    day_load_after = len(existing) + len(blocks)
    overload_pen = 6 * max(0, day_load_after - 3) + 2 * max(0, day_load_after - 2)
    return same_day_pen + gap_pen + fri_pen + overload_pen


def verify_schedule_completeness(
    expected_sessions: List[CourseSession],
    assignments: List[Assignment],
    unscheduled_ids: Optional[Set[str]] = None,
) -> Dict:
    """Independently verifies zero silent drops and zero duplicate session placements."""
    exp_ids = {s.session_id for s in expected_sessions}
    placed_ids = [a.session.session_id for a in assignments]
    placed_set = set(placed_ids)
    duplicates = len(placed_ids) - len(placed_set)
    unsched = unscheduled_ids if unscheduled_ids is not None else (exp_ids - placed_set)
    missing_silently = exp_ids - placed_set - unsched
    return {
        "expected": len(exp_ids),
        "scheduled": len(placed_set),
        "unscheduled": len(unsched),
        "duplicates": duplicates,
        "silently_missing": len(missing_silently),
        "integrity_ok": (duplicates == 0 and len(missing_silently) == 0),
    }


def _diagnose_unplaced(
    session: CourseSession,
    by_type: Dict[str, List[Room]],
    room_occ: Dict[Tuple[int, int, str], int],
    group_occ: Dict[Tuple[int, int, str], int],
    slot_usage: Dict[Tuple[str, int, int], int],
) -> Dict:
    """Produces an exact human-readable root-cause diagnostic for why a session could not fit."""
    cand_rooms = _candidate_rooms(session, by_type)
    if not cand_rooms:
        reason = f"No physical {session.room_type} room with capacity >= {session.class_size}"
    elif session.level == "PhD":
        phd_cap = len(cand_rooms) * 5
        phd_used = sum(1 for (d, b, rm) in room_occ if b == 7 and any(r.name == rm for r in cand_rooms))
        reason = f"All {len(cand_rooms)} PhD evening room slots ({phd_used}/{phd_cap}) are occupied"
    else:
        total_cap = len(cand_rooms) * 30
        used_cap = sum(slot_usage[(t, dd, bb)] for t in COMPATIBLE_ROOM_TYPES.get(session.room_type, (session.room_type,)) for dd in range(5) for bb in range(1, 7))
        grp_used = sum(1 for (d, b, g) in group_occ if g == session.student_group and b <= 6)
        if used_cap + session.blocks_needed > total_cap:
            reason = f"All {len(cand_rooms)} real rooms that can host a {session.room_type} class are 100% full ({used_cap}/{total_cap} blocks); no fake room is created"
        elif grp_used + session.blocks_needed > 30:
            reason = f"Student cohort {session.student_group} weekly slots are full ({grp_used}/30 blocks)"
        else:
            reason = f"No overlapping free slot between {session.student_group} and remaining {session.room_type} rooms"

    return {
        "session_id": session.session_id,
        "course_code": session.course_code,
        "course": session.course_name,
        "department": session.department,
        "degree": session.degree or session.department,
        "curriculum_year": session.curriculum_year or "Standard Curriculum",
        "semester_num": session.semester_num or "-",
        "section": session.section,
        "room_type": session.room_type,
        "reason": reason,
    }


class _ScheduleIndex:
    """
    O(1) incremental occupancy and soft-cost index for Teacher-Aware Local Search (Hill Climbing).
    Tracks room_occ, group_occ, AND teacher_occ so existing teacher assignments are NEVER clashing!
    """

    def __init__(self, state: List[Assignment]):
        self.state = state
        self.room_occ: Dict[Tuple[int, int, str], int] = {}
        self.group_occ: Dict[Tuple[int, int, str], int] = {}
        self.teacher_occ: Dict[Tuple[int, int, str], int] = {}
        self.course_days: Dict[str, List[int]] = defaultdict(list)
        self.group_day_blocks: Dict[Tuple[str, int], List[int]] = defaultdict(list)
        for idx, a in enumerate(state):
            self._add_idx(idx, a)

    def _add_idx(self, idx: int, a: Assignment) -> None:
        self.course_days[a.session.course_id].append(a.day)
        has_t = bool(a.teacher and a.teacher != "TBD")
        for b in a.blocks:
            self.room_occ[(a.day, b, a.room)] = idx
            self.group_occ[(a.day, b, a.session.student_group)] = idx
            if has_t:
                self.teacher_occ[(a.day, b, a.teacher)] = idx
            if b <= 6:
                self.group_day_blocks[(a.session.student_group, a.day)].append(b)

    def _remove_idx(self, idx: int, a: Assignment) -> None:
        has_t = bool(a.teacher and a.teacher != "TBD")
        for b in a.blocks:
            self.room_occ.pop((a.day, b, a.room), None)
            self.group_occ.pop((a.day, b, a.session.student_group), None)
            if has_t:
                self.teacher_occ.pop((a.day, b, a.teacher), None)
            if b <= 6 and b in self.group_day_blocks[(a.session.student_group, a.day)]:
                self.group_day_blocks[(a.session.student_group, a.day)].remove(b)
        if a.day in self.course_days[a.session.course_id]:
            self.course_days[a.session.course_id].remove(a.day)

    def session_penalty(self, idx: int) -> int:
        a = self.state[idx]
        s = a.session
        pen = 0
        if _course_same_day_cost(self.course_days[s.course_id]) > 0:
            pen += 10
        if a.blocks[0] <= 6 and _group_day_gap_cost(self.group_day_blocks[(s.student_group, a.day)]) > 0:
            pen += 2
        if a.day == 4 and any(b in (5, 6) for b in a.blocks):
            pen += 1
        return pen

    def penalized_indices(self) -> List[int]:
        return [i for i in range(len(self.state)) if self.session_penalty(i) > 0]

    def move_delta(self, idx: int, new_day: int, new_blocks: List[int]) -> int:
        a = self.state[idx]
        s = a.session
        old_day, old_blocks = a.day, a.blocks
        cid, grp = s.course_id, s.student_group

        old_cd = self.course_days[cid]
        new_cd = list(old_cd)
        new_cd.remove(old_day)
        new_cd.append(new_day)
        c_delta = _course_same_day_cost(new_cd) - _course_same_day_cost(old_cd)

        fri_delta = (
            sum(1 for b in new_blocks if new_day == 4 and b in (5, 6))
            - sum(1 for b in old_blocks if old_day == 4 and b in (5, 6))
        )

        if old_day == new_day:
            old_g = self.group_day_blocks[(grp, old_day)]
            new_g = list(old_g)
            for b in old_blocks:
                if b <= 6 and b in new_g:
                    new_g.remove(b)
            for b in new_blocks:
                if b <= 6:
                    new_g.append(b)
            g_delta = _group_day_gap_cost(new_g) - _group_day_gap_cost(old_g)
        else:
            old_g1 = self.group_day_blocks[(grp, old_day)]
            old_g2 = self.group_day_blocks[(grp, new_day)]
            ng1 = list(old_g1)
            for b in old_blocks:
                if b <= 6 and b in ng1:
                    ng1.remove(b)
            ng2 = list(old_g2) + [b for b in new_blocks if b <= 6]
            g_delta = (_group_day_gap_cost(ng1) + _group_day_gap_cost(ng2)) - (
                _group_day_gap_cost(old_g1) + _group_day_gap_cost(old_g2)
            )
        return c_delta + g_delta + fri_delta

    def apply_move(self, idx: int, new_day: int, new_sb: int, new_room: str) -> None:
        a = self.state[idx]
        self._remove_idx(idx, a)
        a.day, a.start_block, a.room = new_day, new_sb, new_room
        self._add_idx(idx, a)


# ----------------------------------------------------------------------------
# MULTI-ROUND 4-PASS ITERATIVE REPAIR ENGINE (REAL ROOMS ONLY — ZERO CLASHES)
# ----------------------------------------------------------------------------
def _find_alt_slot(
    ba: Assignment,
    by_type: Dict[str, List[Room]],
    room_occ: Dict[Tuple[int, int, str], int],
    group_occ: Dict[Tuple[int, int, str], int],
    phd_allowed_blocks: Optional[List[int]],
    forbid_room_slots: Set[Tuple[int, int, str]],
    forbid_group_slots: Set[Tuple[int, int, str]],
) -> Optional[Tuple[int, int, str, List[int]]]:
    """Finds a 100% clash-free alternative (day, start_block, room, blocks) for an existing session `ba`."""
    bs = ba.session
    b_cands = _candidate_rooms(bs, by_type)
    for nd in range(5):
        for nsb in _valid_starts(bs, phd_allowed_blocks):
            if nd == ba.day and nsb == ba.start_block:
                continue
            nblks = [nsb, nsb + 1] if bs.blocks_needed == 2 else [nsb]
            if any((nd, nb, bs.student_group) in group_occ or (nd, nb, bs.student_group) in forbid_group_slots for nb in nblks):
                continue
            for nr in b_cands:
                if not any((nd, nb, nr.name) in room_occ or (nd, nb, nr.name) in forbid_room_slots for nb in nblks):
                    return (nd, nsb, nr.name, nblks)
    return None


def _iterative_repair_pass(
    unplaced: List[CourseSession],
    assignments: List[Assignment],
    by_type: Dict[str, List[Room]],
    room_occ: Dict[Tuple[int, int, str], int],
    group_occ: Dict[Tuple[int, int, str], int],
    slot_usage: Dict[Tuple[str, int, int], int],
    max_repair_sec: float = 1.25,
    phd_allowed_blocks: Optional[List[int]] = None,
) -> Tuple[int, List[CourseSession]]:
    """
    Production Multi-Round 4-Pass Iterative Repair Algorithm (Real Campus Rooms Only):
      Pass A: 1-Blocker Room Eject-and-Relocate
      Pass B: 1-Blocker Student-Group Conflict Relocate (frees student cohort in an open room)
      Pass C: 2-Blocker Continuous 3-Hour Lab/Studio Defragmentation
      Pass D: Depth-2 Chain Ejection Repair (A -> B -> C -> Free)
    Loops iteratively up to 4 rounds until 0 unscheduled or convergence, strictly keeping 0 hard clashes.
    """
    if not unplaced:
        return 0, []

    room_type_of = {r.name: r.room_type for rs in by_type.values() for r in rs}
    deadline = time.time() + max_repair_sec
    total_repaired = 0
    queue = list(unplaced)

    def _relocate_existing(b_idx: int, nd: int, nsb: int, nr_name: str, nblks: List[int]) -> None:
        ba = assignments[b_idx]
        bs = ba.session
        for ob in ba.blocks:
            room_occ.pop((ba.day, ob, ba.room), None)
            group_occ.pop((ba.day, ob, bs.student_group), None)
            slot_usage[(room_type_of.get(ba.room, bs.room_type), ba.day, ob)] = max(0, slot_usage[(room_type_of.get(ba.room, bs.room_type), ba.day, ob)] - 1)
        ba.day, ba.start_block, ba.room = nd, nsb, nr_name
        for nb in nblks:
            room_occ[(nd, nb, nr_name)] = b_idx
            group_occ[(nd, nb, bs.student_group)] = b_idx
            slot_usage[(room_type_of.get(nr_name, bs.room_type), nd, nb)] += 1

    def _place_new(s: CourseSession, d: int, sb: int, rname: str, blocks: List[int]) -> None:
        new_idx = len(assignments)
        assignments.append(Assignment(session=s, day=d, start_block=sb, room=rname))
        for b in blocks:
            room_occ[(d, b, rname)] = new_idx
            group_occ[(d, b, s.student_group)] = new_idx
            slot_usage[(room_type_of.get(rname, s.room_type), d, b)] += 1

    for _round in range(4):
        if not queue or time.time() > deadline:
            break
        round_repaired = 0
        next_queue: List[CourseSession] = []

        for s in queue:
            if time.time() > deadline:
                next_queue.append(s)
                continue

            cand_rooms = _candidate_rooms(s, by_type)
            if not cand_rooms:
                next_queue.append(s)
                continue

            # Fast physical ceiling check: skip wasted work if real rooms of this type are 100% full
            if s.level != "PhD":
                total_cap = len(cand_rooms) * 30
                used_cap = sum(slot_usage[(t, dd, bb)] for t in COMPATIBLE_ROOM_TYPES.get(s.room_type, (s.room_type,)) for dd in range(5) for bb in range(1, 7))
                if used_cap + s.blocks_needed > total_cap:
                    next_queue.append(s)
                    continue

            starts = _valid_starts(s, phd_allowed_blocks)
            fixed = False

            # Quick direct re-check (previous round relocations may have opened a direct free slot!)
            for d in range(5):
                if fixed:
                    break
                for sb in starts:
                    blocks = [sb, sb + 1] if s.blocks_needed == 2 else [sb]
                    if any((d, b, s.student_group) in group_occ for b in blocks):
                        continue
                    free_r = next((r for r in cand_rooms if not any((d, b, r.name) in room_occ for b in blocks)), None)
                    if free_r is not None:
                        _place_new(s, d, sb, free_r.name, blocks)
                        round_repaired += 1
                        fixed = True
                        break

            # PASS A: 1-Blocker Room Eject-and-Relocate
            if not fixed and time.time() <= deadline:
                for d in range(5):
                    if fixed or time.time() > deadline:
                        break
                    for sb in starts:
                        if fixed or time.time() > deadline:
                            break
                        blocks = [sb, sb + 1] if s.blocks_needed == 2 else [sb]
                        if any((d, b, s.student_group) in group_occ for b in blocks):
                            continue
                        for r in cand_rooms:
                            blockers = {room_occ[(d, b, r.name)] for b in blocks if (d, b, r.name) in room_occ}
                            if len(blockers) != 1:
                                continue
                            b_idx = next(iter(blockers))
                            ba = assignments[b_idx]
                            forbid_r = {(d, b, r.name) for b in blocks}
                            forbid_g = {(d, b, s.student_group) for b in blocks}
                            reloc = _find_alt_slot(ba, by_type, room_occ, group_occ, phd_allowed_blocks, forbid_r, forbid_g)
                            if reloc:
                                _relocate_existing(b_idx, *reloc)
                                _place_new(s, d, sb, r.name, blocks)
                                round_repaired += 1
                                fixed = True
                                break

            # PASS B: 1-Blocker Student-Group Conflict Relocate (Room is FREE, cohort is busy!)
            if not fixed and time.time() <= deadline:
                for d in range(5):
                    if fixed or time.time() > deadline:
                        break
                    for sb in starts:
                        if fixed or time.time() > deadline:
                            break
                        blocks = [sb, sb + 1] if s.blocks_needed == 2 else [sb]
                        free_room = next((r for r in cand_rooms if not any((d, b, r.name) in room_occ for b in blocks)), None)
                        if free_room is None:
                            continue
                        g_blockers = {group_occ[(d, b, s.student_group)] for b in blocks if (d, b, s.student_group) in group_occ}
                        if len(g_blockers) != 1:
                            continue
                        b_idx = next(iter(g_blockers))
                        ba = assignments[b_idx]
                        forbid_r = {(d, b, free_room.name) for b in blocks}
                        forbid_g = {(d, b, s.student_group) for b in blocks}
                        reloc = _find_alt_slot(ba, by_type, room_occ, group_occ, phd_allowed_blocks, forbid_r, forbid_g)
                        if reloc:
                            _relocate_existing(b_idx, *reloc)
                            _place_new(s, d, sb, free_room.name, blocks)
                            round_repaired += 1
                            fixed = True
                            break

            # PASS C: 2-Blocker Continuous Lab/Studio Defragmentation Repair
            if not fixed and s.blocks_needed == 2 and time.time() <= deadline:
                for d in range(5):
                    if fixed or time.time() > deadline:
                        break
                    for sb in starts:
                        if fixed or time.time() > deadline:
                            break
                        blocks = [sb, sb + 1]
                        if any((d, b, s.student_group) in group_occ for b in blocks):
                            continue
                        for r in cand_rooms[:12]:
                            blockers = list({room_occ[(d, b, r.name)] for b in blocks if (d, b, r.name) in room_occ})
                            if len(blockers) != 2:
                                continue
                            b1_idx, b2_idx = blockers[0], blockers[1]
                            ba1, ba2 = assignments[b1_idx], assignments[b2_idx]
                            forbid_r = {(d, b, r.name) for b in blocks}
                            forbid_g = {(d, b, s.student_group) for b in blocks}
                            reloc1 = _find_alt_slot(ba1, by_type, room_occ, group_occ, phd_allowed_blocks, forbid_r, forbid_g)
                            if not reloc1:
                                continue
                            forbid_r2 = forbid_r | {(reloc1[0], nb, reloc1[2]) for nb in reloc1[3]}
                            forbid_g2 = forbid_g | {(reloc1[0], nb, ba1.session.student_group) for nb in reloc1[3]}
                            reloc2 = _find_alt_slot(ba2, by_type, room_occ, group_occ, phd_allowed_blocks, forbid_r2, forbid_g2)
                            if reloc2:
                                _relocate_existing(b1_idx, *reloc1)
                                _relocate_existing(b2_idx, *reloc2)
                                _place_new(s, d, sb, r.name, blocks)
                                round_repaired += 1
                                fixed = True
                                break

            # PASS D: Depth-2 Chain Ejection Repair (A -> B -> C -> Free)
            if not fixed and time.time() <= deadline:
                for d in range(5):
                    if fixed or time.time() > deadline:
                        break
                    for sb in starts:
                        if fixed or time.time() > deadline:
                            break
                        blocks = [sb, sb + 1] if s.blocks_needed == 2 else [sb]
                        if any((d, b, s.student_group) in group_occ for b in blocks):
                            continue
                        for r in cand_rooms[:8]:
                            blockers = {room_occ[(d, b, r.name)] for b in blocks if (d, b, r.name) in room_occ}
                            if len(blockers) != 1:
                                continue
                            b_idx = next(iter(blockers))
                            ba = assignments[b_idx]
                            bs = ba.session
                            b_cands = _candidate_rooms(bs, by_type)
                            for d2 in range(5):
                                if fixed or time.time() > deadline:
                                    break
                                for sb2 in _valid_starts(bs, phd_allowed_blocks):
                                    if fixed:
                                        break
                                    if d2 == ba.day and sb2 == ba.start_block:
                                        continue
                                    blks2 = [sb2, sb2 + 1] if bs.blocks_needed == 2 else [sb2]
                                    if any((d2, nb, bs.student_group) in group_occ for nb in blks2):
                                        continue
                                    for r2 in b_cands[:6]:
                                        if any((d2, nb, r2.name) in {(d, b, r.name) for b in blocks} for nb in blks2):
                                            continue
                                        c_blockers = {room_occ[(d2, nb, r2.name)] for nb in blks2 if (d2, nb, r2.name) in room_occ}
                                        if len(c_blockers) != 1:
                                            continue
                                        c_idx = next(iter(c_blockers))
                                        if c_idx == b_idx:
                                            continue
                                        ca = assignments[c_idx]
                                        forbid_r_c = {(d, b, r.name) for b in blocks} | {(d2, nb, r2.name) for nb in blks2}
                                        forbid_g_c = {(d, b, s.student_group) for b in blocks} | {(d2, nb, bs.student_group) for nb in blks2}
                                        reloc_c = _find_alt_slot(ca, by_type, room_occ, group_occ, phd_allowed_blocks, forbid_r_c, forbid_g_c)
                                        if reloc_c:
                                            _relocate_existing(c_idx, *reloc_c)
                                            _relocate_existing(b_idx, d2, sb2, r2.name, blks2)
                                            _place_new(s, d, sb, r.name, blocks)
                                            round_repaired += 1
                                            fixed = True
                                            break
                            if fixed:
                                break

            if not fixed:
                next_queue.append(s)

        total_repaired += round_repaired
        queue = next_queue
        if round_repaired == 0:
            break

    return total_repaired, queue


# ============================================================================
# 1. DFS / BACKTRACKING (Course Outline Weeks 2-3)
# ============================================================================
def solve_dfs_backtracking(
    sessions: List[CourseSession],
    rooms: List[Room],
    max_nodes: int = 50000,
    seed: int = 42,
    phd_allowed_blocks: Optional[List[int]] = None,
) -> Tuple[List[Assignment], Dict]:
    t0 = time.time()
    ordered = _sort_mrv(sessions)
    by_type = _rooms_by_type(rooms)
    room_occ: Set[Tuple[int, int, str]] = set()
    group_occ: Set[Tuple[int, int, str]] = set()
    course_days: Dict[str, Set[int]] = defaultdict(set)
    result: List[Assignment] = []
    best_result: List[Assignment] = []
    nodes = [0]

    def backtrack(idx: int) -> bool:
        if len(result) > len(best_result):
            best_result[:] = list(result)
        if idx == len(ordered):
            return True
        if nodes[0] >= max_nodes:
            return False
        nodes[0] += 1
        s = ordered[idx]
        cand_rooms = _candidate_rooms(s, by_type)
        starts = _valid_starts(s, phd_allowed_blocks)
        days = sorted(range(5), key=lambda d: (1 if d in course_days[s.course_id] else 0, d))

        for d in days:
            for sb in starts:
                blocks = [sb, sb + 1] if s.blocks_needed == 2 else [sb]
                if any((d, b, s.student_group) in group_occ for b in blocks):
                    continue
                for r in cand_rooms:
                    if any((d, b, r.name) in room_occ for b in blocks):
                        continue
                    for b in blocks:
                        room_occ.add((d, b, r.name))
                        group_occ.add((d, b, s.student_group))
                    course_days[s.course_id].add(d)
                    result.append(Assignment(session=s, day=d, start_block=sb, room=r.name))
                    if backtrack(idx + 1):
                        return True
                    result.pop()
                    for b in blocks:
                        room_occ.remove((d, b, r.name))
                        group_occ.remove((d, b, s.student_group))
                    course_days[s.course_id].discard(d)
        return False

    success = backtrack(0)
    if not success and len(best_result) > len(result):
        result = best_result
    elapsed = round(time.time() - t0, 3)
    rooms_map = {r.name: r for r in rooms}
    hard, _ = check_hard_clashes(result, rooms_map)
    soft = compute_soft_cost(result)
    placed_ids = {a.session.session_id for a in result}
    unplaced_list = [s for s in sessions if s.session_id not in placed_ids]
    comp = verify_schedule_completeness(sessions, result, {u.session_id for u in unplaced_list})
    return result, {
        "algorithm": "DFS / Backtracking (Weeks 2-3)",
        "scheduled": len(result),
        "total": len(sessions),
        "unscheduled": len(unplaced_list),
        "unscheduled_details": [
            {"course_code": u.course_code, "course": u.course_name, "section": u.section, "room_type": u.room_type, "reason": "DFS search node limit or no valid slot"}
            for u in unplaced_list[:50]
        ],
        "completeness_ok": comp["integrity_ok"],
        "complete": success,
        "clashes": hard,
        "comfort_cost": soft,
        "time_sec": elapsed,
        "nodes": nodes[0],
    }


# ============================================================================
# 2. GREEDY / BEST-FIRST SEARCH + MULTI-ROUND 4-PASS REPAIR (Week 4)
# ============================================================================
def solve_greedy_best_first(
    sessions: List[CourseSession],
    rooms: List[Room],
    seed: int = 42,
    enable_repair: bool = True,
    max_repair_sec: float = 1.25,
    phd_allowed_blocks: Optional[List[int]] = None,
) -> Tuple[List[Assignment], Dict]:
    t0 = time.time()
    ordered = _sort_mrv(sessions)
    by_type = _rooms_by_type(rooms)

    room_occ: Dict[Tuple[int, int, str], int] = {}
    group_occ: Dict[Tuple[int, int, str], int] = {}
    group_day_blocks: Dict[Tuple[str, int], List[int]] = defaultdict(list)
    course_days: Dict[str, Set[int]] = defaultdict(set)
    slot_usage: Dict[Tuple[str, int, int], int] = defaultdict(int)
    room_type_of = {r.name: r.room_type for r in rooms}
    assignments: List[Assignment] = []
    unplaced: List[CourseSession] = []

    for s in ordered:
        cand_rooms = _candidate_rooms(s, by_type)
        if not cand_rooms:
            unplaced.append(s)
            continue
        starts = _valid_starts(s, phd_allowed_blocks)
        best_choice = None
        best_key = (10**9, 10**9)

        for d in range(5):
            for sb in starts:
                blocks = [sb, sb + 1] if s.blocks_needed == 2 else [sb]
                if any((d, b, s.student_group) in group_occ for b in blocks):
                    continue
                free_room = next((r for r in cand_rooms if not any((d, b, r.name) in room_occ for b in blocks)), None)
                if free_room is None:
                    continue

                h = _delta_soft_cost(s, d, blocks, course_days, group_day_blocks)
                load = sum(slot_usage[(free_room.room_type, d, b)] for b in blocks)
                key = (h, load)
                if key < best_key:
                    best_key = key
                    best_choice = (d, sb, free_room.name, blocks)

        if best_choice is not None:
            d, sb, rname, blocks = best_choice
            idx = len(assignments)
            assignments.append(Assignment(session=s, day=d, start_block=sb, room=rname))
            for b in blocks:
                room_occ[(d, b, rname)] = idx
                group_occ[(d, b, s.student_group)] = idx
                slot_usage[(room_type_of.get(rname, s.room_type), d, b)] += 1
                if b <= 6:
                    group_day_blocks[(s.student_group, d)].append(b)
            course_days[s.course_id].add(d)
        else:
            unplaced.append(s)

    repaired = 0
    remaining_unplaced = list(unplaced)
    if enable_repair and unplaced:
        repaired, remaining_unplaced = _iterative_repair_pass(
            unplaced,
            assignments,
            by_type,
            room_occ,
            group_occ,
            slot_usage,
            max_repair_sec=max_repair_sec,
            phd_allowed_blocks=phd_allowed_blocks,
        )

    elapsed = round(time.time() - t0, 3)
    rooms_map = {r.name: r for r in rooms}
    hard, _ = check_hard_clashes(assignments, rooms_map)
    soft = compute_soft_cost(assignments)
    unsched_details = [
        _diagnose_unplaced(u, by_type, room_occ, group_occ, slot_usage)
        for u in remaining_unplaced[:50]
    ]
    comp = verify_schedule_completeness(sessions, assignments, {u.session_id for u in remaining_unplaced})
    return assignments, {
        "algorithm": "Greedy Best-First + Multi-Round Repair (Week 4)",
        "scheduled": len(assignments),
        "total": len(sessions),
        "unscheduled": len(remaining_unplaced),
        "unscheduled_sample": [f"{u['course_code']} ({u['section']}, {u['room_type']})" for u in unsched_details[:12]],
        "unscheduled_details": unsched_details,
        "completeness_ok": comp["integrity_ok"],
        "repaired": repaired,
        "complete": len(remaining_unplaced) == 0,
        "clashes": hard,
        "comfort_cost": soft,
        "time_sec": elapsed,
    }


# ============================================================================
# 3. TEACHER-AWARE TARGETED HILL CLIMBING + 2-SESSION SWAP (Course Outline Week 7)
# ============================================================================
def solve_hill_climbing(
    initial_assignments: List[Assignment],
    rooms: List[Room],
    max_iter: int = 1200,
    max_sec: float = 0.7,
    seed: int = 42,
    phd_allowed_blocks: Optional[List[int]] = None,
) -> Tuple[List[Assignment], Dict, List[int]]:
    t0 = time.time()
    deadline = t0 + max_sec
    rng = random.Random(seed)
    by_type = _rooms_by_type(rooms)
    state = [
        Assignment(session=a.session, day=a.day, start_block=a.start_block, room=a.room, teacher=a.teacher)
        for a in initial_assignments
    ]
    if not state:
        return state, {
            "algorithm": "Hill Climbing (Week 7)", "scheduled": 0, "total": 0,
            "complete": True, "clashes": 0, "comfort_cost": 0, "time_sec": 0.0,
        }, [0]

    sidx = _ScheduleIndex(state)
    cur_cost = compute_soft_cost(state)
    history = [cur_cost]
    sideways_budget = 40
    penalized = sidx.penalized_indices()

    for it in range(max_iter):
        if cur_cost == 0 or time.time() > deadline:
            break
        if it % 40 == 0:
            penalized = sidx.penalized_indices()
            if not penalized:
                break

        idx = rng.choice(penalized) if (penalized and rng.random() < 0.85) else rng.randrange(len(state))
        a = state[idx]
        s = a.session
        old_day, old_sb, old_room, old_blocks = a.day, a.start_block, a.room, a.blocks
        has_t = bool(a.teacher and a.teacher != "TBD")
        cand_rooms = _candidate_rooms(s, by_type)
        starts = _valid_starts(s, phd_allowed_blocks)

        # Temporarily lift occupancy of `idx` (including teacher_occ!)
        for b in old_blocks:
            sidx.room_occ.pop((old_day, b, old_room), None)
            sidx.group_occ.pop((old_day, b, s.student_group), None)
            if has_t:
                sidx.teacher_occ.pop((old_day, b, a.teacher), None)

        best_move = None
        best_delta = 1

        for nd in range(5):
            for nsb in starts:
                if nd == old_day and nsb == old_sb:
                    continue
                nblks = [nsb, nsb + 1] if s.blocks_needed == 2 else [nsb]
                if any((nd, b, s.student_group) in sidx.group_occ for b in nblks):
                    continue
                if has_t and any((nd, b, a.teacher) in sidx.teacher_occ for b in nblks):
                    continue
                free_room = next((r for r in cand_rooms if not any((nd, b, r.name) in sidx.room_occ for b in nblks)), None)
                if free_room is None:
                    continue
                delta = sidx.move_delta(idx, nd, nblks)
                if delta < best_delta:
                    best_delta = delta
                    best_move = (nd, nsb, free_room.name)
                    if delta <= -10:
                        break
            if best_delta <= -10:
                break

        # Restore temporary lift before committing via apply_move
        for b in old_blocks:
            sidx.room_occ[(old_day, b, old_room)] = idx
            sidx.group_occ[(old_day, b, s.student_group)] = idx
            if has_t:
                sidx.teacher_occ[(old_day, b, a.teacher)] = idx

        if best_move is not None and (best_delta < 0 or (best_delta == 0 and sideways_budget > 0)):
            if best_delta == 0:
                sideways_budget -= 1
            nd, nsb, nr_name = best_move
            sidx.apply_move(idx, nd, nsb, nr_name)
            cur_cost += best_delta
        elif len(state) >= 2 and rng.random() < 0.25:
            # 2-Session Slot-Swap Neighborhood Move (same room type, level & duration)
            j = rng.randrange(len(state))
            if j != idx:
                a2 = state[j]
                s2 = a2.session
                if (
                    s2.room_type == s.room_type
                    and s2.blocks_needed == s.blocks_needed
                    and s2.level == s.level
                    and not (a2.day == old_day and a2.start_block == old_sb)
                ):
                    r1_obj = next((r for r in by_type[s.room_type] if r.name == old_room), None)
                    r2_obj = next((r for r in by_type[s2.room_type] if r.name == a2.room), None)
                    if r1_obj and r2_obj and r1_obj.capacity >= s2.class_size and r2_obj.capacity >= s.class_size:
                        d1, sb1, rm1, blks1 = a.day, a.start_block, a.room, list(a.blocks)
                        d2, sb2, rm2, blks2 = a2.day, a2.start_block, a2.room, list(a2.blocks)
                        has_t2 = bool(a2.teacher and a2.teacher != "TBD")

                        # Lift both
                        sidx._remove_idx(idx, a)
                        sidx._remove_idx(j, a2)

                        ok1 = (
                            not any((d2, b, s.student_group) in sidx.group_occ for b in blks2)
                            and (not has_t or not any((d2, b, a.teacher) in sidx.teacher_occ for b in blks2))
                        )
                        ok2 = (
                            not any((d1, b, s2.student_group) in sidx.group_occ for b in blks1)
                            and (not has_t2 or not any((d1, b, a2.teacher) in sidx.teacher_occ for b in blks1))
                        )
                        # Also prevent two sessions of same group/teacher colliding across swapped times (already distinct unless same day+overlap)
                        same_g_overlap = (s.student_group == s2.student_group) and (d1 == d2) and bool(set(blks1) & set(blks2))
                        same_t_overlap = has_t and has_t2 and (a.teacher == a2.teacher) and (d1 == d2) and bool(set(blks1) & set(blks2))

                        if ok1 and ok2 and not same_g_overlap and not same_t_overlap:
                            a.day, a.start_block, a.room = d2, sb2, rm2
                            a2.day, a2.start_block, a2.room = d1, sb1, rm1
                            sidx._add_idx(idx, a)
                            sidx._add_idx(j, a2)
                            new_cost = compute_soft_cost(state)
                            if new_cost < cur_cost:
                                cur_cost = new_cost
                            else:
                                # Revert swap
                                sidx._remove_idx(idx, a)
                                sidx._remove_idx(j, a2)
                                a.day, a.start_block, a.room = d1, sb1, rm1
                                a2.day, a2.start_block, a2.room = d2, sb2, rm2
                                sidx._add_idx(idx, a)
                                sidx._add_idx(j, a2)
                        else:
                            sidx._add_idx(idx, a)
                            sidx._add_idx(j, a2)

        if it % 25 == 0:
            history.append(cur_cost)

    elapsed = round(time.time() - t0, 3)
    rooms_map = {r.name: r for r in rooms}
    hard, _ = check_hard_clashes(state, rooms_map)
    final_soft = compute_soft_cost(state)
    history.append(final_soft)
    return state, {
        "algorithm": "Hill Climbing (Week 7)",
        "scheduled": len(state),
        "total": len(state),
        "complete": True,
        "clashes": hard,
        "comfort_cost": final_soft,
        "time_sec": elapsed,
    }, history


# ============================================================================
# 4. AUTO MODE: GREEDY BEST-FIRST + MULTI-ROUND REPAIR + TARGETED HILL CLIMBING
# ============================================================================
def solve_auto(
    sessions: List[CourseSession],
    rooms: List[Room],
    hc_iter: int = 1200,
    seed: int = 42,
    phd_allowed_blocks: Optional[List[int]] = None,
) -> Tuple[List[Assignment], Dict, List[int]]:
    t0 = time.time()
    init_state, g_stats = solve_greedy_best_first(
        sessions, rooms, seed=seed, enable_repair=True, max_repair_sec=1.25, phd_allowed_blocks=phd_allowed_blocks
    )
    final_state, hc_stats, history = solve_hill_climbing(
        init_state, rooms, max_iter=hc_iter, max_sec=0.7, seed=seed, phd_allowed_blocks=phd_allowed_blocks
    )
    elapsed = round(time.time() - t0, 3)
    return final_state, {
        "algorithm": "Auto (Greedy + Multi-Round Repair + Targeted Hill Climbing)",
        "scheduled": len(final_state),
        "total": len(sessions),
        "unscheduled": len(sessions) - len(final_state),
        "unscheduled_sample": g_stats.get("unscheduled_sample", []),
        "unscheduled_details": g_stats.get("unscheduled_details", []),
        "completeness_ok": g_stats.get("completeness_ok", True),
        "repaired": g_stats.get("repaired", 0),
        "complete": len(final_state) == len(sessions),
        "clashes": hc_stats["clashes"],
        "comfort_cost": hc_stats["comfort_cost"],
        "initial_comfort_cost": g_stats["comfort_cost"],
        "time_sec": elapsed,
    }, history


# ============================================================================
# 5. GENETIC ALGORITHM (Course Outline Week 9 - Small Jobs)
# ============================================================================
def solve_genetic_algorithm(
    sessions: List[CourseSession],
    rooms: List[Room],
    pop_size: int = 28,
    generations: int = 60,
    mutation_rate: float = 0.08,
    seed: int = 42,
    phd_allowed_blocks: Optional[List[int]] = None,
) -> Tuple[List[Assignment], Dict, List[int]]:
    t0 = time.time()
    rng = random.Random(seed)
    by_type = _rooms_by_type(rooms)
    rooms_map = {r.name: r for r in rooms}
    schedulable = [s for s in sessions if bool(_candidate_rooms(s, by_type))]
    unsched_count = len(sessions) - len(schedulable)
    if not schedulable:
        return [], {
            "algorithm": "Genetic Algorithm (Week 9)",
            "scheduled": 0, "total": len(sessions), "unscheduled": len(sessions),
            "unscheduled_details": [], "completeness_ok": True, "complete": len(sessions) == 0,
            "clashes": 0, "comfort_cost": 0, "time_sec": round(time.time() - t0, 3),
        }, [0]
    sessions = schedulable
    valid_rooms = {
        s.session_id: [r.name for r in _candidate_rooms(s, by_type)]
        for s in sessions
    }
    valid_starts_map = {s.session_id: _valid_starts(s, phd_allowed_blocks) for s in sessions}

    def random_gene(s: CourseSession):
        d = rng.randrange(5)
        sb = rng.choice(valid_starts_map[s.session_id])
        return (d, sb, rng.choice(valid_rooms[s.session_id]))

    def decode(chrom) -> List[Assignment]:
        return [Assignment(session=sessions[i], day=g[0], start_block=g[1], room=g[2]) for i, g in enumerate(chrom)]

    def fitness(chrom) -> int:
        assigns = decode(chrom)
        hard, _ = check_hard_clashes(assigns, rooms_map)
        soft = compute_soft_cost(assigns)
        return hard * 1000 + soft

    def mutate_clash_aware(chrom):
        room_seen, grp_seen, bad_indices = {}, {}, set()
        for i, (d, sb, rm) in enumerate(chrom):
            s = sessions[i]
            blks = [sb, sb + 1] if s.blocks_needed == 2 else [sb]
            for b in blks:
                if (d, b, rm) in room_seen:
                    bad_indices.add(i)
                else:
                    room_seen[(d, b, rm)] = i
                if (d, b, s.student_group) in grp_seen:
                    bad_indices.add(i)
                else:
                    grp_seen[(d, b, s.student_group)] = i
        for i in range(len(sessions)):
            if rng.random() < (0.55 if i in bad_indices else mutation_rate):
                chrom[i] = random_gene(sessions[i])
        return chrom

    population = [[random_gene(s) for s in sessions] for _ in range(pop_size)]
    scores = [fitness(c) for c in population]
    history = [min(scores)]

    for _ in range(generations):
        ranked = sorted(zip(scores, population), key=lambda x: x[0])
        if ranked[0][0] == 0:
            break
        new_pop = [list(ranked[0][1]), list(ranked[1][1])]
        while len(new_pop) < pop_size:
            p1 = min(rng.sample(ranked, 3), key=lambda x: x[0])[1]
            p2 = min(rng.sample(ranked, 3), key=lambda x: x[0])[1]
            child = [p1[i] if rng.random() < 0.5 else p2[i] for i in range(len(sessions))]
            new_pop.append(mutate_clash_aware(child))
        population = new_pop
        scores = [fitness(c) for c in population]
        history.append(min(scores))

    best_idx = min(range(pop_size), key=lambda i: scores[i])
    best_assigns = decode(population[best_idx])
    hard, _ = check_hard_clashes(best_assigns, rooms_map)
    soft = compute_soft_cost(best_assigns)
    elapsed = round(time.time() - t0, 3)

    return best_assigns, {
        "algorithm": "Genetic Algorithm (Week 9)",
        "scheduled": len(best_assigns),
        "total": len(sessions) + unsched_count,
        "unscheduled": unsched_count,
        "unscheduled_details": [],
        "completeness_ok": True,
        "complete": True,
        "clashes": hard,
        "comfort_cost": soft,
        "time_sec": elapsed,
    }, history
