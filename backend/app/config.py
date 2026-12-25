"""
config.py — Central configuration & CMC 381L approved solver whitelist.
"""
import os
import secrets
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
CORE_DIR = BACKEND_DIR / "core"
DATA_DIR = BACKEND_DIR / "data"
OUTPUT_DIR = BACKEND_DIR / "output"
ASSETS_DIR = BACKEND_DIR / "assets"

if str(CORE_DIR) not in sys.path:
    sys.path.insert(0, str(CORE_DIR))

os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)
os.chdir(BACKEND_DIR)

EXCEL_PATH = "data/iqra_university_data.xlsx"
CATALOG_PATH = "data/curriculum_catalog.json"
LOGO_PATH = "assets/iu_logo.png"

# No hardcoded secret: set IU_JWT_SECRET in production. For local dev an
# ephemeral secret is generated (logins reset when the server restarts).
JWT_SECRET = os.getenv("IU_JWT_SECRET") or secrets.token_urlsafe(48)
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = int(os.getenv("IU_JWT_EXPIRE_MINUTES", "60"))

CORS_ORIGINS = [
    o.strip()
    for o in os.getenv(
        "IU_CORS_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000",
    ).split(",")
    if o.strip()
]

# STRICT CMC 381L COURSE-OUTLINE APPROVED ALGORITHMS ONLY
APPROVED_ALGORITHMS = {
    "auto": "Auto (MRV Greedy Best-First + Repair + Targeted Hill Climbing)",
    "greedy": "Greedy / Best-First Search (Week 4)",
    "dfs": "DFS / Backtracking (Weeks 2-3)",
    "hill_climbing": "Hill Climbing Local Search (Week 7)",
    "genetic": "Genetic Algorithm (Week 9 - Small Jobs)",
}

VALID_SEMESTERS = ("Fall", "Spring", "Summer")
