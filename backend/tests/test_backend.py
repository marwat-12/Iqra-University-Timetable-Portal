"""
test_backend.py — End-to-End QA Suite for Iqra University Timetable Portal v20
Verifies:
  1. Default section plan starts strictly at 0 (no phantom auto-created sections!)
  2. Complete 8-semester (Semesters 1..8) scheduling with 0 hard clashes
  3. Default timetable generation leaves teachers strictly as TBD until manually assigned
  4. All CMC 381L approved algorithms (Auto, Greedy, DFS, Hill Climbing, GA)
  5. Exam Scheduler hard cap <= 2 papers/day & skips Pakistan/Eid holidays
  6. Official Academic Calendar PDF generation & PBKDF2 Auth
"""

import os
import sys
import unittest
from datetime import date
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))
sys.path.insert(0, str(BACKEND_DIR / "core"))
os.chdir(BACKEND_DIR)

from algorithms import (
    solve_auto,
    solve_dfs_backtracking,
    solve_genetic_algorithm,
    solve_greedy_best_first,
    solve_hill_climbing,
)
# Test-only seed password: accounts are seeded from the environment,
# so tests provide their own instead of relying on a committed default.
os.environ.setdefault("IU_ADMIN_PASSWORD", "TestOnlyAdmin@123")
os.environ.setdefault("IU_HOD_PASSWORD", "TestOnlyHod@123")
os.environ.setdefault("IU_MANAGER_PASSWORD", "TestOnlyMgr@123")
from auth import authenticate_user
from calendar_pdf import generate_academic_calendar_pdf
from constraints import check_hard_clashes
from data_loader import (
    build_sessions_from_plan,
    load_calendar_config,
    load_catalog,
    load_data,
    load_section_plan,
)
from exam_scheduler import generate_exam_timetable
from holidays_pk import get_holiday_map, get_holidays_in_range
from teacher_assigner import assign_teachers


class TestV20CoreEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rooms, _, cls.faculty = load_data("data/iqra_university_data.xlsx", semester="Fall")
        cls.rooms_map = {r.name: r for r in cls.rooms}
        cls.catalog = load_catalog("data/curriculum_catalog.json")

        # Build an explicit ALL-8-SEMESTERS plan (1 section per semester for Computing & Media)
        cls.all8_plan = {}
        for dept, degs in cls.catalog.items():
            cls.all8_plan[dept] = {}
            for deg, sems in degs.items():
                cls.all8_plan[dept][deg] = {s_str: 1 for s_str in sems}

        cls.computing_all8 = build_sessions_from_plan(cls.catalog, cls.all8_plan, dept_filter="Computing")
        cls.small_sessions = build_sessions_from_plan(cls.catalog, cls.all8_plan, dept_filter="Media Studies")

    def test_00_default_section_plan_starts_at_zero(self):
        """Fresh semester must have 0 sections until staff explicitly creates them."""
        fresh_plan = load_section_plan("Fall", self.catalog)
        sessions = build_sessions_from_plan(self.catalog, fresh_plan, dept_filter="All")
        self.assertEqual(len(sessions), 0, "Default section plan must NOT auto-invent sections!")

    def test_01_all_8_semesters_scheduled_with_tbd_teachers_and_zero_clashes(self):
        assigns, stats, _ = solve_auto(self.computing_all8, self.rooms, hc_iter=600, seed=42)
        self.assertEqual(len(assigns), len(self.computing_all8))
        # All teachers must remain TBD after timetable generation
        self.assertTrue(all(a.teacher == "TBD" for a in assigns), "Teachers must default to TBD!")
        # Verify BSCS has ALL 8 semesters (Semester 1 .. Semester 8)
        bscs_sems = {a.session.semester_num for a in assigns if a.session.degree == "Bachelor of Science in Computer Science"}
        self.assertEqual(bscs_sems, {f"Semester {i}" for i in range(1, 9)})
        # Verify 0 clashes
        hard, msgs = check_hard_clashes(assigns, self.rooms_map)
        self.assertEqual(hard, 0, f"Hard clashes found: {msgs[:3]}")
        # Then verify manual/stage-2 teacher assignment produces 0 clashes too
        assigns, t_stats = assign_teachers(assigns, self.faculty)
        hard2, msgs2 = check_hard_clashes(assigns, self.rooms_map)
        self.assertEqual(hard2, 0, f"Teacher clashes found: {msgs2[:3]}")
        self.assertGreater(t_stats["total_courses"], 0)

    def test_02_all_approved_algorithms(self):
        a_dfs, s_dfs = solve_dfs_backtracking(self.small_sessions[:25], self.rooms, max_nodes=30000, seed=42)
        self.assertEqual(s_dfs["clashes"], 0)
        a_g, s_g = solve_greedy_best_first(self.small_sessions, self.rooms, seed=42)
        self.assertEqual(s_g["clashes"], 0)
        a_hc, s_hc, _ = solve_hill_climbing(a_g, self.rooms, max_iter=300, seed=42)
        self.assertEqual(s_hc["clashes"], 0)
        self.assertLessEqual(s_hc["comfort_cost"], s_g["comfort_cost"])
        a_ga, _, hist = solve_genetic_algorithm(self.small_sessions[:20], self.rooms, pop_size=16, generations=15, seed=42)
        self.assertEqual(len(a_ga), 20)
        self.assertGreaterEqual(len(hist), 1)

    def test_03_exam_scheduler_max_two_papers_and_holiday_skip(self):
        df_ex, stats = generate_exam_timetable(
            self.computing_all8,
            self.rooms,
            exam_type="Midterm",
            num_days=10,
            start_date=date(2026, 11, 9),
            holiday_map=get_holiday_map(),
            max_per_day=2,
            seed=42,
        )
        self.assertEqual(stats["clashes"], 0)
        self.assertLessEqual(stats["max_per_group_day"], 2)
        self.assertGreater(len(stats["skipped_holidays"]), 0)
        self.assertNotIn("Mon, 09-Nov-2026", set(df_ex["Date"].tolist()))

    def test_04_calendar_pdf_and_auth(self):
        cfg = load_calendar_config("Fall")
        out_pdf = "output/_qa_test_calendar.pdf"
        t_start = date.fromisoformat(cfg["old_students_start"])
        f_end = date.fromisoformat(cfg["final_end"])
        generate_academic_calendar_pdf(
            out_path=out_pdf,
            semester_name="Fall 2026 QA",
            teaching_start=t_start,
            teaching_end=date.fromisoformat(cfg["teaching_end"]),
            mid_start=date.fromisoformat(cfg["mid_start"]),
            mid_end=date.fromisoformat(cfg["mid_end"]),
            final_start=date.fromisoformat(cfg["final_start"]),
            final_end=f_end,
            new_sem_start=date.fromisoformat(cfg["new_sem_start"]),
            logo_path="assets/iu_logo.png",
            holidays_in_term=get_holidays_in_range(t_start, f_end),
        )
        self.assertTrue(os.path.exists(out_pdf))
        os.remove(out_pdf)
        ok, profile, _ = authenticate_user("admin", os.environ["IU_ADMIN_PASSWORD"])
        self.assertTrue(ok)
        self.assertEqual(profile["role"], "Admin")


if __name__ == "__main__":
    unittest.main(verbosity=2)
