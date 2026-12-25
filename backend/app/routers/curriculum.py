import copy
import os
import tempfile
from typing import Dict
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile

from app.config import CATALOG_PATH
from app.jwt_auth import enforce_dept_scope, require_staff
from app.schemas import (
    AddCourseRequest,
    AdjustSemesterSectionRequest,
    BulkSectionFillRequest,
    CloneVersionRequest,
    CourseSectionOverrideRequest,
    ImportHecCurriculumRequest,
    RemoveCourseRequest,
    RestoreVersionRequest,
    SectionPlanUpdateRequest,
    UpdateCourseRequest,
)
from data_loader import (
    add_course_to_version,
    clone_curriculum_version,
    get_degree_versions_map,
    load_catalog,
    load_confirmations,
    load_curriculum_versions,
    load_section_plan,
    remove_course_from_version,
    remove_curriculum_version,
    restore_curriculum_version,
    save_catalog,
    save_confirmations,
    save_curriculum_versions,
    save_section_plan,
    set_course_section_override_in_version,
    update_course_in_version,
)
from hec_pdf_parser import parse_hec_curriculum_pdf

router = APIRouter(prefix="/api/curriculum", tags=["Departments & Curriculum"])


def _sum_deg_sections(deg_plan: Dict) -> int:
    total = 0
    for val in (deg_plan or {}).values():
        if isinstance(val, dict):
            total += sum(int(x) for x in val.values())
        elif isinstance(val, (int, float)):
            total += int(val)
    return total


@router.get("/catalog")
def get_catalog(
    semester: str = Query(default="Fall", pattern="^(Fall|Spring|Summer)$"),
    user: Dict = Depends(require_staff),
):
    catalog = load_catalog(CATALOG_PATH)
    versions = get_degree_versions_map(catalog)
    plan = load_section_plan(semester, catalog, versions)
    confirmations = load_confirmations(semester)

    if user["role"] != "Admin":
        dept = user["department"]
        catalog = {dept: catalog.get(dept, {})} if dept in catalog else {}
        plan = {dept: plan.get(dept, {})} if dept in plan else {}

    confirmed_depts = set(confirmations.get("departments", []))
    confirmed_deg_map = confirmations.get("degrees", {})

    summary = []
    for dept, degs in catalog.items():
        total_sec, total_courses = 0, 0
        dept_conf_degs = set(confirmed_deg_map.get(dept, []))
        degree_cards = []
        for deg, sems in degs.items():
            dkey = f"{dept}||{deg}"
            deg_vers = versions.get(dkey, {}).get("versions", {})
            deg_plan = plan.get(dept, {}).get(deg, {})
            deg_courses = sum(len(crs) for crs in sems.values())
            deg_secs = _sum_deg_sections(deg_plan)

            # Breakdown of active sections per curriculum year (e.g. {"2023": 8, "2025": 8})
            active_by_year = {}
            for vk, sem_map in deg_plan.items():
                if isinstance(sem_map, dict):
                    s_sum = sum(int(v) for v in sem_map.values())
                    if s_sum > 0:
                        active_by_year[vk] = s_sum

            total_courses += deg_courses
            total_sec += deg_secs
            degree_cards.append({
                "degree": deg,
                "semester_count": len(sems),
                "course_count": deg_courses,
                "total_sections": deg_secs,
                "active_by_year": active_by_year,
                "versions_count": len(deg_vers),
                "confirmed": deg in dept_conf_degs or dept in confirmed_depts,
            })
        summary.append({
            "department": dept,
            "degree_count": len(degs),
            "confirmed_degrees": sum(1 for dc in degree_cards if dc["confirmed"]),
            "course_count": total_courses,
            "active_sections": total_sec,
            "confirmed": dept in confirmed_depts,
            "degrees": degree_cards,
        })

    return {
        "semester": semester,
        "summary": summary,
        "catalog": catalog,
        "section_plan": plan,
        "confirmations": confirmations,
        "versions": versions,
    }


@router.post("/bulk-section-fill")
def bulk_section_fill(body: BulkSectionFillRequest, user: Dict = Depends(require_staff)):
    """
    Quick Section Fill targeting a specific Curriculum Year (e.g. 2017, 2023, 2025, 2026)
    without wiping sections configured under other curriculum years!
    """
    catalog = load_catalog(CATALOG_PATH)
    versions = get_degree_versions_map(catalog)
    plan = load_section_plan(body.semester, catalog, versions)
    conf = load_confirmations(body.semester)
    sem_low = body.semester.lower()

    if body.scope == "all":
        if user["role"] != "Admin":
            raise HTTPException(status_code=403, detail="Only Admin can apply sections across all departments.")
        target_depts = list(catalog.keys())
    else:
        enforce_dept_scope(user, body.department)
        if body.department not in catalog:
            raise HTTPException(status_code=404, detail=f"Department '{body.department}' not found.")
        target_depts = [body.department]

    updated_degrees = 0
    for dept in target_depts:
        degs = catalog.get(dept, {})
        target_degs = [body.degree] if (body.scope == "degree" and body.degree and body.degree in degs) else list(degs.keys())
        for deg in target_degs:
            dkey = f"{dept}||{deg}"
            vers = versions.get(dkey, {}).get("versions", {})
            vkey = body.version_key if body.version_key in vers else next(iter(vers.keys()), "2025")
            v_sems = vers.get(vkey, {}).get("semesters", degs[deg])
            plan.setdefault(dept, {}).setdefault(deg, {}).setdefault(vkey, {})
            for s_str in v_sems.keys():
                s_num = int(s_str)
                if body.mode == "all":
                    val = body.sections
                elif body.mode == "sem_1_4":
                    val = body.sections if 1 <= s_num <= 4 else plan[dept][deg][vkey].get(str(s_str), 0)
                elif body.mode == "sem_5_8":
                    val = body.sections if 5 <= s_num <= 8 else plan[dept][deg][vkey].get(str(s_str), 0)
                else:  # odd_even
                    if sem_low == "fall":
                        val = body.sections if (s_num % 2 == 1) else 0
                    elif sem_low == "spring":
                        val = body.sections if (s_num % 2 == 0) else 0
                    else:
                        val = body.sections if s_num == 1 else 0
                plan[dept][deg][vkey][str(s_str)] = val
            if body.confirm:
                dlist = conf.setdefault("degrees", {}).setdefault(dept, [])
                if deg not in dlist:
                    dlist.append(deg)
            updated_degrees += 1

        if body.confirm and body.scope in ("department", "all"):
            depts_c = conf.setdefault("departments", [])
            if dept not in depts_c:
                depts_c.append(dept)

    save_section_plan(body.semester, plan)
    if body.confirm:
        save_confirmations(body.semester, conf)

    mode_labels = {
        "all": "ALL semesters (1–8)",
        "sem_1_4": "Semesters 1–4",
        "sem_5_8": "Semesters 5–8",
        "odd_even": "Odd semesters" if sem_low == "fall" else "Even semesters",
    }
    return {
        "ok": True,
        "message": f"[{body.version_key} Curriculum] Assigned {body.sections} section(s) to {mode_labels.get(body.mode, body.mode)} across {updated_degrees} degree(s) ({body.semester}).",
    }


@router.post("/semester-section/adjust")
def adjust_semester_section(body: AdjustSemesterSectionRequest, user: Dict = Depends(require_staff)):
    """Inline + Add Section, - Remove 1, or Clear (0) for a specific Curriculum Year & Semester."""
    enforce_dept_scope(user, body.department)
    catalog = load_catalog(CATALOG_PATH)
    versions = get_degree_versions_map(catalog)
    plan = load_section_plan(body.semester, catalog, versions)
    ver_plan = plan.setdefault(body.department, {}).setdefault(body.degree, {}).setdefault(body.version_key, {})
    cur = int(ver_plan.get(str(body.semester_str), 0))

    if body.action == "add":
        nxt = min(15, cur + 1)
    elif body.action == "remove":
        nxt = max(0, cur - 1)
    elif body.action == "clear":
        nxt = 0
    else:
        nxt = max(0, min(15, int(body.count if body.count is not None else cur)))

    ver_plan[str(body.semester_str)] = nxt
    save_section_plan(body.semester, plan)
    return {
        "ok": True,
        "version_key": body.version_key,
        "semester_str": str(body.semester_str),
        "sections": nxt,
        "message": f"[{body.version_key} Curriculum] Semester {body.semester_str} sections set to {nxt} ({body.degree}).",
    }


@router.post("/section-plan")
def update_section_plan(body: SectionPlanUpdateRequest, user: Dict = Depends(require_staff)):
    enforce_dept_scope(user, body.department)
    catalog = load_catalog(CATALOG_PATH)
    versions = get_degree_versions_map(catalog)
    plan = load_section_plan(body.semester, catalog, versions)
    ver_plan = plan.setdefault(body.department, {}).setdefault(body.degree, {}).setdefault(body.version_key, {})
    for s_str, count in body.semesters.items():
        ver_plan[str(s_str)] = max(0, min(15, int(count)))
    save_section_plan(body.semester, plan)
    if body.confirm_degree:
        conf = load_confirmations(body.semester)
        dlist = conf.setdefault("degrees", {}).setdefault(body.department, [])
        if body.degree not in dlist:
            dlist.append(body.degree)
        save_confirmations(body.semester, conf)
    return {"ok": True, "message": f"Confirmed {body.degree} ({body.semester}) section plan."}


@router.post("/reset-sections")
def reset_sections(
    semester: str = Query(default="Fall", pattern="^(Fall|Spring|Summer)$"),
    department: str = Query(default="All"),
    degree: str = Query(default=""),
    version_key: str = Query(default=""),
    user: Dict = Depends(require_staff),
):
    """Resets section counts back to 0 (for a specific curriculum year, degree, department, or whole university)."""
    catalog = load_catalog(CATALOG_PATH)
    versions = get_degree_versions_map(catalog)
    plan = load_section_plan(semester, catalog, versions)
    conf = load_confirmations(semester)

    if department == "All":
        if user["role"] != "Admin":
            raise HTTPException(status_code=403, detail="Only Admin can reset all departments.")
        target_depts = list(catalog.keys())
    else:
        enforce_dept_scope(user, department)
        target_depts = [department]

    for dept in target_depts:
        target_degs = [degree] if (degree and degree in catalog.get(dept, {})) else list(catalog.get(dept, {}).keys())
        for deg in target_degs:
            deg_plan = plan.setdefault(dept, {}).setdefault(deg, {})
            vkeys = [version_key] if (version_key and version_key in deg_plan) else list(deg_plan.keys())
            for vk in vkeys:
                if isinstance(deg_plan.get(vk), dict):
                    deg_plan[vk] = {str(s): 0 for s in deg_plan[vk].keys()}
        if not degree and not version_key:
            if dept in conf.get("departments", []):
                conf["departments"].remove(dept)
            conf.get("degrees", {}).pop(dept, None)

    save_section_plan(semester, plan)
    save_confirmations(semester, conf)
    lbl = f"{version_key} Curriculum of {degree}" if (degree and version_key) else (degree or department)
    return {"ok": True, "message": f"Reset section counts to 0 for {lbl} ({semester})."}


@router.post("/confirm-department")
def confirm_department(
    semester: str = Query(default="Fall", pattern="^(Fall|Spring|Summer)$"),
    department: str = Query(...),
    confirmed: bool = Query(default=True),
    user: Dict = Depends(require_staff),
):
    enforce_dept_scope(user, department)
    catalog = load_catalog(CATALOG_PATH)
    conf = load_confirmations(semester)
    depts = conf.setdefault("departments", [])
    if confirmed:
        if department not in depts:
            depts.append(department)
        conf.setdefault("degrees", {})[department] = list(catalog.get(department, {}).keys())
    elif department in depts:
        depts.remove(department)
    save_confirmations(semester, conf)
    return {"ok": True, "departments": depts, "message": f"{'Confirmed' if confirmed else 'Unconfirmed'} {department} for {semester}."}


@router.post("/confirm-pending")
def confirm_all_pending(
    semester: str = Query(default="Fall", pattern="^(Fall|Spring|Summer)$"),
    user: Dict = Depends(require_staff),
):
    if user["role"] != "Admin":
        raise HTTPException(status_code=403, detail="Only Admin can confirm all pending departments.")
    catalog = load_catalog(CATALOG_PATH)
    conf = load_confirmations(semester)
    conf["departments"] = list(catalog.keys())
    conf["degrees"] = {dept: list(degs.keys()) for dept, degs in catalog.items()}
    save_confirmations(semester, conf)
    return {"ok": True, "departments": conf["departments"], "message": f"Confirmed all {len(catalog)} departments with current plans."}


@router.post("/course/add")
def add_course(body: AddCourseRequest, user: Dict = Depends(require_staff)):
    enforce_dept_scope(user, body.department)
    catalog = load_catalog(CATALOG_PATH)
    ok, msg = add_course_to_version(
        catalog, body.department, body.degree, body.version_key, body.semester_str,
        body.code, body.title, credits=body.credits, room_type=body.room_type,
        level=body.level, sections_override=body.sections_override,
        include_lab=body.include_lab, lab_room_type=body.lab_room_type, catalog_path=CATALOG_PATH,
    )
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    return {"ok": True, "message": msg}


@router.post("/course/remove")
def remove_course(body: RemoveCourseRequest, user: Dict = Depends(require_staff)):
    enforce_dept_scope(user, body.department)
    catalog = load_catalog(CATALOG_PATH)
    ok, msg = remove_course_from_version(
        catalog, body.department, body.degree, body.version_key, body.semester_str, body.course_code, catalog_path=CATALOG_PATH
    )
    if not ok:
        raise HTTPException(status_code=404, detail=msg)
    return {"ok": True, "message": msg}


@router.post("/course/sections")
def update_course_sections(body: CourseSectionOverrideRequest, user: Dict = Depends(require_staff)):
    enforce_dept_scope(user, body.department)
    catalog = load_catalog(CATALOG_PATH)
    ok, msg = set_course_section_override_in_version(
        catalog, body.department, body.degree, body.version_key, body.semester_str,
        body.course_code, body.course_index, body.sections_override, catalog_path=CATALOG_PATH,
    )
    if not ok:
        raise HTTPException(status_code=404, detail=msg)
    return {"ok": True, "message": msg}


@router.post("/version/clone")
def clone_version(body: CloneVersionRequest, user: Dict = Depends(require_staff)):
    enforce_dept_scope(user, body.department)
    catalog = load_catalog(CATALOG_PATH)
    if body.department not in catalog or body.degree not in catalog[body.department]:
        raise HTTPException(status_code=404, detail="Department or degree not found.")
    ok, msg = clone_curriculum_version(catalog, body.department, body.degree, body.version_name, apply_to_batch=body.apply_to_batch)
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    return {"ok": True, "message": msg}


@router.post("/version/restore")
def restore_version(body: RestoreVersionRequest, user: Dict = Depends(require_staff)):
    enforce_dept_scope(user, body.department)
    catalog = load_catalog(CATALOG_PATH)
    _, ok = restore_curriculum_version(catalog, body.department, body.degree, body.version_name, catalog_path=CATALOG_PATH)
    if not ok:
        raise HTTPException(status_code=404, detail="Curriculum version not found.")
    return {"ok": True, "message": f"Selected {body.version_name} Curriculum for {body.degree}."}


@router.delete("/version")
def delete_version(department: str = Query(...), degree: str = Query(...), version_name: str = Query(...), user: Dict = Depends(require_staff)):
    enforce_dept_scope(user, department)
    ok, msg = remove_curriculum_version(department, degree, version_name)
    if not ok:
        raise HTTPException(status_code=404, detail=msg)
    return {"ok": True, "message": msg}


@router.post("/parse-hec-pdf")
async def parse_hec_pdf_endpoint(
    file: UploadFile = File(...),
    department: str = Form(default="Computing"),
    code_prefix: str = Form(default="HEC"),
    user: Dict = Depends(require_staff),
):
    enforce_dept_scope(user, department)
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Please upload a valid .pdf curriculum booklet.")
    content = await file.read()
    if len(content) > 25 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="PDF file exceeds 25 MB limit.")
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
            tmp.write(content)
            tmp_path = tmp.name
        parsed = parse_hec_curriculum_pdf(tmp_path, code_prefix=code_prefix, department=department)
        return {"ok": True, "filename": file.filename, "parsed": parsed}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to parse curriculum PDF: {exc}")
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.remove(tmp_path)


@router.post("/import-hec")
def import_hec_curriculum(body: ImportHecCurriculumRequest, user: Dict = Depends(require_staff)):
    """Imports a parsed HEC PDF into a specific Curriculum Year tab (e.g. 2017, 2023, 2025, 2026) without overwriting other years!"""
    enforce_dept_scope(user, body.department)
    catalog = load_catalog(CATALOG_PATH)
    vd = get_degree_versions_map(catalog)
    dkey = f"{body.department}||{body.degree}"

    cleaned_sems = {
        str(s_str): [
            {
                "code": str(c.get("code", "HEC101")).strip().upper(),
                "title": str(c.get("title", "Untitled Course")).strip(),
                "credits": str(c.get("credits", "3+0")).strip(),
                "room_type": str(c.get("room_type", "Lecture")).strip(),
                "level": str(c.get("level", "UG/MS")).strip(),
            }
            for c in crs_list
            if str(c.get("title", "")).strip()
        ]
        for s_str, crs_list in body.semesters.items()
    }

    target_ver = (body.version_name or "2026").strip()
    vd.setdefault(dkey, {"active_version": target_ver, "versions": {}})
    vd[dkey]["versions"][target_ver] = {
        "year": target_ver,
        "label": f"{target_ver} Curriculum" if "curriculum" not in target_ver.lower() else target_ver,
        "batch_scope": f"Imported {target_ver} Curriculum",
        "semesters": cleaned_sems,
    }
    vd[dkey]["active_version"] = target_ver
    save_curriculum_versions(vd)

    # Ensure degree exists in catalog too
    if body.degree not in catalog.setdefault(body.department, {}):
        catalog[body.department][body.degree] = copy.deepcopy(cleaned_sems)
        save_catalog(catalog, CATALOG_PATH)

    return {
        "ok": True,
        "version_key": target_ver,
        "message": f"Imported {sum(len(v) for v in cleaned_sems.values())} courses into '{target_ver} Curriculum' of {body.degree} (other year curricula untouched).",
    }


@router.put("/course/update")
def update_course(body: UpdateCourseRequest, user: Dict = Depends(require_staff)):
    """Edit / customize any course (especially Elective / Domain Elective / Specialization) with a new Code, Title, Credits, Room Type, and Level."""
    enforce_dept_scope(user, body.department)
    catalog = load_catalog(CATALOG_PATH)
    ok, msg = update_course_in_version(
        catalog,
        body.department,
        body.degree,
        body.version_key,
        body.semester_str,
        body.course_index,
        body.old_code,
        body.new_code,
        body.new_title,
        new_credits=body.new_credits,
        new_room_type=body.new_room_type,
        new_level=body.new_level,
        catalog_path=CATALOG_PATH,
    )
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    return {"ok": True, "message": msg}
