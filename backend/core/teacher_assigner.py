from collections import defaultdict
from typing import List, Dict, Tuple
from models import Assignment

MAX_COURSES_DEFAULT = 4
MAX_COURSES_ADMIN_OVERRIDE = 5


def assign_teachers(
    assignments: List[Assignment],
    faculty_by_dept: Dict[str, List[str]],
    max_courses_per_teacher: int = MAX_COURSES_DEFAULT,
) -> Tuple[List[Assignment], Dict]:
    """
    Assigns teachers to scheduled courses with 0 teacher clashes and a STRICT
    maximum course load per teacher (default: 4 courses max).
    - Preserves any already-assigned teacher (non-TBD) and counts their load first.
    - Same course_id gets the same teacher across all its weekly lectures.
    - Prefers least-loaded clash-free faculty in the same department, then across university.
    - Any course that cannot fit within the max-4 cap stays 'TBD' (never overloads a teacher!).
    """
    by_course = defaultdict(list)
    for a in assignments:
        by_course[a.session.course_id].append(a)

    all_teachers = []
    for dept, tlist in faculty_by_dept.items():
        all_teachers.extend(tlist)
    all_teachers = list(dict.fromkeys(all_teachers))

    teacher_occ = set()  # (day, block, teacher)
    teacher_courses = defaultdict(int)  # course count per teacher
    teacher_blocks = defaultdict(int)

    # First lock already-assigned (manual) courses
    pending_courses = []
    for cid, course_assigns in by_course.items():
        existing_t = course_assigns[0].teacher
        if existing_t and existing_t != "TBD":
            for a in course_assigns:
                for b in a.blocks:
                    teacher_occ.add((a.day, b, existing_t))
                    teacher_blocks[existing_t] += 1
            teacher_courses[existing_t] += 1
        else:
            pending_courses.append((cid, course_assigns))

    assigned_now = 0
    left_tbd = 0

    for cid, course_assigns in pending_courses:
        s0 = course_assigns[0].session
        dept = s0.department
        pref = s0.preferred_teacher

        req_slots = [(a.day, b) for a in course_assigns for b in a.blocks]

        def can_take(tname: str) -> bool:
            if teacher_courses[tname] >= max_courses_per_teacher:
                return False
            return not any((d, b, tname) in teacher_occ for d, b in req_slots)

        chosen = None
        if pref and can_take(pref):
            chosen = pref
        else:
            dept_pool = sorted(
                faculty_by_dept.get(dept, []),
                key=lambda t: (teacher_courses[t], teacher_blocks[t]),
            )
            for t in dept_pool:
                if can_take(t):
                    chosen = t
                    break
            if chosen is None:
                for t in sorted(all_teachers, key=lambda t: (teacher_courses[t], teacher_blocks[t])):
                    if can_take(t):
                        chosen = t
                        break

        if chosen is None:
            for a in course_assigns:
                a.teacher = "TBD"
            left_tbd += 1
            continue

        for a in course_assigns:
            a.teacher = chosen
        for d, b in req_slots:
            teacher_occ.add((d, b, chosen))
        teacher_courses[chosen] += 1
        teacher_blocks[chosen] += len(req_slots)
        assigned_now += 1

    return assignments, {
        "total_courses": len(by_course),
        "assigned_now": assigned_now,
        "left_tbd": left_tbd,
        "max_courses_cap": max_courses_per_teacher,
        "unique_teachers_used": len([t for t, c in teacher_courses.items() if c > 0]),
    }
