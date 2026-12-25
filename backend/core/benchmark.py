import os
import pandas as pd
from data_loader import load_data
from algorithms import (
    solve_dfs_backtracking,
    solve_greedy_best_first,
    solve_hill_climbing,
    solve_auto,
    solve_genetic_algorithm,
)
from teacher_assigner import assign_teachers
from exam_scheduler import generate_exam_timetable
from exporter import export_timetable_excel, save_comparison_graph
from clash_checker import verify_excel_timetable

def run_all():
    os.makedirs("output", exist_ok=True)
    excel_path = "data/iqra_university_data.xlsx"

    # 1. Full University Fall & Spring (Auto Mode: Greedy + Hill Climbing)
    full_results = []
    for sem in ["Fall", "Spring"]:
        rooms, sessions, faculty = load_data(excel_path, semester=sem)
        assigns, stats, hc_hist = solve_auto(sessions, rooms, hc_iter=1500, seed=42)
        assigns, t_stats = assign_teachers(assigns, faculty)
        out_file = f"output/{sem}_Timetable.xlsx"
        stats.update(t_stats)
        export_timetable_excel(assigns, out_file, semester=sem, stats=stats)
        clashes = verify_excel_timetable(out_file)
        stats["verified_clashes"] = clashes
        stats["semester"] = sem
        full_results.append(stats)

        # Generate Mid & Final Exam Timetables
        for exam_type in ["Midterm", "Final"]:
            df_ex, ex_stats = generate_exam_timetable(sessions, rooms, exam_type=exam_type, num_days=10)
            df_ex.to_excel(f"output/{sem}_{exam_type}_Exam_Timetable.xlsx", index=False)
            print(f"{sem} {exam_type} Exams: {ex_stats['total_exams']} scheduled, Clashes: {ex_stats['clashes']}")

    # 2. Algorithm Comparison on a Representative Small Job (Media Studies + Nursing = ~70 sessions)
    rooms, all_fall, _ = load_data(excel_path, semester="Fall")
    small_sessions = [s for s in all_fall if s.department in ("Media Studies", "Nursing")]
    print(f"\n--- Algorithm Comparison (Small Job: {len(small_sessions)} sessions) ---")

    comp_rows = []
    # DFS / Backtracking
    _, s_dfs = solve_dfs_backtracking(small_sessions, rooms, max_nodes=30000, seed=42)
    comp_rows.append(s_dfs)

    # Greedy / Best-First
    g_assigns, s_greedy = solve_greedy_best_first(small_sessions, rooms, seed=42)
    comp_rows.append(s_greedy)

    # Hill Climbing (on Greedy)
    _, s_hc, hc_hist_small = solve_hill_climbing(g_assigns, rooms, max_iter=600, seed=42)
    comp_rows.append(s_hc)

    # Genetic Algorithm
    _, s_ga, ga_hist_small = solve_genetic_algorithm(small_sessions, rooms, pop_size=24, generations=60, seed=42)
    comp_rows.append(s_ga)

    df_comp = pd.DataFrame(comp_rows)[["algorithm", "scheduled", "total", "clashes", "comfort_cost", "time_sec"]]
    df_comp.to_csv("output/algorithm_comparison.csv", index=False)
    print(df_comp.to_string(index=False))

    save_comparison_graph(hc_hist_small, ga_hist_small, "output/hill_climbing_vs_ga.png")
    print("Saved output/hill_climbing_vs_ga.png")

if __name__ == "__main__":
    run_all()
