"""
hec_pdf_parser.py
-----------------
Hardened Dynamic HEC Curriculum PDF Parser with Multi-Line Title Stitching:
- Supports HEC 2025/2026 UGE Policy V 1.1, HEC-NCEAC 2023, and HEC 2017/2018 booklets.
- Stitches wrapped multi-line course titles (e.g. "Applications of Information and Communication\nTechnologies")
  before extracting credits, preventing truncated course titles.
- Automatically guarantees unique course codes within every semester.
"""

import re
from typing import Dict, List
from pypdf import PdfReader

ROMAN_TO_INT = {
    "I": 1, "II": 2, "III": 3, "IV": 4, "V": 5,
    "VI": 6, "VII": 7, "VIII": 8, "IX": 9, "X": 10,
    "1": 1, "2": 2, "3": 3, "4": 4, "5": 5,
    "6": 6, "7": 7, "8": 8, "9": 9, "10": 10,
}

SEMESTER_HDR_RE = re.compile(
    r"(?:^|\s)SEMESTER[\s\-–—:]+(VIII|VII|III|IV|VI|IX|II|I|V|X|10|[1-9])\b",
    re.IGNORECASE,
)

CREDITS_RE = re.compile(
    r"(?P<total>\d)\s*\(\s*(?P<th>\d)\s*[\+\-]\s*(?P<lab>\d+)\s*\)"
    r"|(?P<th2>\d)\s*\+\s*(?P<lab2>\d)"
)

PLAIN_CREDIT_LINE_RE = re.compile(
    r"^\s*\d{1,2}\.?\s+(?P<title>[A-Za-z][A-Za-z0-9\s,&/\-–—\(\)\*]+?)\s+(?P<cr>[1-6])\s+(?:Major|IDS|General Education|Certification|Capstone|Field Experience|Elective|Specialization)\b",
    re.IGNORECASE,
)

STUDIO_KEYWORDS = (
    "studio", "drawing", "animation", "film", "cinematography",
    "photography", "fashion", "textile", "design", "sound design",
)

STRIP_TRAILING_CAT = re.compile(
    r"\b(?:Core|GER|Maths|Domain Core|Domain Elective|Major|IDS|General Education|Elective|SS|EN|EW)\s*$",
    re.IGNORECASE,
)

SKIP_KEYWORDS = (
    "total credit", "total cr", "s. no", "s.n.", "course title",
    "credit hours", "hec curriculum", "back to top",
    "note:", "scheme of studies", "to be decided by",
)


def _infer_room_type(title: str, has_lab: bool, department: str = "") -> str:
    low = title.lower()
    dept_low = department.lower()
    if any(k in low for k in STUDIO_KEYWORDS) or "fashion" in dept_low or "media" in dept_low:
        if has_lab or any(k in low for k in STUDIO_KEYWORDS):
            return "Studio"
    if "pharmacy" in dept_low or "pharm" in low or "allied" in dept_low or "nursing" in dept_low:
        if has_lab:
            return "Science/Health Lab"
    if has_lab:
        return "Computer Lab"
    return "Lecture"


def _clean_title(raw: str) -> str:
    s = re.sub(r"\*+", "", raw)
    s = re.sub(r"^(?:CS|GE|MT|SS|EN|EW|DOM)\d[A-Za-z0-9x]{1,3}\s+", "", s, flags=re.IGNORECASE)
    s = STRIP_TRAILING_CAT.sub("", s)
    s = re.sub(r"\s+", " ", s).strip(" -–—:.,|")
    return s


def _make_course_code(prefix: str, sem_num: int, idx: int) -> str:
    p = re.sub(r"[^A-Z]", "", prefix.upper())[:3] or "HEC"
    return f"{p}{sem_num}{idx:02d}"


def _stitch_wrapped_lines(raw_lines: List[str]) -> List[str]:
    """Combines multi-line wrapped table rows (e.g., line starts with serial # and title wraps onto next line with credits)."""
    stitched: List[str] = []
    buf = ""
    for ln in raw_lines:
        s = ln.strip()
        if not s:
            continue
        if SEMESTER_HDR_RE.search(s) or any(k in s.lower() for k in SKIP_KEYWORDS):
            if buf:
                stitched.append(buf)
                buf = ""
            stitched.append(s)
            continue

        if CREDITS_RE.search(s) or PLAIN_CREDIT_LINE_RE.match(s):
            if buf:
                stitched.append(f"{buf} {s}")
                buf = ""
            else:
                stitched.append(s)
        elif re.match(r"^\d{1,2}\.?\s+[A-Za-z]", s):
            if buf:
                stitched.append(buf)
            buf = s
        elif buf and len(buf) < 120:
            buf = f"{buf} {s}"
        else:
            stitched.append(s)
    if buf:
        stitched.append(buf)
    return stitched


def parse_hec_curriculum_pdf(
    pdf_path: str,
    code_prefix: str = "HEC",
    department: str = "Computing",
    max_pages: int = 45,
) -> Dict:
    """Parse an uploaded HEC curriculum PDF with multi-line stitching and unique course codes."""
    reader = PdfReader(pdf_path)
    total_pages = len(reader.pages)

    intro_text = "\n".join(
        (reader.pages[i].extract_text() or "") for i in range(min(5, total_pages))
    )
    year_match = re.search(r"\b(201[5-9]|202[0-9])\b", intro_text)
    hec_year = year_match.group(1) if year_match else "2025"

    sem_courses: Dict[str, List[Dict]] = {}
    current_sem: int = 0
    seen_titles_per_sem: Dict[int, set] = {}
    used_codes_per_sem: Dict[int, set] = {}
    finished_first_program = False

    scan_limit = min(total_pages, max_pages)
    for p_idx in range(scan_limit):
        if finished_first_program:
            break
        txt = reader.pages[p_idx].extract_text() or ""
        if not txt.strip():
            continue

        upper_txt = txt.upper()
        if len(sem_courses) >= 6 and not SEMESTER_HDR_RE.search(txt):
            if any(k in upper_txt for k in ("COURSE LEARNING OUTCOMES", "COURSE CONTENTS", "SPECIALIZATIONS IN BS")):
                break

        lines = _stitch_wrapped_lines(txt.splitlines())
        for ln in lines:
            hdr = SEMESTER_HDR_RE.search(ln)
            if hdr:
                token = hdr.group(1).upper()
                sem_num = ROMAN_TO_INT.get(token, 0)
                if 1 <= sem_num <= 10:
                    sem_key = str(sem_num)
                    if sem_num == 1 and len(sem_courses) >= 4:
                        finished_first_program = True
                        break
                    current_sem = sem_num
                    sem_courses.setdefault(sem_key, [])
                    seen_titles_per_sem.setdefault(sem_num, set())
                    used_codes_per_sem.setdefault(sem_num, set())
                continue

            if current_sem == 0:
                continue

            low = ln.lower()
            if any(skip in low for skip in SKIP_KEYWORDS):
                continue

            cm = CREDITS_RE.search(ln)
            has_lab = False
            total_cr, th_cr, lab_cr = 0, 3, 0
            title, code = "", ""

            if cm:
                if cm.group("total"):
                    total_cr = int(cm.group("total"))
                    th_cr = int(cm.group("th"))
                    raw_lab = int(cm.group("lab"))
                    lab_cr = 1 if raw_lab > 0 else 0
                    has_lab = raw_lab > 0
                else:
                    th_cr = int(cm.group("th2"))
                    lab_cr = int(cm.group("lab2"))
                    total_cr = th_cr + lab_cr
                    has_lab = lab_cr > 0

                before = re.sub(r"^\d{1,2}\.?\s+", "", ln[: cm.start()].strip())
                code_match = re.match(r"^([A-Z]{2,4}[\-\s]?\d{3}[A-Za-z]?)\s+(.+)$", before)
                if code_match:
                    code = code_match.group(1).replace(" ", "")
                    title = _clean_title(code_match.group(2))
                else:
                    title = _clean_title(before)
            else:
                pm = PLAIN_CREDIT_LINE_RE.match(ln)
                if pm:
                    title = _clean_title(pm.group("title"))
                    total_cr = int(pm.group("cr"))
                    th_cr, lab_cr = total_cr, 0
                    has_lab = any(w in title.lower() for w in ("lab", "clinical", "studio"))
                else:
                    continue

            if total_cr < 1 or total_cr > 6 or len(title) < 4 or title.isdigit():
                continue

            norm_t = title.lower()
            if norm_t in seen_titles_per_sem[current_sem]:
                continue
            seen_titles_per_sem[current_sem].add(norm_t)

            if not code or code in used_codes_per_sem[current_sem]:
                idx = len(sem_courses[str(current_sem)]) + 1
                code = _make_course_code(code_prefix, current_sem, idx)
                while code in used_codes_per_sem[current_sem]:
                    idx += 1
                    code = _make_course_code(code_prefix, current_sem, idx)
            used_codes_per_sem[current_sem].add(code)

            room_type = _infer_room_type(title, has_lab, department)
            if has_lab and th_cr > 0 and room_type != "Studio":
                sem_courses[str(current_sem)].append({
                    "code": code,
                    "title": title,
                    "credits": f"{th_cr}+0",
                    "room_type": "Lecture",
                    "level": "UG/MS",
                })
                lab_code = f"{code}L"
                used_codes_per_sem[current_sem].add(lab_code)
                sem_courses[str(current_sem)].append({
                    "code": lab_code,
                    "title": f"{title} (Lab)",
                    "credits": f"0+{max(1, lab_cr)}",
                    "room_type": room_type,
                    "level": "UG/MS",
                })
            else:
                sem_courses[str(current_sem)].append({
                    "code": code,
                    "title": title,
                    "credits": f"{th_cr}+{lab_cr}",
                    "room_type": room_type,
                    "level": "UG/MS",
                })

    ordered = {k: sem_courses[k] for k in sorted(sem_courses.keys(), key=lambda x: int(x)) if sem_courses[k]}
    return {
        "hec_year": hec_year,
        "total_pages": total_pages,
        "semesters_found": len(ordered),
        "total_courses": sum(len(v) for v in ordered.values()),
        "semesters": ordered,
    }
