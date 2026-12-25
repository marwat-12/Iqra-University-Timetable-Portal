"use client";

import React, { useEffect, useState, useCallback, useMemo } from "react";
import {
  Loader2,
  RefreshCw,
  RotateCcw,
  Search,
  ShieldAlert,
  UserCheck,
  UserMinus,
  UserPlus,
  Users,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Alert } from "@/components/ui/alert";
import { Dialog } from "@/components/ui/dialog";

function semSortVal(s: string): number {
  const m = String(s || "").match(/\d+/);
  return m ? Number(m[0]) : 999;
}

const ALL_DEPARTMENTS = [
  "Computing",
  "Business Administration",
  "Pharmacy",
  "Nursing",
  "Allied Health Sciences",
  "Social Sciences",
  "Fashion and Design",
  "Media Studies",
];

export default function TeachersAssignmentPage() {
  const { user, isAdmin, semester } = useAuth();
  const [data, setData] = useState<any>({ generated: false, courses: [], teacher_loads: [] });
  const [loading, setLoading] = useState(true);
  const [assigning, setAssigning] = useState(false);
  const [msg, setMsg] = useState<{ type: "success" | "error" | "info"; text: string } | null>(null);

  // Full 6-way cascading filters + configurable page size (no silent truncation!)
  const [fDept, setFDept] = useState("All");
  const [fDegree, setFDegree] = useState("All");
  const [fSem, setFSem] = useState("All");
  const [fSection, setFSection] = useState("All");
  const [fTeacher, setFTeacher] = useState("All");
  const [fStatus, setFStatus] = useState<"all" | "tbd" | "assigned">("all");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState<number>(50);

  // Assign / Swap Teacher Modal
  const [swapTarget, setSwapTarget] = useState<any>(null);
  const [candidates, setCandidates] = useState<any[]>([]);
  const [candSearch, setCandSearch] = useState("");
  const [chosenTeacher, setChosenTeacher] = useState("");
  const [allowFifth, setAllowFifth] = useState(false);
  const [swapping, setSwapping] = useState(false);
  const [swapError, setSwapError] = useState("");

  // Add Visiting / Permanent Faculty Modal
  const [visOpen, setVisOpen] = useState(false);
  const [visName, setVisName] = useState("");
  const [visDept, setVisDept] = useState("Computing");
  const [visType, setVisType] = useState<"Visiting" | "Permanent">("Visiting");
  const [visEmail, setVisEmail] = useState("");
  const [addingVis, setAddingVis] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiFetch(`/api/teachers/assignments?semester=${semester}`);
      setData(res);
      if (!isAdmin && user?.department) {
        setFDept(user.department);
        setVisDept(user.department);
      }
    } catch (e: any) {
      setMsg({ type: "error", text: e.message });
    } finally {
      setLoading(false);
    }
  }, [semester, isAdmin, user?.department]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const allCourses: any[] = data.courses || [];

  const deptOptions = useMemo(
    () => Array.from(new Set(allCourses.map((c) => c.department))).filter(Boolean).sort(),
    [allCourses]
  );

  const degreeOptions = useMemo(() => {
    const sub = fDept === "All" ? allCourses : allCourses.filter((c) => c.department === fDept);
    return Array.from(new Set(sub.map((c) => c.degree))).filter(Boolean).sort();
  }, [allCourses, fDept]);

  const semOptions = useMemo(() => {
    let sub = allCourses;
    if (fDept !== "All") sub = sub.filter((c) => c.department === fDept);
    if (fDegree !== "All") sub = sub.filter((c) => c.degree === fDegree);
    return Array.from(new Set(sub.map((c) => c.semester_num)))
      .filter(Boolean)
      .sort((a, b) => semSortVal(a) - semSortVal(b));
  }, [allCourses, fDept, fDegree]);

  const sectionOptions = useMemo(() => {
    let sub = allCourses;
    if (fDept !== "All") sub = sub.filter((c) => c.department === fDept);
    if (fDegree !== "All") sub = sub.filter((c) => c.degree === fDegree);
    if (fSem !== "All") sub = sub.filter((c) => c.semester_num === fSem);
    return Array.from(new Set(sub.map((c) => c.section))).filter(Boolean).sort();
  }, [allCourses, fDept, fDegree, fSem]);

  const teacherOptions = useMemo(
    () => Array.from(new Set(allCourses.map((c) => c.teacher || "TBD"))).sort(),
    [allCourses]
  );

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return allCourses.filter((c: any) => {
      if (fDept !== "All" && c.department !== fDept) return false;
      if (fDegree !== "All" && c.degree !== fDegree) return false;
      if (fSem !== "All" && c.semester_num !== fSem) return false;
      if (fSection !== "All" && c.section !== fSection) return false;
      if (fTeacher !== "All" && (c.teacher || "TBD") !== fTeacher) return false;
      const isTbd = !c.teacher || c.teacher === "TBD";
      if (fStatus === "tbd" && !isTbd) return false;
      if (fStatus === "assigned" && isTbd) return false;
      if (q) {
        const hay = `${c.course_code} ${c.course} ${c.section} ${c.teacher} ${c.department} ${c.degree} ${c.semester_num} ${c.slots}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [allCourses, fDept, fDegree, fSem, fSection, fTeacher, fStatus, search]);

  useEffect(() => {
    setPage(1);
  }, [fDept, fDegree, fSem, fSection, fTeacher, fStatus, search, pageSize]);

  const effectiveSize = pageSize === 0 ? Math.max(1, filtered.length) : pageSize;
  const totalPages = Math.max(1, Math.ceil(filtered.length / effectiveSize));
  const pagedRows = filtered.slice((page - 1) * effectiveSize, page * effectiveSize);

  const tbdCount = filtered.filter((c) => !c.teacher || c.teacher === "TBD").length;
  const assignedCount = filtered.length - tbdCount;

  const resetFilters = () => {
    if (isAdmin) setFDept("All");
    setFDegree("All");
    setFSem("All");
    setFSection("All");
    setFTeacher("All");
    setFStatus("all");
    setSearch("");
  };

  const handleAutoAssign = async () => {
    setAssigning(true);
    setMsg(null);
    try {
      const res = await apiFetch(`/api/teachers/auto-assign?semester=${semester}`, { method: "POST" });
      setMsg({
        type: "success",
        text: `Auto-assigned ${res.stats?.assigned_now ?? 0} course(s) strictly within the Max 4 Courses/Teacher cap (${res.stats?.left_tbd ?? 0} still TBD — add Visiting Faculty if more teachers are needed).`,
      });
      await loadData();
    } catch (e: any) {
      setMsg({ type: "error", text: e.message });
    } finally {
      setAssigning(false);
    }
  };

  const openSwap = async (course: any) => {
    setSwapTarget(course);
    setCandidates([]);
    setCandSearch("");
    setChosenTeacher("");
    setAllowFifth(false);
    setSwapError("");
    try {
      const p = new URLSearchParams({
        semester,
        course_code: course.course_code,
        course_name: course.course,
        section: course.section,
        student_group: course.student_group,
        department: course.department,
      });
      const res = await apiFetch(`/api/teachers/candidates?${p.toString()}`);
      const list = res.candidates || [];
      setCandidates(list);
      const firstEligible = list.find((c: any) => !c.blocked);
      if (firstEligible) setChosenTeacher(firstEligible.name);
    } catch (e: any) {
      setSwapError(e.message);
    }
  };

  const selectedCandObj = candidates.find((c) => c.name === chosenTeacher);

  const confirmSwap = async () => {
    if (!swapTarget || !chosenTeacher) return;
    setSwapping(true);
    setSwapError("");
    try {
      const res = await apiFetch("/api/teachers/swap", {
        method: "POST",
        body: JSON.stringify({
          semester,
          course_code: swapTarget.course_code,
          course_name: swapTarget.course,
          section: swapTarget.section,
          student_group: swapTarget.student_group,
          new_teacher: chosenTeacher,
          allow_fifth_course: allowFifth,
        }),
      });
      setMsg({ type: "success", text: res.message });
      setSwapTarget(null);
      await loadData();
    } catch (e: any) {
      setSwapError(e.message);
    } finally {
      setSwapping(false);
    }
  };

  const handleUnassign = async (course: any) => {
    try {
      const res = await apiFetch("/api/teachers/unassign", {
        method: "POST",
        body: JSON.stringify({
          semester,
          course_code: course.course_code,
          course_name: course.course,
          section: course.section,
          student_group: course.student_group,
          new_teacher: "TBD",
        }),
      });
      setMsg({ type: "info", text: res.message });
      await loadData();
    } catch (e: any) {
      setMsg({ type: "error", text: e.message });
    }
  };

  const handleAddVisiting = async (e: React.FormEvent) => {
    e.preventDefault();
    setAddingVis(true);
    try {
      const res = await apiFetch("/api/teachers/visiting", {
        method: "POST",
        body: JSON.stringify({
          department: isAdmin ? visDept : user?.department || "Computing",
          teacher_name: visName.trim(),
          faculty_type: visType,
          email: visEmail.trim(),
        }),
      });
      setVisOpen(false);
      setVisName("");
      setVisEmail("");
      setMsg({ type: "success", text: res.message });
    } catch (e: any) {
      setMsg({ type: "error", text: e.message });
    } finally {
      setAddingVis(false);
    }
  };

  const filteredCandidates = candidates.filter(
    (c) =>
      !candSearch.trim() ||
      `${c.name} ${c.department} ${c.faculty_type}`
        .toLowerCase()
        .includes(candSearch.trim().toLowerCase())
  );

  return (
    <div className="space-y-5">
      <PageHeader
        title={`Teacher Assignment — ${semester} Semester`}
        subtitle="Maximum 4 courses per teacher (Admin may override up to 5) • Add Visiting Faculty anytime • Zero-clash verification"
        backHref="/dashboard"
        actions={
          <>
            <Button variant="gold" size="sm" onClick={() => setVisOpen(true)}>
              <UserPlus className="h-3.5 w-3.5" /> Add Visiting Faculty
            </Button>
            {data.generated && isAdmin && (
              <Button variant="outline" size="sm" onClick={handleAutoAssign} disabled={assigning}>
                {assigning ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RefreshCw className="h-3.5 w-3.5" />}
                Auto-Fill (Max 4/Teacher)
              </Button>
            )}
          </>
        }
      />

      {msg && <Alert variant={msg.type}>{msg.text}</Alert>}

      {loading ? (
        <div className="flex items-center justify-center py-12 text-xs text-slate-500">
          <Loader2 className="h-4 w-4 animate-spin mr-2" /> Loading teacher assignments...
        </div>
      ) : !data.generated ? (
        <Card className="border-dashed border-slate-300">
          <CardContent className="py-12 text-center space-y-2">
            <Users className="mx-auto h-8 w-8 text-slate-300" />
            <h3 className="text-base font-semibold text-iu-navy">No Timetable Generated for {semester} Yet</h3>
            <p className="text-xs text-slate-500 max-w-md mx-auto">
              Once the Registrar generates the {semester} timetable, every course section will appear here as <strong>TBD</strong> ready for faculty allocation (up to 4 courses per teacher).
            </p>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-4">
          {/* Complete 6-Way Cascading Filter Bar */}
          <Card>
            <CardContent className="pt-4 space-y-3">
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                <div>
                  <label className="mb-1 block text-[11px] font-semibold text-slate-600">Department</label>
                  <Select
                    value={fDept}
                    disabled={!isAdmin}
                    onChange={(e) => {
                      setFDept(e.target.value);
                      setFDegree("All");
                      setFSem("All");
                      setFSection("All");
                    }}
                  >
                    {isAdmin && <option value="All">All Departments ({deptOptions.length})</option>}
                    {deptOptions.map((d) => <option key={d} value={d}>{d}</option>)}
                  </Select>
                </div>

                <div>
                  <label className="mb-1 block text-[11px] font-semibold text-slate-600">Degree Program</label>
                  <Select
                    value={fDegree}
                    onChange={(e) => {
                      setFDegree(e.target.value);
                      setFSem("All");
                      setFSection("All");
                    }}
                  >
                    <option value="All">All Degrees ({degreeOptions.length})</option>
                    {degreeOptions.map((d) => <option key={d} value={d}>{d}</option>)}
                  </Select>
                </div>

                <div>
                  <label className="mb-1 block text-[11px] font-semibold text-slate-600">Semester</label>
                  <Select
                    value={fSem}
                    onChange={(e) => {
                      setFSem(e.target.value);
                      setFSection("All");
                    }}
                  >
                    <option value="All">All Semesters ({semOptions.length})</option>
                    {semOptions.map((s) => <option key={s} value={s}>{s}</option>)}
                  </Select>
                </div>

                <div>
                  <label className="mb-1 block text-[11px] font-semibold text-slate-600">Section</label>
                  <Select value={fSection} onChange={(e) => setFSection(e.target.value)}>
                    <option value="All">All Sections ({sectionOptions.length})</option>
                    {sectionOptions.map((s) => <option key={s} value={s}>{s}</option>)}
                  </Select>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-12 gap-3 items-end">
                <div className="lg:col-span-3">
                  <label className="mb-1 block text-[11px] font-semibold text-slate-600">Assigned Teacher</label>
                  <Select value={fTeacher} onChange={(e) => setFTeacher(e.target.value)}>
                    <option value="All">All Teachers</option>
                    {teacherOptions.map((t) => <option key={t} value={t}>{t}</option>)}
                  </Select>
                </div>

                <div className="lg:col-span-2">
                  <label className="mb-1 block text-[11px] font-semibold text-slate-600">Status</label>
                  <Select value={fStatus} onChange={(e) => setFStatus(e.target.value as any)}>
                    <option value="all">All Statuses</option>
                    <option value="tbd">TBD Only</option>
                    <option value="assigned">Assigned Only</option>
                  </Select>
                </div>

                <div className="lg:col-span-5">
                  <label className="mb-1 block text-[11px] font-semibold text-slate-600">Search Course, Code, Room or Teacher</label>
                  <div className="relative">
                    <Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-slate-400" />
                    <Input
                      className="pl-8"
                      placeholder="e.g. CSC111, Data Structures, LR12, Dr. Ali..."
                      value={search}
                      onChange={(e) => setSearch(e.target.value)}
                    />
                  </div>
                </div>

                <div className="lg:col-span-2">
                  <Button variant="outline" size="sm" className="w-full h-9" onClick={resetFilters}>
                    <RotateCcw className="h-3.5 w-3.5" /> Reset
                  </Button>
                </div>
              </div>
            </CardContent>
          </Card>

          <div className="grid grid-cols-1 xl:grid-cols-4 gap-5">
            <Card className="xl:col-span-3">
              <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2 pb-3">
                <div>
                  <CardTitle>
                    Course-to-Faculty Mapping ({filtered.length} matching of {allCourses.length})
                  </CardTitle>
                  <CardDescription className="mt-1 flex flex-wrap gap-2">
                    <Badge variant="gold">TBD: {tbdCount}</Badge>
                    <Badge variant="success">Assigned: {assignedCount}</Badge>
                    <Badge variant="secondary">Policy: Max 4 Courses / Teacher</Badge>
                  </CardDescription>
                </div>
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  <Select
                    value={String(pageSize)}
                    onChange={(e) => setPageSize(Number(e.target.value))}
                    className="h-8 w-28 text-xs"
                  >
                    <option value="50">50 / page</option>
                    <option value="100">100 / page</option>
                    <option value="0">Show All</option>
                  </Select>
                  {totalPages > 1 && (
                    <>
                      <Button size="sm" variant="outline" className="h-8 px-2.5" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>Prev</Button>
                      <span className="font-semibold text-iu-navy">Page {page} / {totalPages}</span>
                      <Button size="sm" variant="outline" className="h-8 px-2.5" disabled={page >= totalPages} onClick={() => setPage((p) => p + 1)}>Next</Button>
                    </>
                  )}
                </div>
              </CardHeader>
              <CardContent className="overflow-x-auto">
                <table className="w-full text-left text-xs border-collapse">
                  <thead>
                    <tr className="bg-iu-navy text-white">
                      <th className="p-2.5">#</th>
                      <th className="p-2.5">Course &amp; Degree</th>
                      <th className="p-2.5">Section</th>
                      <th className="p-2.5">Weekly Slots</th>
                      <th className="p-2.5">Teacher &amp; Load</th>
                      <th className="p-2.5 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {pagedRows.length === 0 ? (
                      <tr>
                        <td colSpan={6} className="p-6 text-center text-slate-400">
                          No courses match your current filters.
                        </td>
                      </tr>
                    ) : (
                      pagedRows.map((c: any, idx: number) => {
                        const isTbd = !c.teacher || c.teacher === "TBD";
                        const rowNum = (page - 1) * effectiveSize + idx + 1;
                        return (
                          <tr key={`${c.course_code}-${c.section}-${idx}`} className="border-b border-slate-100 hover:bg-slate-50">
                            <td className="p-2.5 text-slate-400 font-medium">{rowNum}</td>
                            <td className="p-2.5">
                              <div className="font-semibold text-iu-navy">{c.course}</div>
                              <div className="text-[11px] text-slate-500">
                                {c.department} • {c.degree} ({c.semester_num}) {c.curriculum_year ? `• ${c.curriculum_year}` : ""}
                              </div>
                            </td>
                            <td className="p-2.5 font-medium whitespace-nowrap">{c.section}</td>
                            <td className="p-2.5 text-slate-600">{c.slots}</td>
                            <td className="p-2.5">
                              <div className="flex flex-wrap items-center gap-1">
                                <Badge variant={isTbd ? "gold" : "success"}>{c.teacher || "TBD"}</Badge>
                                {!isTbd && (
                                  <Badge variant={c.teacher_total_courses >= 5 ? "destructive" : c.teacher_total_courses >= 4 ? "gold" : "secondary"} className="text-[10px]">
                                    {c.teacher_total_courses}/4
                                  </Badge>
                                )}
                                {!isTbd && c.faculty_type === "Visiting" && (
                                  <Badge variant="purple" className="text-[10px]">Visiting</Badge>
                                )}
                              </div>
                            </td>
                            <td className="p-2.5 text-right whitespace-nowrap space-x-1">
                              <Button size="sm" variant={isTbd ? "default" : "outline"} className="h-7 px-2.5 text-xs" onClick={() => openSwap(c)}>
                                {isTbd ? "Assign" : "Swap"}
                              </Button>
                              {!isTbd && (
                                <Button
                                  size="sm"
                                  variant="outline"
                                  className="h-7 px-2 text-xs text-red-600 hover:text-red-700"
                                  title="Remove teacher (set TBD)"
                                  onClick={() => handleUnassign(c)}
                                >
                                  <UserMinus className="h-3 w-3" />
                                </Button>
                              )}
                            </td>
                          </tr>
                        );
                      })
                    )}
                  </tbody>
                </table>
              </CardContent>
            </Card>

            <Card className="xl:col-span-1">
              <CardHeader>
                <CardTitle>Faculty Load Tracker</CardTitle>
                <CardDescription>Max 4 courses/teacher • Click to filter</CardDescription>
              </CardHeader>
              <CardContent className="max-h-[580px] overflow-y-auto space-y-2">
                {(data.teacher_loads || []).map((tl: any) => (
                  <button
                    key={tl.teacher}
                    type="button"
                    onClick={() => setFTeacher(fTeacher === tl.teacher ? "All" : tl.teacher)}
                    className={`w-full flex items-center justify-between rounded-lg border px-3 py-2 text-xs transition-colors ${
                      fTeacher === tl.teacher
                        ? "border-iu-navy bg-iu-navy text-white"
                        : "border-slate-200 bg-white hover:bg-slate-50 text-slate-800"
                    }`}
                  >
                    <div className="min-w-0 text-left pr-2">
                      <div className="font-semibold truncate">{tl.teacher}</div>
                      {tl.faculty_type === "Visiting" && (
                        <div className="text-[10px] opacity-75">Visiting Faculty</div>
                      )}
                    </div>
                    <Badge
                      variant={
                        tl.teacher === "TBD"
                          ? "gold"
                          : tl.courses_count >= 5
                          ? "destructive"
                          : tl.courses_count >= 4
                          ? "gold"
                          : "secondary"
                      }
                      className="shrink-0"
                    >
                      {tl.teacher === "TBD" ? `${tl.courses_count} TBD` : `${tl.courses_count}/4 crs`}
                    </Badge>
                  </button>
                ))}
              </CardContent>
            </Card>
          </div>
        </div>
      )}

      {/* Assign / Swap Teacher Dialog with Max-4 Cap & Admin 5th-Course Override */}
      <Dialog
        open={Boolean(swapTarget)}
        onClose={() => setSwapTarget(null)}
        title="Clash-Free Teacher Allocation"
        description={swapTarget ? `${swapTarget.course} (${swapTarget.section}) — ${swapTarget.slots}` : ""}
      >
        <div className="space-y-3.5 text-xs">
          {swapError && <Alert variant="error" className="text-xs">{swapError}</Alert>}

          <div>
            <label className="mb-1 block font-semibold text-slate-700">Search Available (0-Clash) Faculty</label>
            <Input
              placeholder="Type faculty name or 'Visiting'..."
              value={candSearch}
              onChange={(e) => setCandSearch(e.target.value)}
            />
          </div>

          <div className="max-h-56 overflow-y-auto rounded-lg border border-slate-200 divide-y divide-slate-100">
            {filteredCandidates.length === 0 ? (
              <div className="p-4 text-center text-slate-400">
                No clash-free faculty match. Click <strong>Add Visiting Faculty</strong> to add a new instructor.
              </div>
            ) : (
              filteredCandidates.slice(0, 80).map((c) => {
                const isSel = chosenTeacher === c.name;
                return (
                  <button
                    key={c.name}
                    type="button"
                    disabled={c.blocked}
                    onClick={() => {
                      setChosenTeacher(c.name);
                      setAllowFifth(false);
                      setSwapError("");
                    }}
                    className={`w-full flex items-center justify-between px-3 py-2 text-left transition-colors ${
                      c.blocked
                        ? "bg-slate-50 text-slate-400 cursor-not-allowed"
                        : isSel
                        ? "bg-iu-navy text-white"
                        : "bg-white hover:bg-slate-50 text-slate-800"
                    }`}
                  >
                    <div className="min-w-0 pr-2">
                      <div className="font-semibold truncate">{c.name}</div>
                      <div className={`text-[10px] ${isSel ? "text-amber-200" : "text-slate-500"}`}>
                        {c.department} • {c.faculty_type}
                      </div>
                    </div>
                    <div className="flex items-center gap-1.5 shrink-0">
                      <Badge
                        variant={
                          c.blocked
                            ? "destructive"
                            : c.requires_admin_override
                            ? "gold"
                            : "success"
                        }
                        className="text-[10px]"
                      >
                        {c.current_courses}/4 {c.blocked ? "(Full)" : c.requires_admin_override ? "(4/4)" : ""}
                      </Badge>
                    </div>
                  </button>
                );
              })
            )}
          </div>

          {/* Admin 5th-Course Explicit Override */}
          {selectedCandObj?.requires_admin_override && isAdmin && (
            <div className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-amber-950 space-y-2">
              <div className="flex items-center gap-1.5 font-bold">
                <ShieldAlert className="h-4 w-4 text-amber-700" />
                Max 4 Course Cap Reached — Admin Override Required
              </div>
              <label className="flex items-center gap-2 cursor-pointer font-medium">
                <input
                  type="checkbox"
                  checked={allowFifth}
                  onChange={(e) => setAllowFifth(e.target.checked)}
                  className="h-4 w-4 rounded"
                />
                Approve Admin Override: Assign 5th course to {selectedCandObj.name}
              </label>
            </div>
          )}

          <div className="flex items-center justify-between gap-2 pt-2 border-t border-slate-100">
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => {
                setSwapTarget(null);
                setVisOpen(true);
              }}
            >
              <UserPlus className="h-3.5 w-3.5" /> Add Visiting Faculty
            </Button>
            <div className="flex gap-2">
              <Button variant="outline" size="sm" onClick={() => setSwapTarget(null)}>Cancel</Button>
              <Button
                variant="gold"
                size="sm"
                onClick={confirmSwap}
                disabled={
                  swapping ||
                  !chosenTeacher ||
                  Boolean(selectedCandObj?.blocked) ||
                  Boolean(selectedCandObj?.requires_admin_override && !allowFifth)
                }
              >
                <UserCheck className="h-3.5 w-3.5" /> Confirm Assignment
              </Button>
            </div>
          </div>
        </div>
      </Dialog>

      {/* Add Visiting / Permanent Faculty Modal */}
      <Dialog
        open={visOpen}
        onClose={() => setVisOpen(false)}
        title="Add Visiting or Permanent Faculty"
        description="Newly added Visiting Faculty become immediately available for course assignment."
      >
        <form onSubmit={handleAddVisiting} className="space-y-3 text-xs">
          <div>
            <label className="mb-1 block font-semibold text-slate-700">Full Name</label>
            <Input placeholder="e.g. Mr. Kamran Ahmed (Visiting)" value={visName} onChange={(e) => setVisName(e.target.value)} required />
          </div>
          <div className="grid grid-cols-2 gap-2.5">
            <div>
              <label className="mb-1 block font-semibold text-slate-700">Faculty Type</label>
              <Select value={visType} onChange={(e) => setVisType(e.target.value as any)}>
                <option value="Visiting">Visiting Faculty</option>
                <option value="Permanent">Permanent Faculty</option>
              </Select>
            </div>
            <div>
              <label className="mb-1 block font-semibold text-slate-700">Department</label>
              <Select value={visDept} onChange={(e) => setVisDept(e.target.value)} disabled={!isAdmin}>
                {ALL_DEPARTMENTS.map((d) => <option key={d} value={d}>{d}</option>)}
              </Select>
            </div>
          </div>
          <div>
            <label className="mb-1 block font-semibold text-slate-700">Email (Optional)</label>
            <Input type="email" placeholder="faculty@iqraisb.edu.pk" value={visEmail} onChange={(e) => setVisEmail(e.target.value)} />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" size="sm" onClick={() => setVisOpen(false)}>Cancel</Button>
            <Button type="submit" variant="gold" size="sm" disabled={addingVis}>
              {addingVis ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <UserPlus className="h-3.5 w-3.5" />}
              Save Faculty Member
            </Button>
          </div>
        </form>
      </Dialog>
    </div>
  );
}
