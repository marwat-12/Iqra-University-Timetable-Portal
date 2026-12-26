<div align="center">

<img src="frontend/public/iu_logo.png" alt="Iqra University Logo" width="120" />

# Iqra University Timetable Scheduler

**Iqra University Academic Timetable & Exam Portal — a full-stack, AI-powered
timetable scheduler for Iqra University, H-9 Campus, Islamabad.**
It builds a clash-free timetable for the whole university — 8 departments, 40 degrees,
83 real physical rooms and 363 faculty — and publishes class timetables, examination
date sheets and the academic calendar to a student portal.

[![CI](https://github.com/marwat-12/Iqra-University-Timetable-Portal/actions/workflows/ci.yml/badge.svg)](https://github.com/marwat-12/Iqra-University-Timetable-Portal/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-14-000000?logo=nextdotjs&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?logo=typescript&logoColor=white)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-3-06B6D4?logo=tailwindcss&logoColor=white)


### Live Demo

**[Open the live portal](https://iqra-university-timetable-portal.vercel.app)**
(frontend on Vercel, FastAPI backend on Render in Singapore —
[API health](https://iqra-timetable-api.onrender.com/api/health) ·
[API docs](https://iqra-timetable-api.onrender.com/docs)).
The free backend sleeps after inactivity, so the first load can take about a
minute while it wakes and re-seeds the published test timetable.

</div>

## Watch Trailer

[Watch the trailer video](docs/Iqra_Timetable_Scheduler_Trailer.mp4)






![Student Portal Home](docs/screenshots/01-home.png)

---

## Test Run Results

The numbers below come from a **test/demo seed** (`backend/seed_demo.py`): sample
sections created only to prove the solver end to end, checked with the project's
independent clash checker. They are **not** the university's real timetable.

In real use, each department creates its own sections for its degrees under the
curriculum year that applies to its students (**2017 / 2023 / 2025 / 2026**), confirms
them, and only then is the timetable generated, teacher-assigned, audited and
published through the portal workflow. The same workflow produces the midterm and
final examination date sheets.

| Check | Result |
| --- | --- |
| Test seed timetable (2025 curriculum, 1 sample section, odd semesters, all 40 degrees) | **1355 / 1355 classes scheduled** |
| Hard clashes (room / teacher / student group), independently verified | **0** |
| Solver time (Auto mode) | **0.83 s** |
| Comfort (soft) cost after Hill Climbing | **120 → 28** |
| Teacher assignment (max 4 courses/teacher policy) | **754 courses assigned, 363 teachers used, 0 left TBD** |
| Midterm exam date sheet | **613 papers, 0 clashes, 10 days, max 1 paper/group/day** |
| Final exam date sheet | **613 papers, 0 clashes, 10 days** |
| Holiday handling | Skips weekends + Pakistan/Eid holidays (e.g. Iqbal Day, 9 Nov) |
| Curriculum data | **40 degrees × 4 curriculum years (2017/2023/2025/2026), 952 semester tables, 0 duplicate course codes** |
| Backend test suites | **12 tests passing** (backend + full QA suites) |
| Frontend production build | **10 routes, builds clean** (Next.js 14.2.35) |
| API surface | **71 REST endpoints** (FastAPI, OpenAPI docs at `/docs`) |

> The project report in [`docs/Project_Report.docx`](docs/Project_Report.docx) records
> the full test-case runs and workflow behind these numbers, plus an honest
> limitations section.

---

## What It Does

### Student Portal (no login)
- Daily classes, degree-wise timetables and examination date sheets for the published term
- Official notice board, standard campus timings, gazetted holidays
- One-click downloads: timetable Excel workbook, exam date sheets, academic calendar PDF

### Registrar / Admin Portal (role-based login)
- **Departments & Degrees** — edit sections per degree/semester, switch curriculum years
  (2017 / 2023 / 2025 / 2026), customise elective/core courses (code, name, credits,
  room type, level), add courses with an optional linked 3-hour lab, import HEC curriculum PDFs
- **Timetable Studio** — generate clash-free timetables for the whole university or one
  department, inspect the weekly grid (FullCalendar), reschedule sessions into free slots,
  export a 13-sheet executive Excel workbook or per-department files
- **Teacher Assignment** — permanent + visiting faculty, max 4 courses/teacher
  (admin override 5), zero teacher clashes, least-loaded balancing
- **Exam Date Sheets** — Midterm/Final scheduling, max 2 papers/day cap, inherits the
  assigned teachers, auto-skips weekends and Pakistan/Eid holidays
- **Campus Resources** — the strictly-real 83 H-9 rooms (46 lecture, 13 computer labs,
  17 science/health labs, 7 studios), faculty directory, free-room finder, makeup bookings
- **Admin Governance & Publish Center** — publish/unpublish timetable, exams and calendar
  to students, HOD/Manager change-request approval queue, user management, term archives,
  security audit log

### Verified curriculum structure (all 40 degrees × 4 years)
- **4-year Bachelor / BS / BBA degrees:** complete Semesters 1–8
- **Doctor of Pharmacy (Pharm.D):** complete Semesters 1–10
- **Associate Degrees (AD / ADP):** Semesters 1–4
- **Master's (MS / M.Phil):** Semesters 1–4 (MS Management Science 1–3; MBA 1–5)
- **PhD programs:** Semesters 1–4 (PhD Business 1–3)
- **2.5-year lateral programs:** Semesters 1–5 / 5–8
- **Zero duplicate course codes** across all 952 semester tables

### Roles & Login System
Students never log in. Staff log in at **`/login`** with a username and password;
the backend issues a signed **JWT** (60-minute expiry) and every protected API
checks the role on each request. Passwords are stored only as **PBKDF2 hashes**
with per-user salts, repeated failed logins trigger a **brute-force lockout**, and
login/admin actions are written to a **security audit log**.

| Role | Username | Department | Access |
| --- | --- | --- | --- |
| Student / Public | — (no login) | All | View & download published timetables, exams, calendar |
| Admin (Registrar) | `admin` | All departments | Full university access, publishing, approvals, user management |
| HOD | `hod_computing` | Computing | Own department: sections, faculty, change requests |
| Manager | `mgr_computing` | Computing | Own department: sections, faculty, change & makeup requests |
| HOD | `hod_business` | Business Administration | Own department: sections, faculty, change requests |
| Manager | `mgr_business` | Business Administration | Own department: sections, faculty, change & makeup requests |

HOD and Manager accounts for the remaining departments (Nursing, Pharmacy,
Allied Health Sciences, Social Sciences, Fashion and Design, and Media Studies)
are created from the Admin panel (Admin & Governance → user management), so each
department gets its own scoped login without any code change.

No real password is committed to this repository. Staff passwords are set through
environment variables (`IU_ADMIN_PASSWORD`, `IU_HOD_PASSWORD`,
`IU_MANAGER_PASSWORD`) and seeded on first run (see *Staff accounts & secrets*
below); the live demo passwords are shared privately by the team, never in code
or docs.

---

## AI Algorithms (CMC 381L Course Outline Only)

The solver is restricted to the algorithms approved in the course outline, and the API
rejects anything else:

| Algorithm | Course week | How it is used here |
| --- | --- | --- |
| DFS / Backtracking with forward-checking MRV | Weeks 2–3 | Exact placement for small scopes; undoes choices when stuck |
| Greedy / Best-First Search | Week 4 | Hardest classes first (studios, 3-hour labs), lowest-cost clash-free slot, balanced room load |
| Multi-Round 4-Pass Iterative Repair | Week 4 extension | Eject-and-relocate blockers, student-group conflict relocation, lab/studio defragmentation, depth-2 chain repair — zero silent skips |
| Teacher-Aware Hill Climbing | Week 7 | Moves/swaps sessions while comfort cost drops, never creating a teacher clash |
| Genetic Algorithm | Week 9 | Population, tournament selection, crossover, mutation — reserved for small jobs (≤180 sessions) |
| **Auto (recommended)** | — | MRV Greedy Best-First → 4-pass repair → targeted Hill Climbing. Best whole-university result |

**Hard rules:** no room, teacher or student group in two places at once; labs only in
labs, studios only in studios, and a lecture class may also sit in a Computer Lab or
Science/Health Lab that is free at that time; room capacity respected;
1.5-hour classes use 3 half-hour windows, 3-hour labs use 6 continuous windows and never
cross the 12:41–13:14 lunch/prayer break; PhD classes run 6:00–9:00 PM.
**Soft rules:** few idle gaps, same course not twice a day, free lunch break, shorter Friday.

### Why These Algorithms? (Majority of the Work)

This project is the lab project of **CMC 381L — Introduction to Artificial Intelligence
Lab**, so the solver deliberately uses only the algorithms from that course outline —
and each one is used where it is strongest:

- **Greedy / Best-First Search (majority of the placement):** a whole university has
  1355+ weekly classes, so the first pass must be fast. Classes are ordered hardest
  first (MRV — studios and 3-hour labs before lectures, because they have the fewest
  possible rooms/times), and each class takes the lowest-cost clash-free slot. This
  alone places almost everything in well under a second. *Improvement made:* the cost
  function also balances room load and prefers lecture rooms before free labs, so labs
  stay available for lab classes.
- **DFS / Backtracking with forward checking:** pure greedy can paint itself into a
  corner. For small scopes (one department/degree) DFS proves an exact placement by
  undoing choices; forward checking with MRV prunes dead ends early instead of
  exploring them. *Why not for the whole university:* exact search over 1355 classes
  would explode combinatorially, so it is kept for small, exact jobs.
- **Multi-Round 4-Pass Iterative Repair (the key improvement over plain greedy):**
  when a class cannot fit, instead of giving up, the repair pass ejects the blocking
  class, relocates it, resolves student-group conflicts, defragments labs/studios and
  even does depth-2 chain moves. This is what turns "almost scheduled" into
  **1355/1355 scheduled with 0 clashes** — no class is silently skipped.
- **Teacher-Aware Hill Climbing (quality improvement):** a clash-free timetable can
  still be uncomfortable (idle gaps, same course twice a day). Hill climbing moves and
  swaps sessions only while the comfort cost drops and never creates a teacher clash.
  In the test seed it reduced comfort cost from **120 to 28**.
- **Genetic Algorithm:** included from the course outline (population, tournament
  selection, crossover, mutation) for small jobs (≤180 sessions), where evolution can
  explore many timetable shapes. *Why not the default:* for 1355 classes it is slower
  and less predictable than Greedy + Repair + Hill Climbing, so **Auto** mode uses
  those three in sequence.
- **Independent clash checker (verification, not search):** after generation, a
  separate checker re-reads the result and verifies room, teacher, group and policy
  rules from scratch, so the reported "0 clashes" is proven, not just claimed.

In short: Greedy gives speed, Repair gives completeness, Hill Climbing gives comfort,
DFS gives exactness on small scopes, GA gives an alternative search for small jobs —
together they schedule the whole university in about a second with zero clashes.

### Room Capacity — Only Real Rooms, Never Fake Rooms

The scheduler uses **only the 83 real physical rooms of the H-9 campus**. It never
invents an extra, virtual or "overflow" room. Each room offers **30 weekly slots**
(6 teaching windows × 5 days), so the real weekly capacity is:

| Room type | Real rooms | Weekly slots | Test-seed demand (1 section) |
| --- | ---: | ---: | ---: |
| Lecture | 46 | 46 × 30 = **1380** | 1202 |
| Computer Lab | 13 | 13 × 30 = **390** | 84 |
| Science/Health Lab | 17 | 17 × 30 = **510** | 136 |
| Studio | 7 | 7 × 30 = **210** | 60 |
| **Total** | **83** | **2490** | **1355 classes, all scheduled, 0 clashes** |

**Free-lab rule:** lab and studio classes are scheduled first, so they always keep
their equipment rooms. After that, any Computer Lab or Science/Health Lab slot that is
still free at a given time may host a lecture class. In the test seed this raises the
effective lecture capacity from 1380 to **2060 slots** (1380 lecture-room slots + 680
free lab slots). The capacity check in Timetable Studio shows this live, including how
many free lab slots are available for lectures.

**What happens beyond capacity:** if departments create more sections than the campus
can physically hold — for example 2 sections in every semester of all 40 degrees
(≈5299 weekly sessions) — the system still never creates a fake room and never creates
a clash. It schedules everything that fits in real rooms (lecture classes also using
free labs), and honestly reports the remaining classes as **unscheduled**, each with
its reason, so the university can see exactly which classes need more rooms, more
days, or fewer sections. Managers can also open the free-rooms view to see which room
is free at which time.

### Weekly Distribution Rules — Classes and Teachers

Classes are **distributed across the whole week (Monday–Friday)**, never dumped into
one, two or three days:

- **One semester/section never gets all its classes in 1–3 days.** Its weekly classes
  are spread over the five teaching days, so students have a balanced load every day
  instead of overloaded days followed by empty days.
- **The same course is not scheduled twice on the same day** for a section (soft rule
  enforced by the comfort cost), so a subject's weekly meetings fall on different days.
- **Daily load is balanced across the university.** In the test seed the 1355 classes
  fell as Monday 296, Tuesday 290, Wednesday 280, Thursday 281, Friday 208 (Friday is
  deliberately shorter) — no single day carries everything.
- **A teacher's classes are also distributed, not stacked in one day.** Auto-assignment
  gives each teacher **maximum 4 courses**, and the scheduler never puts a teacher in
  two rooms at once; hill climbing then reduces idle gaps and same-day repeats, so a
  teacher's week is spread out and comfortable.
- 1.5-hour classes use 3 half-hour windows, 3-hour labs use 6 continuous windows and
  never cross the 12:41–13:14 lunch/prayer break; PhD classes run 6:00–9:00 PM.

### Examination Rules — Maximum 2 Papers a Day

Midterm and final date sheets follow strict paper rules:

- **Maximum 2 papers per student group per day** — never more. In the test seed the
  scheduler actually achieved **maximum 1 paper per group per day** for both midterm
  and final (613 papers each, 10 days, 0 clashes).
- If two papers do fall on the same day, they are placed in **different timings**
  (different exam sessions), never at the same time, and never in the same room at
  the same time as another paper.
- Exam days skip weekends and Pakistan public holidays (for example Iqbal Day,
  9 November, was skipped in the test seed), and the date sheet is verified by the
  independent clash checker: room clashes 0, group clashes 0.

---

## Screenshots

| Registrar Dashboard | Timetable Studio |
| --- | --- |
| ![Dashboard](docs/screenshots/03-dashboard.png) | ![Timetable Studio](docs/screenshots/04-timetable.png) |

| Departments & Degrees | Teacher Assignment |
| --- | --- |
| ![Departments](docs/screenshots/06-departments.png) | ![Teachers](docs/screenshots/05-teachers.png) |

| Exam Date Sheets | Campus Resources |
| --- | --- |
| ![Exams](docs/screenshots/07-exams.png) | ![Campus](docs/screenshots/08-campus.png) |

| Admin & Publish Center | Staff Login |
| --- | --- |
| ![Admin](docs/screenshots/09-admin.png) | ![Login](docs/screenshots/02-login.png) |

![Project open in VS Code](docs/screenshots/10-vscode.png)

---

## Architecture

```mermaid
flowchart LR
    subgraph Client["Browser"]
        S["Student Portal<br/>(public, no login)"]
        A["Admin / HOD / Manager Portal<br/>(JWT login)"]
    end
    subgraph FE["Frontend — Next.js 14 + TypeScript + Tailwind"]
        UI["10 routes: home, login, dashboard,<br/>timetable, teachers, departments,<br/>exams, campus, admin"]
    end
    subgraph BE["Backend — FastAPI (Python 3.12)"]
        API["71 REST endpoints<br/>8 routers"]
        CORE["AI core: algorithms, clash checker,<br/>exam scheduler, teacher assigner,<br/>Excel/PDF exporters"]
        AUTH["RBAC + PBKDF2 password hashing<br/>+ brute-force lockout + audit log"]
    end
    subgraph DATA["Data"]
        XLSX["iqra_university_data.xlsx<br/>83 rooms, 363 faculty"]
        JSON["Curriculum catalog + versions<br/>40 degrees x 4 years"]
        OUT["Generated Excel workbooks<br/>+ calendar PDF"]
    end
    S --> UI
    A --> UI
    UI -->|"REST + JWT"| API
    API --> CORE
    API --> AUTH
    CORE --> XLSX
    CORE --> JSON
    CORE --> OUT
```

**Stack:** Python 3.12 · FastAPI · Uvicorn · NumPy · Pandas · OpenPyXL · ReportLab ·
PyJWT — Next.js 14 · React 18 · TypeScript · Tailwind CSS · FullCalendar · Lucide icons.
~14,600 lines of source across 60 files.

---

## Run It Locally

### Option 1 — Docker (one command)
```bash
docker compose up --build
```
Frontend: http://localhost:3000 · Backend API docs: http://127.0.0.1:8000/docs
The backend seeds and publishes the Fall demo automatically on first start.

### Option 2 — Windows PowerShell (original setup scripts)
```powershell
powershell -ExecutionPolicy Bypass -File .\setup_all.ps1
# then in two separate windows:
powershell -ExecutionPolicy Bypass -File .\start_backend.ps1    # http://127.0.0.1:8000/docs
powershell -ExecutionPolicy Bypass -File .\start_frontend.ps1   # http://localhost:3000
```

### Option 3 — Manual (Linux / macOS / Windows)
```bash
# Backend
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # set IU_JWT_SECRET + staff passwords (see below)
python seed_demo.py         # optional: prepare + publish the Fall demo
uvicorn app.main:app --host 127.0.0.1 --port 8000

# Frontend (second terminal)
cd frontend
cp .env.local.example .env.local
npm install
npm run dev                 # http://localhost:3000
```

### Staff accounts & secrets
No real credential is committed to this repository. On first run, staff accounts
(`admin`, `hod_computing`, `mgr_computing`, `hod_business`, `mgr_business`) are seeded
from environment variables:

```bash
IU_ADMIN_PASSWORD=...     # Registrar / System Admin
IU_HOD_PASSWORD=...       # HOD accounts
IU_MANAGER_PASSWORD=...   # Manager accounts
IU_JWT_SECRET=...         # long random secret for signing JWTs
```

If a password variable is left unset, a random password is generated for that account
and written to `backend/data/INITIAL_CREDENTIALS.txt` (git-ignored). Change passwords
after first login and delete that file.

### Tests
```bash
cd backend
python -m unittest tests.test_backend tests.test_full_qa -v
```
The QA suite independently verifies: zero duplicate course codes across all 952 semester
tables, fresh terms starting at 0 sections, multi-year scheduling using only the 83 real
rooms, completeness (scheduled + unscheduled = expected, 0 silent drops), teacher-aware
Hill Climbing with 0 teacher clashes, Excel export/reload round-trip, the independent
clash checker catching deliberate clashes, the max-4-courses policy, holiday-aware exam
scheduling, and the multi-page calendar PDF. CI runs both suites plus the frontend
production build on every push.

---

## Live Demo Deployment

Recommended split for a free, class-demo-ready deployment:

| Part | Host | Why |
| --- | --- | --- |
| Frontend (Next.js) | **Vercel** (free) | Always-on CDN, no cold start, built for Next.js |
| Backend (FastAPI) | **Render** free web service, Singapore region | Closest free region to Pakistan; `render.yaml` blueprint included |

Steps:
1. **Render:** New → Blueprint → select this repo. Set `IU_ADMIN_PASSWORD`,
   `IU_HOD_PASSWORD`, `IU_MANAGER_PASSWORD` when prompted (`IU_JWT_SECRET` is generated).
   The start command runs `seed_demo.py` first, so the published Fall demo rebuilds
   itself even though Render's free filesystem is ephemeral.
2. **Vercel:** Import this repo, set **Root Directory = `frontend`**, add environment
   variable `NEXT_PUBLIC_API_URL=https://<your-render-service>.onrender.com`, deploy.
3. **Render again:** set `IU_CORS_ORIGINS=https://<your-vercel-app>.vercel.app` and redeploy.

**All-Render alternative (no Vercel account needed):** the included `render.yaml`
blueprint also defines the frontend as a Render **Static Site**
(`NEXT_OUTPUT_EXPORT=1` static export). Static sites never sleep and use no instance
hours, so the only sleeping part is the backend API. Set the static site's
`NEXT_PUBLIC_API_URL` to the backend URL and the backend's `IU_CORS_ORIGINS` to the
static site URL. Render's free workspace includes 750 instance-hours/month shared by
all free web services — a demo backend that only wakes for classes uses a tiny
fraction of that, so it adds no real burden next to existing free services.

> Free-plan honesty: Render free services sleep after ~15 minutes idle, so the first
> request after a break takes roughly a minute to wake. Open the portal 2 minutes
> before a class demo (or ping `/api/health`) and it runs at full speed. Data written
> during the demo (new requests, edits) resets when the free service restarts — the
> seeded published timetable always comes back.

---

## Project Structure

```text
.
├── backend/
│   ├── app/
│   │   ├── main.py            # FastAPI entry point
│   │   ├── config.py          # env config + approved-algorithm whitelist
│   │   ├── jwt_auth.py        # JWT issuing/verification
│   │   ├── schemas.py         # Pydantic request models
│   │   └── routers/           # auth, public, timetable, teachers,
│   │                          # departments/curriculum, exams, campus, admin
│   ├── core/
│   │   ├── algorithms.py      # DFS, Greedy, repair, Hill Climbing, GA, Auto
│   │   ├── clash_checker.py   # independent schedule verification
│   │   ├── exam_scheduler.py  # holiday-aware exam date sheets
│   │   ├── teacher_assigner.py
│   │   ├── data_loader.py     # curriculum catalog/versions, section plans
│   │   ├── exporter.py        # 13-sheet Excel workbook
│   │   ├── calendar_pdf.py    # multi-page academic calendar PDF
│   │   └── auth.py            # RBAC, PBKDF2 hashing, lockout, audit
│   ├── data/                  # curriculum JSON, university Excel, holidays
│   ├── tests/                 # backend + full QA suites (12 tests)
│   ├── seed_demo.py           # one-command published Fall demo seed
│   └── requirements.txt
├── frontend/
│   └── src/
│       ├── app/               # home, login, dashboard + 6 modules
│       ├── components/        # FullCalendar timetable, top nav, UI kit
│       └── lib/               # API client, auth context
├── docs/
│   ├── Project_Report.docx    # final project report
│   ├── Viva_Notes.docx        # viva Q&A notes
│   └── screenshots/           # real screenshots of the running portal
├── render.yaml                # Render blueprint (backend)
├── docker-compose.yml         # one-command local run
└── setup_all.ps1 / start_*.ps1
```

---

## Honest Limitations

- Class size limit is 60 students per section, as shown on the website; a section is
  only placed in a room whose capacity can hold it.
- State is stored in JSON/Excel files (by design for a campus-scale tool); a production
  rollout should move users/requests to a database and put the backend on an always-on host.

---

Iqra University, H-9 Campus, Islamabad — BS Software Engineering.
Academic project for CMC 381L (Introduction to Artificial Intelligence Lab).
**Course Instructor: Sir Muhammad Muzamil** — he is teaching us this AI Lab course.
