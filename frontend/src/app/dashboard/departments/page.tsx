"use client";

import React, { useEffect, useState, useCallback } from "react";
import {
  BookOpen,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Download,
  FileUp,
  Layers,
  Loader2,
  Minus,
  Pencil,
  Plus,
  RotateCcw,
  Save,
  Search,
  Trash2,
} from "lucide-react";
import { apiFetch, downloadAuthFile } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Alert } from "@/components/ui/alert";
import { Dialog } from "@/components/ui/dialog";

function sectionLetters(n: number): string[] {
  const out: string[] = [];
  for (let i = 0; i < Math.min(15, Math.max(0, n)); i++) {
    out.push(String.fromCharCode(65 + i));
  }
  return out;
}

function sortYearKeys(keys: string[]): string[] {
  return [...keys].sort((a, b) => {
    const na = parseInt(a.replace(/\D/g, ""), 10) || 9999;
    const nb = parseInt(b.replace(/\D/g, ""), 10) || 9999;
    return na !== nb ? na - nb : a.localeCompare(b);
  });
}

function isPlaceholderElective(title: string, code: string): boolean {
  const txt = `${code} ${title}`.toLowerCase();
  return (
    txt.includes("elective") ||
    txt.includes("domain") ||
    txt.includes("specialization") ||
    txt.includes("interdisciplinary") ||
    txt.includes("ids-") ||
    txt.includes("ids ") ||
    txt.includes("hei decided") ||
    txt.includes("elec")
  );
}

export default function DepartmentsCurriculumPage() {
  const { user, isAdmin, semester } = useAuth();
  const [data, setData] = useState<any>(null);
  const [selectedDept, setSelectedDept] = useState<string>("");
  const [selectedDegree, setSelectedDegree] = useState<string>("");
  const [selectedYear, setSelectedYear] = useState<string>("2025");
  const [msg, setMsg] = useState<{ type: "success" | "error" | "info"; text: string } | null>(null);

  // Quick Fill Controls
  const [quickOpen, setQuickOpen] = useState(true);
  const [quickSections, setQuickSections] = useState(2);
  const [quickBulkYear, setQuickBulkYear] = useState("2025");
  const [applyingBulk, setApplyingBulk] = useState(false);

  // Searches
  const [deptSearch, setDeptSearch] = useState("");
  const [degSearch, setDegSearch] = useState("");
  const [courseSearch, setCourseSearch] = useState("");

  // Add Course Form & Quick Semester Modal (scoped to selectedYear!)
  const [newSem, setNewSem] = useState("1");
  const [newCode, setNewCode] = useState("");
  const [newTitle, setNewTitle] = useState("");
  const [newCredits, setNewCredits] = useState("3+0");
  const [newRoomType, setNewRoomType] = useState("Lecture");
  const [newLevel, setNewLevel] = useState("UG/MS");
  const [newIncludeLab, setNewIncludeLab] = useState(false);
  const [addModalSem, setAddModalSem] = useState<string | null>(null);
  const [savingAdd, setSavingAdd] = useState(false);

  // Edit / Customize Course Modal (Rename Elective / Domain / Any Course with New Code & Title!)
  const [editTarget, setEditTarget] = useState<{
    semStr: string;
    origIdx: number;
    oldCode: string;
    code: string;
    title: string;
    credits: string;
    room_type: string;
    level: string;
  } | null>(null);
  const [savingEdit, setSavingEdit] = useState(false);

  // Curriculum PDF Importer Modal
  const [hecOpen, setHecOpen] = useState(false);
  const [hecFile, setHecFile] = useState<File | null>(null);
  const [hecPrefix, setHecPrefix] = useState("CS");
  const [hecTargetYear, setHecTargetYear] = useState("2026");
  const [hecParsing, setHecParsing] = useState(false);
  const [hecParsed, setHecParsed] = useState<any>(null);
  const [hecImporting, setHecImporting] = useState(false);

  const loadCatalog = useCallback(async () => {
    try {
      const res = await apiFetch(`/api/curriculum/catalog?semester=${semester}`);
      setData(res);
      if (!isAdmin && user?.department && !selectedDept) {
        setSelectedDept(user.department);
      }
    } catch (e: any) {
      setMsg({ type: "error", text: e.message });
    }
  }, [semester, isAdmin, user?.department, selectedDept]);

  useEffect(() => {
    loadCatalog();
  }, [semester]);

  const handleBulkFill = async (
    scope: "all" | "department" | "degree",
    mode: "odd_even" | "all" | "sem_1_4" | "sem_5_8",
    versionKey: string,
    deptName = selectedDept,
    degName = selectedDegree
  ) => {
    setApplyingBulk(true);
    setMsg(null);
    try {
      const res = await apiFetch("/api/curriculum/bulk-section-fill", {
        method: "POST",
        body: JSON.stringify({
          semester,
          scope,
          department: scope === "all" ? "All" : deptName,
          degree: scope === "degree" ? degName : null,
          version_key: versionKey,
          sections: quickSections,
          mode,
          confirm: true,
        }),
      });
      setMsg({ type: "success", text: res.message });
      await loadCatalog();
    } catch (e: any) {
      setMsg({ type: "error", text: e.message });
    } finally {
      setApplyingBulk(false);
    }
  };

  const handleAdjustSection = async (
    semStr: string,
    action: "add" | "remove" | "clear" | "set",
    count?: number
  ) => {
    try {
      const res = await apiFetch("/api/curriculum/semester-section/adjust", {
        method: "POST",
        body: JSON.stringify({
          semester,
          department: selectedDept,
          degree: selectedDegree,
          version_key: selectedYear,
          semester_str: semStr,
          action,
          count,
        }),
      });
      setMsg({ type: "success", text: res.message });
      await loadCatalog();
    } catch (e: any) {
      setMsg({ type: "error", text: e.message });
    }
  };

  const handleCourseSectionOverride = async (
    semStr: string,
    courseCode: string,
    courseIndex: number,
    nextVal: number
  ) => {
    try {
      const res = await apiFetch("/api/curriculum/course/sections", {
        method: "POST",
        body: JSON.stringify({
          department: selectedDept,
          degree: selectedDegree,
          version_key: selectedYear,
          semester_str: semStr,
          course_code: courseCode,
          course_index: courseIndex,
          sections_override: nextVal,
        }),
      });
      setMsg({ type: "success", text: res.message });
      await loadCatalog();
    } catch (e: any) {
      setMsg({ type: "error", text: e.message });
    }
  };

  const handleConfirmDept = async (deptName: string, confirmed: boolean) => {
    try {
      const res = await apiFetch(
        `/api/curriculum/confirm-department?semester=${semester}&department=${encodeURIComponent(deptName)}&confirmed=${confirmed}`,
        { method: "POST" }
      );
      setMsg({ type: "success", text: res.message });
      await loadCatalog();
    } catch (e: any) {
      setMsg({ type: "error", text: e.message });
    }
  };

  const handleConfirmDegree = async () => {
    const curPlan = data?.section_plan?.[selectedDept]?.[selectedDegree]?.[selectedYear] || {};
    try {
      const res = await apiFetch("/api/curriculum/section-plan", {
        method: "POST",
        body: JSON.stringify({
          semester,
          department: selectedDept,
          degree: selectedDegree,
          version_key: selectedYear,
          semesters: curPlan,
          confirm_degree: true,
        }),
      });
      setMsg({ type: "success", text: res.message });
      await loadCatalog();
    } catch (e: any) {
      setMsg({ type: "error", text: e.message });
    }
  };

  const handleAddCourse = async (e: React.FormEvent, overrideSem?: string) => {
    e.preventDefault();
    setSavingAdd(true);
    try {
      const targetSem = overrideSem || newSem;
      const res = await apiFetch("/api/curriculum/course/add", {
        method: "POST",
        body: JSON.stringify({
          department: selectedDept,
          degree: selectedDegree,
          version_key: selectedYear,
          semester_str: targetSem,
          code: newCode,
          title: newTitle,
          credits: newCredits,
          room_type: newRoomType,
          level: newLevel,
          include_lab: newIncludeLab,
        }),
      });
      setNewCode("");
      setNewTitle("");
      setNewIncludeLab(false);
      setAddModalSem(null);
      setMsg({ type: "success", text: res.message });
      await loadCatalog();
    } catch (e: any) {
      setMsg({ type: "error", text: e.message });
    } finally {
      setSavingAdd(false);
    }
  };

  const handleUpdateCourse = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editTarget) return;
    setSavingEdit(true);
    try {
      const res = await apiFetch("/api/curriculum/course/update", {
        method: "PUT",
        body: JSON.stringify({
          department: selectedDept,
          degree: selectedDegree,
          version_key: selectedYear,
          semester_str: editTarget.semStr,
          course_index: editTarget.origIdx,
          old_code: editTarget.oldCode,
          new_code: editTarget.code,
          new_title: editTarget.title,
          new_credits: editTarget.credits,
          new_room_type: editTarget.room_type,
          new_level: editTarget.level,
        }),
      });
      setEditTarget(null);
      setMsg({ type: "success", text: res.message });
      await loadCatalog();
    } catch (e: any) {
      setMsg({ type: "error", text: e.message });
    } finally {
      setSavingEdit(false);
    }
  };

  const handleRemoveCourse = async (semStr: string, code: string) => {
    try {
      const res = await apiFetch("/api/curriculum/course/remove", {
        method: "POST",
        body: JSON.stringify({
          department: selectedDept,
          degree: selectedDegree,
          version_key: selectedYear,
          semester_str: semStr,
          course_code: code,
        }),
      });
      setMsg({ type: "info", text: res.message });
      await loadCatalog();
    } catch (e: any) {
      setMsg({ type: "error", text: e.message });
    }
  };

  const handleParsePdf = async () => {
    if (!hecFile) return;
    setHecParsing(true);
    setHecParsed(null);
    try {
      const fd = new FormData();
      fd.append("file", hecFile);
      fd.append("department", selectedDept || "Computing");
      fd.append("code_prefix", hecPrefix || "HEC");
      const res = await apiFetch("/api/curriculum/parse-hec-pdf", { method: "POST", body: fd });
      setHecParsed(res.parsed);
      if (res.parsed?.hec_year) setHecTargetYear(String(res.parsed.hec_year));
    } catch (e: any) {
      setMsg({ type: "error", text: e.message });
    } finally {
      setHecParsing(false);
    }
  };

  const handleImportPdf = async () => {
    if (!hecParsed || !hecTargetYear.trim()) return;
    setHecImporting(true);
    try {
      const res = await apiFetch("/api/curriculum/import-hec", {
        method: "POST",
        body: JSON.stringify({
          department: selectedDept,
          degree: selectedDegree,
          version_name: hecTargetYear.trim(),
          semesters: hecParsed.semesters,
        }),
      });
      setSelectedYear(res.version_key || hecTargetYear.trim());
      setHecOpen(false);
      setHecParsed(null);
      setHecFile(null);
      setMsg({ type: "success", text: res.message });
      await loadCatalog();
    } catch (e: any) {
      setMsg({ type: "error", text: e.message });
    } finally {
      setHecImporting(false);
    }
  };

  const summaryList: any[] = data?.summary || [];
  const deptObj = summaryList.find((s) => s.department === selectedDept);

  // ============================================================================
  // LEVEL 1: ALL DEPARTMENTS DIRECTORY
  // ============================================================================
  if (!selectedDept) {
    const filteredDepts = summaryList.filter(
      (s) => !deptSearch.trim() || s.department.toLowerCase().includes(deptSearch.trim().toLowerCase())
    );
    return (
      <div className="space-y-5">
        <PageHeader
          title={`Departments & Degrees — ${semester} Semester`}
          subtitle="Select a department to manage 2017, 2023, 2025, and 2026 curricula and sections"
          backHref="/dashboard"
          actions={
            isAdmin ? (
              <Button
                variant="outline"
                size="sm"
                className="text-red-600 hover:text-red-700"
                onClick={() =>
                  apiFetch(`/api/curriculum/reset-sections?semester=${semester}&department=All`, { method: "POST" })
                    .then((r) => { setMsg({ type: "info", text: r.message }); loadCatalog(); })
                    .catch((e) => setMsg({ type: "error", text: e.message }))
                }
              >
                <Trash2 className="h-3.5 w-3.5" /> Reset All Sections to 0
              </Button>
            ) : undefined
          }
        />

        {msg && <Alert variant={msg.type}>{msg.text}</Alert>}

        {isAdmin && (
          <div className="rounded-xl border border-slate-200 bg-white shadow-sm overflow-hidden">
            <button
              type="button"
              onClick={() => setQuickOpen((v) => !v)}
              className="flex w-full items-center gap-2 px-4 py-3 text-xs font-semibold text-iu-navy hover:bg-slate-50"
            >
              {quickOpen ? <ChevronDown className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}
              University-Wide Quick Section Fill (Pick Curriculum Year &amp; Apply Across All 8 Departments)
            </button>
            {quickOpen && (
              <div className="border-t border-slate-200 p-4 grid grid-cols-1 md:grid-cols-12 gap-3 items-end">
                <div className="md:col-span-2">
                  <label className="mb-1 block text-xs font-semibold text-slate-600">Curriculum</label>
                  <Select value={quickBulkYear} onChange={(e) => setQuickBulkYear(e.target.value)} className="h-10">
                    <option value="2017">2017 Curriculum</option>
                    <option value="2023">2023 Curriculum</option>
                    <option value="2025">2025 Curriculum</option>
                    <option value="2026">2026 Curriculum</option>
                  </Select>
                </div>
                <div className="md:col-span-2">
                  <label className="mb-1 block text-xs font-semibold text-slate-600">Sections</label>
                  <div className="flex items-center rounded-md border border-slate-300 bg-white h-10">
                    <button type="button" onClick={() => setQuickSections((v) => Math.max(0, v - 1))} className="px-2.5 py-2 text-slate-600 hover:bg-slate-100"><Minus className="h-3.5 w-3.5" /></button>
                    <input type="number" min={0} max={15} value={quickSections} onChange={(e) => setQuickSections(Math.max(0, Math.min(15, Number(e.target.value || 0))))} className="w-full text-center text-sm font-semibold text-iu-navy focus:outline-none" />
                    <button type="button" onClick={() => setQuickSections((v) => Math.min(15, v + 1))} className="px-2.5 py-2 text-slate-600 hover:bg-slate-100"><Plus className="h-3.5 w-3.5" /></button>
                  </div>
                </div>
                <div className="md:col-span-2">
                  <Button variant="outline" className="w-full h-10 text-xs font-semibold" disabled={applyingBulk} onClick={() => handleBulkFill("all", "sem_1_4", quickBulkYear)}>
                    Sem 1–4
                  </Button>
                </div>
                <div className="md:col-span-2">
                  <Button variant="outline" className="w-full h-10 text-xs font-semibold" disabled={applyingBulk} onClick={() => handleBulkFill("all", "sem_5_8", quickBulkYear)}>
                    Sem 5–8
                  </Button>
                </div>
                <div className="md:col-span-4">
                  <Button variant="default" className="w-full h-10 text-xs font-semibold" disabled={applyingBulk} onClick={() => handleBulkFill("all", "all", quickBulkYear)}>
                    Apply ALL Semesters (1–8) &amp; Confirm
                  </Button>
                </div>
              </div>
            )}
          </div>
        )}

        <div>
          <label className="mb-1 block text-xs font-semibold text-slate-600">Search Department</label>
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <Input className="pl-9" placeholder="Filter departments..." value={deptSearch} onChange={(e) => setDeptSearch(e.target.value)} />
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {filteredDepts.map((d) => (
            <div key={d.department} className="rounded-xl border border-slate-200 border-l-4 border-l-iu-navy bg-white p-5 shadow-sm space-y-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h3 className="text-base font-bold text-iu-navy">Department of {d.department}</h3>
                  <p className="mt-0.5 text-xs text-slate-500">
                    {d.degree_count} Degree Programs • {d.active_sections} Active Sections
                  </p>
                </div>
                <Badge variant={d.confirmed ? "success" : "secondary"} className="text-[10px]">
                  {d.confirmed ? "CONFIRMED" : "PENDING"}
                </Badge>
              </div>
              <Button className="w-full h-9 text-xs font-semibold" onClick={() => setSelectedDept(d.department)}>
                Open Department &amp; Degrees
              </Button>
            </div>
          ))}
        </div>
      </div>
    );
  }

  // ============================================================================
  // LEVEL 2: DEPARTMENT DETAIL
  // ============================================================================
  if (!selectedDegree) {
    const degCards: any[] = (deptObj?.degrees || []).filter(
      (dc: any) => !degSearch.trim() || dc.degree.toLowerCase().includes(degSearch.trim().toLowerCase())
    );
    const confDegs = deptObj?.confirmed_degrees ?? 0;
    const totalDegs = deptObj?.degree_count ?? 1;
    const pct = Math.round((confDegs / Math.max(1, totalDegs)) * 100);

    return (
      <div className="space-y-5">
        <PageHeader
          title={`Department of ${selectedDept}`}
          subtitle={`${semester} Semester • ${totalDegs} Degree Programs`}
          onBack={isAdmin ? () => setSelectedDept("") : undefined}
          backHref={!isAdmin ? "/dashboard" : undefined}
          actions={
            <Button
              variant="outline"
              size="sm"
              className="text-red-600 hover:text-red-700"
              onClick={() =>
                apiFetch(`/api/curriculum/reset-sections?semester=${semester}&department=${encodeURIComponent(selectedDept)}`, { method: "POST" })
                  .then((r) => { setMsg({ type: "info", text: r.message }); loadCatalog(); })
                  .catch((e) => setMsg({ type: "error", text: e.message }))
              }
            >
              <Trash2 className="h-3.5 w-3.5" /> Reset Dept Sections to 0
            </Button>
          }
        />

        {msg && <Alert variant={msg.type}>{msg.text}</Alert>}

        <div className="grid grid-cols-1 md:grid-cols-12 gap-3 items-center">
          <div className="md:col-span-6 space-y-1.5">
            <div className="text-xs font-semibold text-slate-700">Confirmed Degrees: {confDegs} of {totalDegs}</div>
            <div className="h-2 w-full rounded-full bg-slate-200 overflow-hidden">
              <div className="h-full bg-blue-600 transition-all" style={{ width: `${pct}%` }} />
            </div>
          </div>
          <div className="md:col-span-3">
            <Button variant="default" className="w-full h-10 text-xs font-semibold" onClick={() => handleConfirmDept(selectedDept, !deptObj?.confirmed)}>
              {deptObj?.confirmed ? "Confirmed ✓ (Click to Reset)" : "Confirm Department"}
            </Button>
          </div>
          <div className="md:col-span-3">
            <Button
              variant="outline"
              className="w-full h-10 text-xs font-semibold"
              onClick={() =>
                downloadAuthFile(
                  `/api/timetable/export/department?semester=${semester}&department=${encodeURIComponent(selectedDept)}`,
                  `${selectedDept.replace(/\s+/g, "_")}_${semester}_Timetable.xlsx`
                ).catch((e) => setMsg({ type: "error", text: e.message }))
              }
            >
              <Download className="h-3.5 w-3.5" /> Prepare Dept Excel
            </Button>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white shadow-sm overflow-hidden">
          <button
            type="button"
            onClick={() => setQuickOpen((v) => !v)}
            className="flex w-full items-center gap-2 px-4 py-3 text-xs font-semibold text-iu-navy hover:bg-slate-50"
          >
            {quickOpen ? <ChevronDown className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}
            Department-Wide Quick Section Fill (Pick Curriculum Year &amp; Apply Across All Degrees)
          </button>
          {quickOpen && (
            <div className="border-t border-slate-200 p-4 grid grid-cols-1 md:grid-cols-12 gap-3 items-end">
              <div className="md:col-span-2">
                <label className="mb-1 block text-xs font-semibold text-slate-600">Curriculum</label>
                <Select value={quickBulkYear} onChange={(e) => setQuickBulkYear(e.target.value)} className="h-10">
                  <option value="2017">2017 Curriculum</option>
                  <option value="2023">2023 Curriculum</option>
                  <option value="2025">2025 Curriculum</option>
                  <option value="2026">2026 Curriculum</option>
                </Select>
              </div>
              <div className="md:col-span-2">
                <label className="mb-1 block text-xs font-semibold text-slate-600">Sections</label>
                <div className="flex items-center rounded-md border border-slate-300 bg-white h-10">
                  <button type="button" onClick={() => setQuickSections((v) => Math.max(0, v - 1))} className="px-2.5 py-2 text-slate-600 hover:bg-slate-100"><Minus className="h-3.5 w-3.5" /></button>
                  <input type="number" min={0} max={15} value={quickSections} onChange={(e) => setQuickSections(Math.max(0, Math.min(15, Number(e.target.value || 0))))} className="w-full text-center text-sm font-semibold text-iu-navy focus:outline-none" />
                  <button type="button" onClick={() => setQuickSections((v) => Math.min(15, v + 1))} className="px-2.5 py-2 text-slate-600 hover:bg-slate-100"><Plus className="h-3.5 w-3.5" /></button>
                </div>
              </div>
              <div className="md:col-span-2">
                <Button variant="outline" className="w-full h-10 text-xs font-semibold" disabled={applyingBulk} onClick={() => handleBulkFill("department", "sem_1_4", quickBulkYear)}>
                  Sem 1–4
                </Button>
              </div>
              <div className="md:col-span-2">
                <Button variant="outline" className="w-full h-10 text-xs font-semibold" disabled={applyingBulk} onClick={() => handleBulkFill("department", "sem_5_8", quickBulkYear)}>
                  Sem 5–8
                </Button>
              </div>
              <div className="md:col-span-4">
                <Button variant="default" className="w-full h-10 text-xs font-semibold" disabled={applyingBulk} onClick={() => handleBulkFill("department", "all", quickBulkYear)}>
                  Apply ALL Semesters (1–8) &amp; Confirm
                </Button>
              </div>
            </div>
          )}
        </div>

        <div>
          <label className="mb-1 block text-xs font-semibold text-slate-600">Search Degree Program</label>
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <Input className="pl-9" placeholder="Filter degree programs..." value={degSearch} onChange={(e) => setDegSearch(e.target.value)} />
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {degCards.map((dc) => {
            const yrEntries = Object.entries(dc.active_by_year || {});
            return (
              <div key={dc.degree} className={`rounded-xl border border-slate-200 border-l-4 ${dc.confirmed ? "border-l-emerald-600" : "border-l-iu-navy"} bg-white p-5 shadow-sm space-y-3`}>
                <div>
                  <h3 className="text-sm font-bold text-iu-navy">{dc.degree}</h3>
                  <p className="mt-0.5 text-xs text-slate-500">
                    {dc.semester_count} Semesters • {dc.total_sections} Active Sections Across Curricula
                  </p>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    <Badge variant={dc.confirmed ? "success" : "secondary"} className="text-[10px]">
                      {dc.confirmed ? "CONFIRMED" : "PENDING"}
                    </Badge>
                    {yrEntries.map(([yr, cnt]: [string, any]) => (
                      <Badge key={yr} variant="gold" className="text-[10px]">
                        {yr} Curriculum: {cnt} secs
                      </Badge>
                    ))}
                  </div>
                </div>
                <Button
                  className="w-full h-9 text-xs font-semibold"
                  onClick={() => {
                    setSelectedDegree(dc.degree);
                    const firstActiveYr = yrEntries.length > 0 ? yrEntries[0][0] : "2025";
                    setSelectedYear(firstActiveYr);
                  }}
                >
                  Open Curriculum Years (2017 / 2023 / 2025 / 2026) &amp; Sections
                </Button>
              </div>
            );
          })}
        </div>
      </div>
    );
  }

  // ============================================================================
  // LEVEL 3: DEGREE WORKSPACE — DIRECT INTERACTIVE CURRICULUM YEAR TABS (2017 | 2023 | 2025 | 2026)
  // Click any year -> its semesters & courses load immediately below; sections created under each year stay saved independently!
  // ============================================================================
  const dkey = `${selectedDept}||${selectedDegree}`;
  const degVersions: Record<string, any> = data?.versions?.[dkey]?.versions || {};
  const yearKeys = sortYearKeys(Object.keys(degVersions));
  const activeYearKey = yearKeys.includes(selectedYear) ? selectedYear : yearKeys[0] || "2025";
  const activeVerObj = degVersions[activeYearKey] || {};
  const currentSems: Record<string, any[]> =
    activeVerObj.semesters || data?.catalog?.[selectedDept]?.[selectedDegree] || {};
  const allYearPlans: Record<string, Record<string, number>> =
    data?.section_plan?.[selectedDept]?.[selectedDegree] || {};
  const activeYearPlan: Record<string, number> = allYearPlans[activeYearKey] || {};
  const sortedSemKeys = Object.keys(currentSems).sort((a, b) => Number(a) - Number(b));

  // Build active summary across ALL curriculum years of this degree!
  const multiYearSummary = yearKeys
    .map((yk) => {
      const yp = allYearPlans[yk] || {};
      const activeSems = Object.entries(yp)
        .filter(([, cnt]) => Number(cnt) > 0)
        .sort(([a], [b]) => Number(a) - Number(b));
      return { year: yk, activeSems, total: activeSems.reduce((acc, [, c]) => acc + Number(c), 0) };
    })
    .filter((item) => item.total > 0);

  return (
    <div className="space-y-5">
      <PageHeader
        title={selectedDegree}
        subtitle={`Department of ${selectedDept} • ${semester} Semester • Click any curriculum year below to create sections independently (e.g. 2023 Sem 5–8 + 2025 Sem 1–4)`}
        onBack={() => setSelectedDegree("")}
        actions={
          <>
            <Button variant="outline" size="sm" onClick={() => { setHecTargetYear(activeYearKey); setHecOpen(true); }}>
              <FileUp className="h-3.5 w-3.5" /> Import Curriculum PDF
            </Button>
            <Button variant="gold" size="sm" onClick={handleConfirmDegree}>
              <CheckCircle2 className="h-3.5 w-3.5" /> Confirm Degree Plan
            </Button>
          </>
        }
      />

      {msg && <Alert variant={msg.type}>{msg.text}</Alert>}

      {/* INTERACTIVE CURRICULUM YEAR TABS (2017 | 2023 | 2025 | 2026) — NO EYE VIEW, DIRECT SECTION CREATION! */}
      <Card className="border-iu-gold/70 bg-white shadow-sm">
        <CardHeader className="pb-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="text-sm flex items-center gap-2">
                <Layers className="h-4 w-4 text-iu-gold" />
                Curriculum Year Workspace — Click Any Year to Manage Its Courses &amp; Sections
              </CardTitle>
              <CardDescription>
                Each year keeps its own independent sections. For example, create Semester 5–8 sections under <strong>2023</strong> and Semester 1–4 sections under <strong>2025</strong> — both will be scheduled together with their curriculum year clearly labeled.
              </CardDescription>
            </div>
            <Button
              variant="outline"
              size="sm"
              className="text-xs text-red-600 hover:text-red-700"
              onClick={() =>
                apiFetch(
                  `/api/curriculum/reset-sections?semester=${semester}&department=${encodeURIComponent(selectedDept)}&degree=${encodeURIComponent(selectedDegree)}&version_key=${encodeURIComponent(activeYearKey)}`,
                  { method: "POST" }
                )
                  .then((r) => { setMsg({ type: "info", text: r.message }); loadCatalog(); })
                  .catch((e) => setMsg({ type: "error", text: e.message }))
              }
            >
              <Trash2 className="h-3.5 w-3.5" /> Clear {activeYearKey} Sections
            </Button>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            {yearKeys.map((yk) => {
              const vobj = degVersions[yk];
              const isSelected = yk === activeYearKey;
              const crsCnt = Object.values(vobj?.semesters || {}).reduce(
                (acc: number, arr: any) => acc + (arr?.length || 0),
                0
              );
              const yrPlan = allYearPlans[yk] || {};
              const secSum = Object.values(yrPlan).reduce((acc: number, n: any) => acc + Number(n || 0), 0);

              return (
                <button
                  key={yk}
                  type="button"
                  onClick={() => {
                    setSelectedYear(yk);
                    setMsg(null);
                  }}
                  className={`flex flex-col items-start rounded-xl border-2 p-3.5 text-left transition-all ${
                    isSelected
                      ? "border-iu-navy bg-iu-navy text-white shadow-md"
                      : "border-slate-200 bg-slate-50/70 text-iu-navy hover:border-iu-gold hover:bg-white"
                  }`}
                >
                  <div className="flex w-full items-center justify-between gap-2">
                    <span className="text-base font-extrabold tracking-tight">{yk} Curriculum</span>
                    <Badge
                      variant={secSum > 0 ? (isSelected ? "gold" : "success") : "secondary"}
                      className="text-[10px] shrink-0"
                    >
                      {secSum} {secSum === 1 ? "sec" : "secs"}
                    </Badge>
                  </div>
                  <div className={`mt-1 text-[11px] ${isSelected ? "text-amber-200" : "text-slate-500"}`}>
                    {crsCnt} courses • {vobj?.batch_scope || `${yk} Batch`}
                  </div>
                </button>
              );
            })}
          </div>

          {/* LIVE MULTI-YEAR ACTIVE OFFERING SUMMARY */}
          <div className="rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-xs">
            <div className="font-bold text-iu-navy mb-1">
              Active Offerings Summary for {selectedDegree} ({semester} Semester):
            </div>
            {multiYearSummary.length === 0 ? (
              <span className="text-slate-500">
                No sections created yet under any curriculum year. Use the controls below to add sections under <strong>{activeYearKey} Curriculum</strong>.
              </span>
            ) : (
              <div className="flex flex-wrap gap-2">
                {multiYearSummary.map((item) => (
                  <div
                    key={item.year}
                    className="inline-flex flex-wrap items-center gap-1.5 rounded-md border border-amber-300 bg-amber-50 px-2.5 py-1 text-amber-950"
                  >
                    <strong className="text-iu-navy">{item.year} Curriculum:</strong>
                    <span>
                      {item.activeSems.map(([s, c]) => `Sem ${s} (${c})`).join(", ")}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </CardContent>
      </Card>

      {/* QUICK SECTION FILL FOR THE CURRENTLY SELECTED CURRICULUM YEAR */}
      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-sm">
            Quick Section Fill — <span className="text-iu-gold">{activeYearKey} Curriculum</span>
          </CardTitle>
          <CardDescription>
            Assign sections specifically to <strong>{activeYearKey} Curriculum</strong> semesters (other curriculum years remain untouched)
          </CardDescription>
        </CardHeader>
        <CardContent className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-12 gap-2.5 items-end">
          <div className="lg:col-span-3">
            <label className="mb-1 block text-xs font-semibold text-slate-600">Sections</label>
            <div className="flex items-center rounded-md border border-slate-300 bg-white h-10">
              <button type="button" onClick={() => setQuickSections((v) => Math.max(0, v - 1))} className="px-3 py-2 text-slate-600 hover:bg-slate-100"><Minus className="h-3.5 w-3.5" /></button>
              <input type="number" min={0} max={15} value={quickSections} onChange={(e) => setQuickSections(Math.max(0, Math.min(15, Number(e.target.value || 0))))} className="w-full text-center text-sm font-semibold text-iu-navy focus:outline-none" />
              <button type="button" onClick={() => setQuickSections((v) => Math.min(15, v + 1))} className="px-3 py-2 text-slate-600 hover:bg-slate-100"><Plus className="h-3.5 w-3.5" /></button>
            </div>
          </div>
          <div className="lg:col-span-2">
            <Button variant="outline" className="w-full h-10 text-xs font-semibold" disabled={applyingBulk} onClick={() => handleBulkFill("degree", "sem_1_4", activeYearKey)}>
              Apply Sem 1–4
            </Button>
          </div>
          <div className="lg:col-span-2">
            <Button variant="outline" className="w-full h-10 text-xs font-semibold" disabled={applyingBulk} onClick={() => handleBulkFill("degree", "sem_5_8", activeYearKey)}>
              Apply Sem 5–8
            </Button>
          </div>
          <div className="lg:col-span-2">
            <Button variant="outline" className="w-full h-10 text-xs font-semibold" disabled={applyingBulk} onClick={() => handleBulkFill("degree", "odd_even", activeYearKey)}>
              Odd / Even
            </Button>
          </div>
          <div className="lg:col-span-3">
            <Button variant="default" className="w-full h-10 text-xs font-semibold" disabled={applyingBulk} onClick={() => handleBulkFill("degree", "all", activeYearKey)}>
              Apply ALL (1–8)
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* SEMESTER SECTION TABLE FOR SELECTED CURRICULUM YEAR */}
      <Card>
        <CardHeader>
          <CardTitle>
            Semester Section Table — {activeYearKey} Curriculum ({semester} Semester)
          </CardTitle>
          <CardDescription>
            Every section added here will be scheduled according to <strong>{activeYearKey} Curriculum</strong> courses and labeled <strong>{activeYearKey} Curriculum</strong> in the timetable
          </CardDescription>
        </CardHeader>
        <CardContent className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="bg-iu-navy text-white">
                <th className="p-2.5">Semester</th>
                <th className="p-2.5">Curriculum</th>
                <th className="p-2.5">Courses</th>
                <th className="p-2.5">Active Sections</th>
                <th className="p-2.5">Count</th>
                <th className="p-2.5 text-right">Add / Remove Section</th>
              </tr>
            </thead>
            <tbody>
              {sortedSemKeys.map((sStr) => {
                const cnt = Number(activeYearPlan[sStr] ?? 0);
                const letters = sectionLetters(cnt);
                return (
                  <tr key={sStr} className="border-b border-slate-100 hover:bg-slate-50">
                    <td className="p-2.5 font-bold text-iu-navy">Semester {sStr}</td>
                    <td className="p-2.5">
                      <Badge variant="gold" className="text-[10px]">{activeYearKey} Curriculum</Badge>
                    </td>
                    <td className="p-2.5">{(currentSems[sStr] || []).length} courses</td>
                    <td className="p-2.5">
                      {letters.length === 0 ? (
                        <span className="text-slate-400 italic">Not offered (0)</span>
                      ) : (
                        <div className="flex flex-wrap gap-1">
                          {letters.map((lt) => (
                            <Badge key={lt} variant="default" className="text-[10px] px-2 py-0.5">
                              [{activeYearKey}] Sec {lt}
                            </Badge>
                          ))}
                        </div>
                      )}
                    </td>
                    <td className="p-2.5 font-bold text-iu-navy">{cnt}</td>
                    <td className="p-2.5 text-right whitespace-nowrap">
                      <div className="inline-flex items-center gap-1.5">
                        <Button size="sm" variant="outline" className="h-7 px-2.5 text-xs" onClick={() => handleAdjustSection(sStr, "add")}>
                          <Plus className="h-3 w-3 text-emerald-700" /> Add Section
                        </Button>
                        <Button size="sm" variant="outline" className="h-7 px-2.5 text-xs" disabled={cnt <= 0} onClick={() => handleAdjustSection(sStr, "remove")}>
                          <Minus className="h-3 w-3 text-amber-700" /> Remove 1
                        </Button>
                        <Button size="sm" variant="outline" className="h-7 px-2 text-xs text-red-600 hover:text-red-700" disabled={cnt <= 0} onClick={() => handleAdjustSection(sStr, "clear")} title="Clear to 0">
                          <Trash2 className="h-3 w-3" />
                        </Button>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </CardContent>
      </Card>

      {/* ADD COURSE FORM (SCOPED TO SELECTED CURRICULUM YEAR) */}
      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-sm flex items-center gap-1.5">
            <Plus className="h-4 w-4 text-iu-gold" /> Add Course to {activeYearKey} Curriculum
          </CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleAddCourse} className="grid grid-cols-2 md:grid-cols-7 gap-2.5 text-xs">
            <Select value={newSem} onChange={(e) => setNewSem(e.target.value)}>
              {[1, 2, 3, 4, 5, 6, 7, 8, 9, 10].map((n) => <option key={n} value={String(n)}>Semester {n}</option>)}
            </Select>
            <Input placeholder="Code (e.g. CSC301)" value={newCode} onChange={(e) => setNewCode(e.target.value)} required />
            <Input className="col-span-2" placeholder="Course Title" value={newTitle} onChange={(e) => setNewTitle(e.target.value)} required />
            <Input placeholder="Credits (3+0)" value={newCredits} onChange={(e) => setNewCredits(e.target.value)} />
            <Select value={newRoomType} onChange={(e) => setNewRoomType(e.target.value)}>
              <option value="Lecture">Lecture</option>
              <option value="Computer Lab">Computer Lab</option>
              <option value="Science/Health Lab">Science/Health Lab</option>
              <option value="Studio">Studio</option>
            </Select>
            <Button type="submit" size="sm" variant="default">Add Course</Button>
          </form>
        </CardContent>
      </Card>

      {/* SCHEME OF STUDIES FOR SELECTED CURRICULUM YEAR (WITH PER-COURSE + SEC / - SEC) */}
      <Card>
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-3">
          <div>
            <CardTitle className="flex items-center gap-2">
              <BookOpen className="h-4 w-4 text-iu-gold" />
              {activeYearKey} Curriculum Courses — Per-Course Section Controls
            </CardTitle>
            <CardDescription>
              Click <strong>Customize / Edit</strong> on any Elective, Domain, or Core course to assign a new Course Code &amp; Course Name, use <strong>+ Add Course</strong> on any semester, or adjust <strong>+ Sec / - Sec</strong> per course
            </CardDescription>
          </div>
          <div className="relative w-72">
            <Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-slate-400" />
            <Input className="pl-8" placeholder="Search course code or title..." value={courseSearch} onChange={(e) => setCourseSearch(e.target.value)} />
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          {sortedSemKeys.map((sStr) => {
            const baseSec = Number(activeYearPlan[sStr] ?? 0);
            const rawList = currentSems[sStr] || [];
            const indexedList = rawList
              .map((c: any, origIdx: number) => ({ ...c, origIdx }))
              .filter(
                (c: any) =>
                  !courseSearch.trim() ||
                  `${c.code} ${c.title} ${c.room_type}`.toLowerCase().includes(courseSearch.trim().toLowerCase())
              );
            if (courseSearch.trim() && indexedList.length === 0) return null;

            return (
              <div key={sStr} className="rounded-lg border border-slate-200 overflow-hidden">
                <div className="bg-slate-100 px-3.5 py-2 text-xs font-bold text-iu-navy flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span>Semester {sStr} — {activeYearKey} Curriculum</span>
                    <Badge variant={baseSec > 0 ? "success" : "secondary"} className="text-[10px]">
                      {baseSec} section(s) active
                    </Badge>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-slate-500 font-semibold">{indexedList.length} courses</span>
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      className="h-7 px-2.5 text-[11px] bg-white"
                      onClick={() => {
                        setNewSem(sStr);
                        setNewCode("");
                        setNewTitle("");
                        setNewCredits("3+0");
                        setNewRoomType("Lecture");
                        setNewIncludeLab(false);
                        setAddModalSem(sStr);
                      }}
                    >
                      <Plus className="h-3 w-3 text-iu-navy" /> Add Course to Sem {sStr}
                    </Button>
                  </div>
                </div>

                <div className="divide-y divide-slate-100">
                  {indexedList.map((c: any) => {
                    const ov = Number(c.sections_override || 0);
                    const effSec = ov < 0 ? 0 : ov > 0 ? ov : baseSec;
                    const isCustom = ov !== 0;

                    return (
                      <div key={`${c.code}-${c.origIdx}`} className="flex flex-wrap items-center justify-between gap-2 px-3.5 py-2.5 text-xs hover:bg-slate-50">
                        <div className="min-w-0 flex-1 pr-2">
                          <span className="font-bold text-iu-navy mr-2">{c.code}</span>
                          <span className="text-slate-800 font-medium">{c.title}</span>
                          <div className="mt-1 flex flex-wrap items-center gap-1.5">
                            <Badge variant="secondary" className="text-[10px]">{c.credits}</Badge>
                            <Badge variant={c.room_type.includes("Lab") ? "success" : c.room_type === "Studio" ? "gold" : "secondary"} className="text-[10px]">
                              {c.room_type}
                            </Badge>
                            {ov < 0 ? (
                              <Badge variant="destructive" className="text-[10px]">Skipped (0 Secs)</Badge>
                            ) : isCustom ? (
                              <Badge variant="gold" className="text-[10px]">
                                Custom: {effSec} Secs ({sectionLetters(effSec).join(", ")})
                              </Badge>
                            ) : (
                              <Badge variant="secondary" className="text-[10px]">
                                Sem Default: {effSec} {effSec > 0 ? `(${sectionLetters(effSec).join(", ")})` : ""}
                              </Badge>
                            )}
                          </div>
                        </div>

                        <div className="flex flex-wrap items-center gap-1 shrink-0">
                          <Button
                            type="button"
                            size="sm"
                            variant={isPlaceholderElective(c.title, c.code) ? "gold" : "outline"}
                            className="h-7 px-2.5 text-[11px]"
                            title="Rename course, assign custom course code, credits, or room type"
                            onClick={() =>
                              setEditTarget({
                                semStr: sStr,
                                origIdx: c.origIdx,
                                oldCode: c.code,
                                code: c.code,
                                title: c.title,
                                credits: c.credits || "3+0",
                                room_type: c.room_type || "Lecture",
                                level: c.level || "UG/MS",
                              })
                            }
                          >
                            <Pencil className="h-3 w-3" />
                            {isPlaceholderElective(c.title, c.code) ? "Set Elective / Edit" : "Edit"}
                          </Button>
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            className="h-7 px-2 text-[11px]"
                            onClick={() => handleCourseSectionOverride(sStr, c.code, c.origIdx, Math.min(15, effSec + 1))}
                          >
                            <Plus className="h-3 w-3 text-emerald-700" /> Sec
                          </Button>
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            className="h-7 px-2 text-[11px]"
                            disabled={effSec <= 0}
                            onClick={() => {
                              const nextVal = effSec - 1;
                              handleCourseSectionOverride(sStr, c.code, c.origIdx, nextVal <= 0 ? -1 : nextVal);
                            }}
                          >
                            <Minus className="h-3 w-3 text-amber-700" /> Sec
                          </Button>
                          {isCustom && (
                            <Button
                              type="button"
                              size="sm"
                              variant="outline"
                              className="h-7 px-2 text-[11px]"
                              onClick={() => handleCourseSectionOverride(sStr, c.code, c.origIdx, 0)}
                            >
                              <RotateCcw className="h-3 w-3" /> Default
                            </Button>
                          )}
                          <button
                            type="button"
                            onClick={() => handleRemoveCourse(sStr, c.code)}
                            className="text-slate-400 hover:text-red-600 p-1.5 ml-1"
                            title="Delete course from this curriculum year"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            );
          })}
        </CardContent>
      </Card>

      {/* EDIT / CUSTOMIZE ANY COURSE OR ELECTIVE DIALOG */}
      <Dialog
        open={Boolean(editTarget)}
        onClose={() => setEditTarget(null)}
        title={editTarget ? `Customize Course — Semester ${editTarget.semStr} (${activeYearKey} Curriculum)` : ""}
        description="Assign a custom Course Code, Course Name, Credits, Room Type, or Level (ideal for naming Electives, Domain Electives, Specializations & Core courses)."
      >
        {editTarget && (
          <form onSubmit={handleUpdateCourse} className="space-y-3 text-xs">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="mb-1 block font-semibold text-slate-700">New Course Code</label>
                <Input
                  value={editTarget.code}
                  onChange={(e) => setEditTarget({ ...editTarget, code: e.target.value })}
                  placeholder="e.g. CSC421"
                  required
                />
              </div>
              <div>
                <label className="mb-1 block font-semibold text-slate-700">Credit Hours</label>
                <Input
                  value={editTarget.credits}
                  onChange={(e) => setEditTarget({ ...editTarget, credits: e.target.value })}
                  placeholder="e.g. 3+0 or 2+1"
                  required
                />
              </div>
              <div className="sm:col-span-2">
                <label className="mb-1 block font-semibold text-slate-700">New Course Name / Title</label>
                <Input
                  value={editTarget.title}
                  onChange={(e) => setEditTarget({ ...editTarget, title: e.target.value })}
                  placeholder="e.g. Deep Learning & Computer Vision"
                  required
                />
              </div>
              <div>
                <label className="mb-1 block font-semibold text-slate-700">Room Type</label>
                <Select
                  value={editTarget.room_type}
                  onChange={(e) => setEditTarget({ ...editTarget, room_type: e.target.value })}
                >
                  <option value="Lecture">Lecture</option>
                  <option value="Computer Lab">Computer Lab</option>
                  <option value="Science/Health Lab">Science/Health Lab</option>
                  <option value="Studio">Studio</option>
                </Select>
              </div>
              <div>
                <label className="mb-1 block font-semibold text-slate-700">Program Level</label>
                <Select
                  value={editTarget.level}
                  onChange={(e) => setEditTarget({ ...editTarget, level: e.target.value })}
                >
                  <option value="UG/MS">UG/MS</option>
                  <option value="PhD">PhD</option>
                </Select>
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
              <Button type="button" variant="outline" size="sm" onClick={() => setEditTarget(null)}>Cancel</Button>
              <Button type="submit" variant="gold" size="sm" disabled={savingEdit}>
                {savingEdit ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5" />}
                Save Course Changes
              </Button>
            </div>
          </form>
        )}
      </Dialog>

      {/* DIRECT PER-SEMESTER ADD COURSE DIALOG */}
      <Dialog
        open={Boolean(addModalSem)}
        onClose={() => setAddModalSem(null)}
        title={addModalSem ? `Add New Course to Semester ${addModalSem} (${activeYearKey} Curriculum)` : ""}
        description={`Adds a new course directly into Semester ${addModalSem || ""} of ${selectedDegree}.`}
      >
        <form onSubmit={(e) => handleAddCourse(e, addModalSem || undefined)} className="space-y-3 text-xs">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block font-semibold text-slate-700">Course Code</label>
              <Input value={newCode} onChange={(e) => setNewCode(e.target.value)} placeholder="e.g. CSC435" required />
            </div>
            <div>
              <label className="mb-1 block font-semibold text-slate-700">Credit Hours</label>
              <Input value={newCredits} onChange={(e) => setNewCredits(e.target.value)} placeholder="e.g. 3+0" required />
            </div>
            <div className="sm:col-span-2">
              <label className="mb-1 block font-semibold text-slate-700">Course Name / Title</label>
              <Input value={newTitle} onChange={(e) => setNewTitle(e.target.value)} placeholder="e.g. Natural Language Processing" required />
            </div>
            <div>
              <label className="mb-1 block font-semibold text-slate-700">Room Type</label>
              <Select value={newRoomType} onChange={(e) => setNewRoomType(e.target.value)}>
                <option value="Lecture">Lecture</option>
                <option value="Computer Lab">Computer Lab</option>
                <option value="Science/Health Lab">Science/Health Lab</option>
                <option value="Studio">Studio</option>
              </Select>
            </div>
            <div>
              <label className="mb-1 block font-semibold text-slate-700">Level</label>
              <Select value={newLevel} onChange={(e) => setNewLevel(e.target.value)}>
                <option value="UG/MS">UG/MS</option>
                <option value="PhD">PhD</option>
              </Select>
            </div>
          </div>
          {newRoomType === "Lecture" && (
            <label className="flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 p-2.5 cursor-pointer font-medium text-slate-700">
              <input
                type="checkbox"
                checked={newIncludeLab}
                onChange={(e) => setNewIncludeLab(e.target.checked)}
                className="h-4 w-4 rounded"
              />
              Also add linked 3-Hour Lab course ({newCode ? `${newCode.toUpperCase()}L` : "CODEL"} — 0+1)
            </label>
          )}
          <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
            <Button type="button" variant="outline" size="sm" onClick={() => setAddModalSem(null)}>Cancel</Button>
            <Button type="submit" variant="gold" size="sm" disabled={savingAdd}>
              {savingAdd ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Plus className="h-3.5 w-3.5" />}
              Add Course to Semester {addModalSem}
            </Button>
          </div>
        </form>
      </Dialog>

      {/* Curriculum PDF Importer Modal — Imports directly into chosen Year Tab! */}
      <Dialog
        open={hecOpen}
        onClose={() => setHecOpen(false)}
        title="Import Official HEC Curriculum PDF into a Year Tab"
        description="Upload an official HEC curriculum booklet to populate a specific year tab (e.g. 2017, 2023, 2025, 2026) without touching other years."
        className="max-w-2xl"
      >
        <div className="space-y-4 text-xs">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div className="sm:col-span-2">
              <label className="mb-1 block font-semibold text-slate-700">Select Curriculum PDF File</label>
              <Input type="file" accept=".pdf" onChange={(e) => setHecFile(e.target.files?.[0] || null)} />
            </div>
            <div>
              <label className="mb-1 block font-semibold text-slate-700">Course Code Prefix</label>
              <Input value={hecPrefix} onChange={(e) => setHecPrefix(e.target.value)} placeholder="CS / BBA / MLT" />
            </div>
          </div>
          <Button onClick={handleParsePdf} disabled={!hecFile || hecParsing} className="w-full">
            {hecParsing ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileUp className="h-4 w-4" />}
            {hecParsing ? "Reading Scheme of Studies..." : "Extract Courses from PDF"}
          </Button>
          {hecParsed && (
            <div className="space-y-3 rounded-lg border border-emerald-200 bg-emerald-50/50 p-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="font-bold text-iu-navy">
                  Detected {hecParsed.hec_year} Curriculum ({hecParsed.semesters_found} Semesters, {hecParsed.total_courses} Courses)
                </div>
                <Badge variant="success">Ready to Import</Badge>
              </div>
              <div>
                <label className="mb-1 block font-semibold text-slate-700">
                  Save Under Curriculum Year Tab (e.g. 2017, 2023, 2025, 2026)
                </label>
                <Input value={hecTargetYear} onChange={(e) => setHecTargetYear(e.target.value)} placeholder="2026" />
              </div>
              <div className="max-h-48 overflow-y-auto rounded border border-slate-200 bg-white p-2 space-y-2">
                {Object.entries(hecParsed.semesters || {}).map(([sStr, list]: [string, any]) => (
                  <div key={sStr}>
                    <div className="font-bold text-iu-navy">Semester {sStr} ({list.length})</div>
                    <div className="text-[11px] text-slate-600">{list.map((c: any) => `${c.code} ${c.title} (${c.credits})`).join(" • ")}</div>
                  </div>
                ))}
              </div>
              <Button variant="gold" className="w-full" onClick={handleImportPdf} disabled={hecImporting}>
                {hecImporting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
                Save into {hecTargetYear} Curriculum Tab
              </Button>
            </div>
          )}
        </div>
      </Dialog>
    </div>
  );
}
