"use client";

import React, { useEffect, useState, useCallback } from "react";
import Link from "next/link";
import {
  ArrowLeft,
  ArrowRight,
  CalendarDays,
  ChevronDown,
  ChevronRight,
  Download,
  FolderArchive,
  Loader2,
  Plus,
  Search,
  ShieldCheck,
  Table2,
  Trash2,
} from "lucide-react";
import { apiFetch, CalendarEventItem, downloadAuthFile, ScheduleRecord } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { TimetableCalendar } from "@/components/calendar/TimetableCalendar";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Alert } from "@/components/ui/alert";
import { Dialog } from "@/components/ui/dialog";
import { cn } from "@/lib/utils";

type StudioTab = "generate" | "grid" | "reschedule" | "exports" | "publish";

export default function TimetableStudioPage() {
  const { user, isAdmin, semester } = useAuth();
  const [subTab, setSubTab] = useState<StudioTab>(isAdmin ? "generate" : "grid");
  const [policyOpen, setPolicyOpen] = useState(false);

  const [scope, setScope] = useState("All");
  const [departmentsList, setDepartmentsList] = useState<string[]>([]);
  const [pendingDepts, setPendingDepts] = useState<string[]>([]);
  const [deptMatrix, setDeptMatrix] = useState<any[]>([]);
  const [capacityData, setCapacityData] = useState<any>(null);
  const [calCfg, setCalCfg] = useState<any>(null);
  const [generating, setGenerating] = useState(false);
  const [msg, setMsg] = useState<{ type: "success" | "error" | "info"; text: string } | null>(null);

  const [ttData, setTtData] = useState<{
    generated: boolean;
    meta?: any;
    week_monday?: string;
    total_all?: number;
    total_filtered?: number;
    filters?: any;
    records: ScheduleRecord[];
    events: CalendarEventItem[];
  }>({ generated: false, records: [], events: [] });

  const [viewMode, setViewMode] = useState<"calendar" | "table">("calendar");
  const [fDept, setFDept] = useState("All");
  const [fDegree, setFDegree] = useState("All");
  const [fSem, setFSem] = useState("All");
  const [fCurr, setFCurr] = useState("All");
  const [fSearch, setFSearch] = useState("");
  const [tblPage, setTblPage] = useState(1);
  const [tblPageSize, setTblPageSize] = useState<number>(50);

  // Reschedule modal
  const [moveTarget, setMoveTarget] = useState<ScheduleRecord | null>(null);
  const [freeMoves, setFreeMoves] = useState<any[]>([]);
  const [loadingMoves, setLoadingMoves] = useState(false);
  const [moving, setMoving] = useState(false);

  // Add Section / Class modal
  const [addOpen, setAddOpen] = useState(false);
  const [addDept, setAddDept] = useState("Computing");
  const [addDegree, setAddDegree] = useState("Bachelor of Science in Computer Science");
  const [addSemNum, setAddSemNum] = useState("Semester 1");
  const [addCode, setAddCode] = useState("");
  const [addTitle, setAddTitle] = useState("");
  const [addSec, setAddSec] = useState("");
  const [addRoomType, setAddRoomType] = useState("Lecture");
  const [addLevel, setAddLevel] = useState("UG/MS");
  const [adding, setAdding] = useState(false);

  // Publish state
  const [pubState, setPubState] = useState<any>(null);

  const loadMetaAndPending = useCallback(async () => {
    try {
      const [sumRes, calRes] = await Promise.all([
        apiFetch(`/api/admin/dashboard-summary?semester=${semester}`),
        apiFetch(`/api/campus/calendar?semester=${semester}`),
      ]);
      const depts = (sumRes.department_matrix || []).map((m: any) => m.department);
      setDepartmentsList(depts);
      setPendingDepts(sumRes.pending_departments || []);
      setDeptMatrix(sumRes.department_matrix || []);
      setCalCfg(calRes.config || null);
      if (!isAdmin && user?.department) {
        setScope(user.department);
        setFDept(user.department);
        setAddDept(user.department);
      }
      if (isAdmin) {
        apiFetch("/api/admin/publish/state").then(setPubState).catch(() => {});
      }
    } catch {}
  }, [semester, isAdmin, user?.department]);

  const loadActive = useCallback(async () => {
    try {
      const p = new URLSearchParams({ semester });
      if (fDept !== "All") p.set("department", fDept);
      if (fDegree !== "All") p.set("degree", fDegree);
      if (fSem !== "All") p.set("semester_num", fSem);
      if (fCurr !== "All") p.set("curriculum_year", fCurr);
      if (fSearch.trim()) p.set("search", fSearch.trim());
      setTtData(await apiFetch(`/api/timetable/active?${p.toString()}`));
    } catch (e: any) {
      setMsg({ type: "error", text: e.message });
    }
  }, [semester, fDept, fDegree, fSem, fCurr, fSearch]);

  useEffect(() => {
    loadMetaAndPending();
    loadActive();
  }, [loadMetaAndPending, loadActive]);

  useEffect(() => {
    const s = isAdmin ? scope : user?.department || "Computing";
    apiFetch(`/api/timetable/capacity-check?semester=${semester}&scope=${encodeURIComponent(s)}`)
      .then(setCapacityData)
      .catch(() => {});
  }, [semester, scope, isAdmin, user?.department, deptMatrix.length]);

  const handleConfirmPending = async () => {
    try {
      const res = await apiFetch(`/api/curriculum/confirm-pending?semester=${semester}`, { method: "POST" });
      setMsg({ type: "success", text: res.message });
      await loadMetaAndPending();
    } catch (e: any) {
      setMsg({ type: "error", text: e.message });
    }
  };

  const handleGenerate = async (autoTeachers = false) => {
    setGenerating(true);
    setMsg(null);
    try {
      const res = await apiFetch("/api/timetable/generate", {
        method: "POST",
        body: JSON.stringify({
          semester,
          scope: isAdmin ? scope : user?.department || "Computing",
          algorithm: "auto",
          hc_iter: 1200,
          seed: 42,
          auto_assign_teachers: autoTeachers,
        }),
      });
      setMsg({
        type: "success",
        text: `Scheduled ${res.stats?.scheduled ?? res.total_classes} / ${res.stats?.total ?? res.total_classes} classes for ${semester} (Unscheduled: ${res.stats?.unscheduled ?? 0}, Clashes: ${res.stats?.verified_clashes ?? 0}).${
          res.stats?.overflow_rooms_added && Object.keys(res.stats.overflow_rooms_added).length > 0
            ? " Overflow halls provisioned so 100% of Semesters 1–8 fit cleanly."
            : ""
        }`,
      });
      await loadActive();
      await loadMetaAndPending();
    } catch (e: any) {
      setMsg({ type: "error", text: e.message });
    } finally {
      setGenerating(false);
    }
  };

  const handleClear = async () => {
    try {
      const res = await apiFetch(`/api/timetable/active?semester=${semester}`, { method: "DELETE" });
      setMsg({ type: "info", text: res.message });
      await loadActive();
    } catch (e: any) {
      setMsg({ type: "error", text: e.message });
    }
  };

  const handleVerify = async () => {
    try {
      const res = await apiFetch(`/api/timetable/verify?semester=${semester}`, { method: "POST" });
      setMsg({
        type: res.passed ? "success" : "error",
        text: res.passed
          ? `Independent Audit PASSED (${res.checked_classes ?? 0} classes checked): 0 room clashes, 0 student-group clashes, 0 teacher clashes, 0 policy violations.`
          : `Audit detected ${res.clashes} issue(s) — Room: ${res.room_clashes ?? 0}, Cohort: ${res.group_clashes ?? 0}, Teacher: ${res.teacher_clashes ?? 0}, Policy: ${res.policy_violations ?? 0}.`,
      });
    } catch (e: any) {
      setMsg({ type: "error", text: e.message });
    }
  };

  const openReschedule = async (rec: ScheduleRecord) => {
    setMoveTarget(rec);
    setLoadingMoves(true);
    setFreeMoves([]);
    try {
      const res = await apiFetch(`/api/timetable/free-moves?semester=${semester}&session_index=${rec.index}`);
      setFreeMoves(res.moves || []);
    } catch (e: any) {
      setMsg({ type: "error", text: e.message });
    } finally {
      setLoadingMoves(false);
    }
  };

  const applyMove = async (mv: any) => {
    if (!moveTarget) return;
    setMoving(true);
    try {
      const res = await apiFetch("/api/timetable/move", {
        method: "POST",
        body: JSON.stringify({
          semester,
          session_index: moveTarget.index,
          new_day: mv.day_idx,
          new_start_block: mv.start_block,
          new_room: mv.room,
        }),
      });
      setMsg({ type: "success", text: res.message });
      setMoveTarget(null);
      await loadActive();
    } catch (e: any) {
      setMsg({ type: "error", text: e.message });
    } finally {
      setMoving(false);
    }
  };

  const handleRemoveRow = async (idx: number) => {
    try {
      const res = await apiFetch(`/api/timetable/session/${idx}?semester=${semester}`, { method: "DELETE" });
      setMsg({ type: "info", text: res.message });
      await loadActive();
    } catch (e: any) {
      setMsg({ type: "error", text: e.message });
    }
  };

  const handleRemoveSection = async (sec: string, dept: string) => {
    try {
      const res = await apiFetch(
        `/api/timetable/section?semester=${semester}&section=${encodeURIComponent(sec)}&department=${encodeURIComponent(dept)}`,
        { method: "DELETE" }
      );
      setMsg({ type: "info", text: res.message });
      await loadActive();
    } catch (e: any) {
      setMsg({ type: "error", text: e.message });
    }
  };

  const handleAddSession = async (e: React.FormEvent) => {
    e.preventDefault();
    setAdding(true);
    try {
      const res = await apiFetch("/api/timetable/session/add", {
        method: "POST",
        body: JSON.stringify({
          semester,
          department: addDept,
          degree: addDegree,
          semester_num: addSemNum,
          course_code: addCode,
          course_title: addTitle,
          section: addSec,
          room_type: addRoomType,
          level: addLevel,
          teacher: "TBD",
        }),
      });
      setAddOpen(false);
      setAddCode("");
      setAddTitle("");
      setAddSec("");
      setMsg({ type: "success", text: res.message });
      await loadActive();
    } catch (e: any) {
      setMsg({ type: "error", text: e.message });
    } finally {
      setAdding(false);
    }
  };

  const effScope = isAdmin ? scope : user?.department || "Computing";
  const activeSectionsForScope =
    effScope === "All"
      ? deptMatrix.reduce((acc, m) => acc + Number(m.active_sections || 0), 0)
      : Number(deptMatrix.find((m) => m.department === effScope)?.active_sections || 0);

  const subTabs: { id: StudioTab; label: string; adminOnly?: boolean }[] = [
    { id: "generate", label: "Generate Timetable", adminOnly: true },
    { id: "grid", label: "View & Weekly Grid" },
    { id: "reschedule", label: "Reschedule Classes", adminOnly: true },
    { id: "exports", label: "Excel Exports" },
    { id: "publish", label: "Publish Center", adminOnly: true },
  ];

  useEffect(() => {
    if (!isAdmin && (subTab === "generate" || subTab === "reschedule" || subTab === "publish")) {
      setSubTab("grid");
    }
  }, [isAdmin, subTab]);

  useEffect(() => {
    setTblPage(1);
  }, [fDept, fDegree, fSem, fSearch, tblPageSize]);

  const effTblSize = tblPageSize === 0 ? Math.max(1, ttData.records.length) : tblPageSize;
  const tblTotalPages = Math.max(1, Math.ceil(ttData.records.length / effTblSize));
  const pagedTimetableRows = ttData.records.slice((tblPage - 1) * effTblSize, tblPage * effTblSize);

  const termPub = pubState?.state?.terms?.[semester] || {};

  return (
    <div className="space-y-5">
      <PageHeader
        title={`Timetable Studio — ${semester} Semester`}
        subtitle="Generate clash-free timetables, inspect focused weekly grids, reschedule slots, and export Excel workbooks"
        backHref="/dashboard"
      />

      {/* Horizontal 5-Tab Sub-Nav Bar (Exact v17 Studio Layout!) */}
      <div className={`grid gap-2 ${isAdmin ? "grid-cols-2 sm:grid-cols-5" : "grid-cols-2"}`}>
        {subTabs
          .filter((t) => !t.adminOnly || isAdmin)
          .map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => setSubTab(t.id)}
              className={cn(
                "rounded-lg border px-3 py-2.5 text-xs font-semibold transition-all text-center",
                subTab === t.id
                  ? "border-iu-navy bg-iu-navy text-white shadow-sm"
                  : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
              )}
            >
              {t.label}
            </button>
          ))}
      </div>

      {msg && <Alert variant={msg.type}>{msg.text}</Alert>}

      {/* TAB 1: GENERATE TIMETABLE (Exact v17 screenshot `image_d2973b.jpg`!) */}
      {subTab === "generate" && isAdmin && (
        <div className="space-y-4">
          <div className="rounded-xl border border-slate-200 bg-white shadow-sm overflow-hidden">
            <button
              type="button"
              onClick={() => setPolicyOpen((v) => !v)}
              className="flex w-full items-center gap-2 px-4 py-3 text-xs font-semibold text-iu-navy hover:bg-slate-50"
            >
              {policyOpen ? <ChevronDown className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}
              Term Start Date &amp; PhD Policy
            </button>
            {policyOpen && calCfg && (
              <div className="border-t border-slate-200 p-4 grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
                <div className="rounded-lg bg-slate-50 p-3 border border-slate-200">
                  <div className="text-slate-500">Teaching Commences</div>
                  <div className="font-bold text-iu-navy mt-0.5">{calCfg.old_students_start}</div>
                </div>
                <div className="rounded-lg bg-slate-50 p-3 border border-slate-200">
                  <div className="text-slate-500">Midterm / Final Window</div>
                  <div className="font-bold text-iu-navy mt-0.5">{calCfg.mid_start} • {calCfg.final_start}</div>
                </div>
                <div className="rounded-lg bg-slate-50 p-3 border border-slate-200">
                  <div className="text-slate-500">PhD Classes Timing</div>
                  <div className="font-bold text-iu-navy mt-0.5">{calCfg.phd_timing || "06:00 PM - 09:00 PM"}</div>
                </div>
              </div>
            )}
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-semibold text-slate-600">Scheduling Scope</label>
            <Select value={scope} onChange={(e) => setScope(e.target.value)} disabled={!isAdmin} className="h-10">
              {isAdmin && <option value="All">Whole University (All 8 Departments)</option>}
              {departmentsList.map((d) => <option key={d} value={d}>{d}</option>)}
            </Select>
          </div>

          {pendingDepts.length > 0 && (
            <div className="space-y-2.5">
              <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900">
                <strong>Pending Confirmations ({pendingDepts.length}):</strong> {pendingDepts.join(", ")}
              </div>
              {isAdmin && (
                <Button variant="outline" size="sm" onClick={handleConfirmPending}>
                  Confirm Pending Departments with Current Plan
                </Button>
              )}
            </div>
          )}

          {activeSectionsForScope === 0 ? (
            <div className="rounded-xl border border-red-200 bg-red-50 p-4 flex flex-wrap items-center justify-between gap-3">
              <div className="text-xs text-red-900">
                <strong>0 Sections Created for {semester} ({effScope}):</strong> Timetable cannot be generated until you create sections in <strong>Departments &amp; Degrees</strong> (for Semesters 1–8).
              </div>
              <Link href="/dashboard/departments">
                <Button variant="gold" size="sm">Open Departments &amp; Add Sections</Button>
              </Link>
            </div>
          ) : (
            <div className="space-y-2.5">
              <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs text-emerald-900">
                Ready to schedule <strong>{activeSectionsForScope} active section(s)</strong> ({capacityData?.total_sessions ?? "..."} weekly sessions) for <strong>{semester} ({effScope})</strong>. All teachers will remain <strong>TBD</strong> until assigned manually in the Teachers tab.
              </div>
              {capacityData?.breakdown && (
                <div className={`rounded-lg border p-3.5 text-xs space-y-2 ${capacityData.exceeds_physical_capacity ? "border-amber-300 bg-amber-50 text-amber-950" : "border-slate-200 bg-white text-slate-700"}`}>
                  <div className="font-bold text-iu-navy">
                    {capacityData.exceeds_physical_capacity
                      ? "Real Campus Room Capacity Exceeded (No Extra/Fake Rooms Will Be Created)"
                      : "Real H-9 Campus Room Capacity Check (All Demand Fits Inside Existing Physical Rooms)"}
                  </div>
                  {capacityData.exceeds_physical_capacity && (
                    <p>
                      The scheduler strictly uses your real physical campus rooms &amp; labs only. Current section counts need more weekly slots than available physical rooms — reduce section counts in <strong>Departments</strong> or add real rooms under <strong>Campus → Rooms &amp; Labs</strong> to fit 100% of classes.
                    </p>
                  )}
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                    {(capacityData.breakdown || []).map((b: any) => (
                      <div key={b.room_type} className={`rounded border px-2.5 py-1.5 ${b.overflow ? "border-red-300 bg-red-50 text-red-900" : "border-slate-200 bg-slate-50 text-slate-700"}`}>
                        <div className="font-bold">{b.room_type} ({b.physical_rooms} real)</div>
                        <div>Needed: <strong>{b.needed_slots}</strong> / Max: {b.max_weekly_slots} slots</div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}

          <div className="grid grid-cols-1 md:grid-cols-12 gap-3">
            <div className="md:col-span-8">
              <Button className="w-full h-11 text-xs font-semibold" disabled={generating || activeSectionsForScope === 0} onClick={() => handleGenerate(false)}>
                {generating && <Loader2 className="h-4 w-4 animate-spin" />}
                {generating ? "Generating Clash-Free Timetable..." : "Generate Clash-Free Timetable (Teachers = TBD)"}
              </Button>
            </div>
            <div className="md:col-span-4">
              <Button variant="outline" className="w-full h-11 text-xs font-semibold" disabled={!ttData.generated || !isAdmin} onClick={handleClear}>
                Clear Active Schedule
              </Button>
            </div>
          </div>

          {/* Persistent Schedule Completeness & Unscheduled Diagnostics Panel */}
          {ttData.generated && ttData.meta?.stats && (
            <Card className={ttData.meta.stats.unscheduled > 0 ? "border-amber-300 bg-amber-50/40" : "border-emerald-200 bg-emerald-50/30"}>
              <CardHeader className="pb-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <CardTitle className="text-sm">
                    Active {semester} Schedule Audit — {ttData.meta.stats.scheduled} / {ttData.meta.stats.total} Classes Scheduled
                  </CardTitle>
                  <div className="flex flex-wrap gap-1.5">
                    <Badge variant={ttData.meta.stats.clashes === 0 ? "success" : "destructive"}>
                      Clashes: {ttData.meta.stats.clashes}
                    </Badge>
                    <Badge variant={ttData.meta.stats.unscheduled === 0 ? "success" : "gold"}>
                      Unscheduled: {ttData.meta.stats.unscheduled}
                    </Badge>
                    {ttData.meta.stats.repaired > 0 && (
                      <Badge variant="gold">Repaired: {ttData.meta.stats.repaired}</Badge>
                    )}
                    <Badge variant="secondary">Time: {ttData.meta.stats.time_sec}s</Badge>
                  </div>
                </div>
              </CardHeader>
              {(ttData.meta.stats.unscheduled_details || []).length > 0 && (
                <CardContent className="pt-1 space-y-2 text-xs">
                  <div className="font-semibold text-amber-950">
                    Classes Not Placed (Real Physical H-9 Rooms Reached Capacity — Zero Silent Skips):
                  </div>
                  <div className="max-h-48 overflow-y-auto rounded border border-amber-200 bg-white">
                    <table className="w-full text-left text-[11px] border-collapse">
                      <thead>
                        <tr className="bg-amber-100 text-amber-950">
                          <th className="p-2">Course</th>
                          <th className="p-2">Section</th>
                          <th className="p-2">Room Type</th>
                          <th className="p-2">Exact Reason</th>
                        </tr>
                      </thead>
                      <tbody>
                        {ttData.meta.stats.unscheduled_details.map((u: any, i: number) => (
                          <tr key={i} className="border-t border-amber-100">
                            <td className="p-2 font-semibold text-iu-navy">{u.course_code} — {u.course}</td>
                            <td className="p-2">{u.section}</td>
                            <td className="p-2">{u.room_type}</td>
                            <td className="p-2 text-red-700">{u.reason}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </CardContent>
              )}
            </Card>
          )}

          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            <Link href="/dashboard/teachers">
              <Button className="w-full h-10 text-xs font-semibold">
                Assign Teachers Manually <ArrowRight className="h-3.5 w-3.5" />
              </Button>
            </Link>
            <Button variant="outline" className="w-full h-10 text-xs font-semibold" onClick={() => setSubTab("grid")}>
              View Weekly Grid <ArrowRight className="h-3.5 w-3.5" />
            </Button>
            {isAdmin ? (
              <Button variant="outline" className="w-full h-10 text-xs font-semibold" onClick={() => setSubTab("publish")}>
                Publish to Students <ArrowRight className="h-3.5 w-3.5" />
              </Button>
            ) : (
              <Button variant="outline" className="w-full h-10 text-xs font-semibold" onClick={() => setSubTab("exports")}>
                Download Dept Excel <ArrowRight className="h-3.5 w-3.5" />
              </Button>
            )}
          </div>
        </div>
      )}

      {/* TAB 2: VIEW & WEEKLY GRID + ADD/REMOVE SECTION FROM TABLE */}
      {subTab === "grid" && (
        !ttData.generated ? (
          <Alert variant="info">No active timetable generated for {semester} yet. Use <strong>Generate Timetable</strong> first.</Alert>
        ) : (
          <div className="space-y-4">
            <Card>
              <CardContent className="pt-4 space-y-3">
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3">
                  <Select value={fDept} onChange={(e) => { setFDept(e.target.value); setFDegree("All"); }} disabled={!isAdmin}>
                    {isAdmin && <option value="All">All Departments</option>}
                    {(ttData.filters?.departments || []).map((d: string) => <option key={d} value={d}>{d}</option>)}
                  </Select>
                  <Select value={fDegree} onChange={(e) => setFDegree(e.target.value)}>
                    <option value="All">All Degrees</option>
                    {(ttData.filters?.degrees || []).map((d: string) => <option key={d} value={d}>{d}</option>)}
                  </Select>
                  <Select value={fCurr} onChange={(e) => setFCurr(e.target.value)}>
                    <option value="All">All Curricula</option>
                    {(ttData.filters?.curricula || []).map((c: string) => <option key={c} value={c}>{c}</option>)}
                  </Select>
                  <Select value={fSem} onChange={(e) => setFSem(e.target.value)}>
                    <option value="All">All Semesters</option>
                    {(ttData.filters?.semesters || []).map((s: string) => <option key={s} value={s}>{s}</option>)}
                  </Select>
                  <div className="relative">
                    <Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-slate-400" />
                    <Input className="pl-8" placeholder="Search course, section, room, teacher..." value={fSearch} onChange={(e) => setFSearch(e.target.value)} />
                  </div>
                  <div className="flex gap-1.5">
                    <Button variant={viewMode === "calendar" ? "default" : "outline"} size="sm" className="flex-1" onClick={() => setViewMode("calendar")}>
                      <CalendarDays className="h-3.5 w-3.5" /> Grid
                    </Button>
                    <Button variant={viewMode === "table" ? "default" : "outline"} size="sm" className="flex-1" onClick={() => setViewMode("table")}>
                      <Table2 className="h-3.5 w-3.5" /> Table
                    </Button>
                  </div>
                </div>
                <div className="flex flex-wrap items-center justify-between gap-2 pt-1 border-t border-slate-100">
                  <span className="text-xs text-slate-500">
                    Showing <strong>{ttData.total_filtered}</strong> of <strong>{ttData.total_all}</strong> scheduled classes
                  </span>
                  <div className="flex flex-wrap gap-2">
                    <Button variant="outline" size="sm" onClick={handleVerify}>
                      <ShieldCheck className="h-3.5 w-3.5 text-emerald-600" /> Verify 0 Clashes
                    </Button>
                    {isAdmin ? (
                      <Button variant="gold" size="sm" onClick={() => setAddOpen(true)}>
                        <Plus className="h-3.5 w-3.5" /> Add Section / Class
                      </Button>
                    ) : (
                      <Link href="/dashboard/admin">
                        <Button variant="gold" size="sm">Request Timing / Teacher Change</Button>
                      </Link>
                    )}
                  </div>
                </div>
              </CardContent>
            </Card>

            {viewMode === "calendar" ? (
              <TimetableCalendar events={ttData.events} initialDate={ttData.week_monday} onRescheduleClick={isAdmin ? openReschedule : undefined} />
            ) : (
              <Card>
                <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2 pb-2">
                  <CardTitle className="text-sm">
                    Complete Class Schedule ({ttData.records.length} classes — Showing {(tblPage - 1) * effTblSize + 1} to {Math.min(tblPage * effTblSize, ttData.records.length)})
                  </CardTitle>
                  <div className="flex flex-wrap items-center gap-2 text-xs">
                    <Select value={String(tblPageSize)} onChange={(e) => setTblPageSize(Number(e.target.value))} className="h-8 w-28 text-xs">
                      <option value="50">50 / page</option>
                      <option value="100">100 / page</option>
                      <option value="0">Show All</option>
                    </Select>
                    {tblTotalPages > 1 && (
                      <>
                        <Button size="sm" variant="outline" className="h-8 px-2.5" disabled={tblPage <= 1} onClick={() => setTblPage((p) => p - 1)}>Prev</Button>
                        <span className="font-semibold text-iu-navy">Page {tblPage} / {tblTotalPages}</span>
                        <Button size="sm" variant="outline" className="h-8 px-2.5" disabled={tblPage >= tblTotalPages} onClick={() => setTblPage((p) => p + 1)}>Next</Button>
                      </>
                    )}
                  </div>
                </CardHeader>
                <CardContent className="pt-2 overflow-x-auto">
                  <table className="w-full text-left text-xs border-collapse">
                    <thead>
                      <tr className="bg-iu-navy text-white">
                        <th className="p-2.5">#</th>
                        <th className="p-2.5">Day</th>
                        <th className="p-2.5">Time</th>
                        <th className="p-2.5">Course</th>
                        <th className="p-2.5">Degree / Sem</th>
                        <th className="p-2.5">Section</th>
                        <th className="p-2.5">Room</th>
                        <th className="p-2.5">Teacher</th>
                        {isAdmin && <th className="p-2.5 text-right">Actions</th>}
                      </tr>
                    </thead>
                    <tbody>
                      {pagedTimetableRows.map((r, i) => (
                        <tr key={r.index} className="border-b border-slate-100 hover:bg-slate-50">
                          <td className="p-2.5 text-slate-400">{(tblPage - 1) * effTblSize + i + 1}</td>
                          <td className="p-2.5 font-semibold">{r.day}</td>
                          <td className="p-2.5 whitespace-nowrap">{r.time}</td>
                          <td className="p-2.5 font-medium text-iu-navy">{r.course}</td>
                          <td className="p-2.5"><div>{r.degree} ({r.semester_num})</div>{r.curriculum_year && <Badge variant="gold" className="mt-0.5 text-[10px]">{r.curriculum_year}</Badge>}</td>
                          <td className="p-2.5 font-medium whitespace-nowrap">{r.section}</td>
                          <td className="p-2.5"><Badge variant="secondary">{r.room}</Badge></td>
                          <td className="p-2.5">{r.teacher}</td>
                          {isAdmin && (
                            <td className="p-2.5 text-right whitespace-nowrap space-x-1">
                              <Button size="sm" variant="outline" className="h-7 px-2 text-xs" onClick={() => openReschedule(r)}>
                                Move
                              </Button>
                              <Button
                                size="sm"
                                variant="outline"
                                className="h-7 px-2 text-xs text-red-600 hover:text-red-700"
                                title="Remove this class row"
                                onClick={() => handleRemoveRow(r.index)}
                              >
                                <Trash2 className="h-3 w-3" />
                              </Button>
                              <Button
                                size="sm"
                                variant="outline"
                                className="h-7 px-2 text-[11px] text-red-700 hover:bg-red-50"
                                title={`Remove entire section ${r.section}`}
                                onClick={() => handleRemoveSection(r.section, r.department)}
                              >
                                Remove Sec
                              </Button>
                            </td>
                          )}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </CardContent>
              </Card>
            )}
          </div>
        )
      )}

      {/* TAB 3: RESCHEDULE CLASSES */}
      {subTab === "reschedule" && isAdmin && (
        !ttData.generated ? (
          <Alert variant="info">Generate a timetable first before rescheduling classes.</Alert>
        ) : (
          <Card>
            <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-3">
              <div>
                <CardTitle>Clash-Free Class Rescheduler ({ttData.records.length} classes)</CardTitle>
                <CardDescription>Search any class and move it to a verified clash-free slot and room</CardDescription>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <div className="relative w-64">
                  <Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-slate-400" />
                  <Input className="pl-8" placeholder="Search course, section, teacher..." value={fSearch} onChange={(e) => setFSearch(e.target.value)} />
                </div>
                <Select value={String(tblPageSize)} onChange={(e) => setTblPageSize(Number(e.target.value))} className="h-9 w-28 text-xs">
                  <option value="50">50 / page</option>
                  <option value="100">100 / page</option>
                  <option value="0">Show All</option>
                </Select>
                {tblTotalPages > 1 && (
                  <div className="flex items-center gap-1.5 text-xs">
                    <Button size="sm" variant="outline" className="h-8 px-2" disabled={tblPage <= 1} onClick={() => setTblPage((p) => p - 1)}>Prev</Button>
                    <span className="font-semibold text-iu-navy">{tblPage}/{tblTotalPages}</span>
                    <Button size="sm" variant="outline" className="h-8 px-2" disabled={tblPage >= tblTotalPages} onClick={() => setTblPage((p) => p + 1)}>Next</Button>
                  </div>
                )}
              </div>
            </CardHeader>
            <CardContent className="overflow-x-auto">
              <table className="w-full text-left text-xs border-collapse">
                <thead>
                  <tr className="bg-iu-navy text-white">
                    <th className="p-2.5">Course</th><th className="p-2.5">Section</th><th className="p-2.5">Current Slot</th>
                    <th className="p-2.5">Room</th><th className="p-2.5">Teacher</th><th className="p-2.5 text-right">Reschedule</th>
                  </tr>
                </thead>
                <tbody>
                  {pagedTimetableRows.map((r) => (
                    <tr key={r.index} className="border-b border-slate-100 hover:bg-slate-50">
                      <td className="p-2.5 font-medium text-iu-navy">{r.course}</td>
                      <td className="p-2.5">{r.section}</td>
                      <td className="p-2.5">{r.day} • {r.time}</td>
                      <td className="p-2.5"><Badge variant="secondary">{r.room}</Badge></td>
                      <td className="p-2.5">{r.teacher}</td>
                      <td className="p-2.5 text-right">
                        <Button size="sm" variant="gold" onClick={() => openReschedule(r)}>Find Free Slots</Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </CardContent>
          </Card>
        )
      )}

      {/* TAB 4: EXCEL EXPORTS */}
      {subTab === "exports" && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <Card>
            <CardHeader>
              <CardTitle>Complete University Timetable</CardTitle>
              <CardDescription>Master workbook with Layout, Class-Wise, Room-Wise, Teacher-Wise &amp; Calendar sheets</CardDescription>
            </CardHeader>
            <CardContent>
              <Button
                className="w-full"
                disabled={!ttData.generated}
                onClick={() =>
                  downloadAuthFile(`/api/timetable/export/university?semester=${semester}`, `Iqra_University_${semester}_Complete_Timetable.xlsx`).catch((e) => setMsg({ type: "error", text: e.message }))
                }
              >
                <Download className="h-4 w-4" /> Download Master Excel
              </Button>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Department Manager Workbook</CardTitle>
              <CardDescription>Dedicated department workbook with separate formatted tab per degree</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2.5">
              <Select value={scope === "All" ? (departmentsList[0] || "Computing") : scope} onChange={(e) => setScope(e.target.value)} disabled={!isAdmin}>
                {departmentsList.map((d) => <option key={d} value={d}>{d}</option>)}
              </Select>
              <Button
                variant="outline"
                className="w-full"
                disabled={!ttData.generated}
                onClick={() => {
                  const target = scope === "All" ? (departmentsList[0] || "Computing") : scope;
                  downloadAuthFile(`/api/timetable/export/department?semester=${semester}&department=${encodeURIComponent(target)}`, `${target.replace(/\s+/g, "_")}_${semester}_Manager_Timetable.xlsx`).catch((e) => setMsg({ type: "error", text: e.message }));
                }}
              >
                <Download className="h-4 w-4" /> Download Department Excel
              </Button>
            </CardContent>
          </Card>

          {isAdmin && (
            <Card>
              <CardHeader>
                <CardTitle>All 8 Department Sheets (ZIP)</CardTitle>
                <CardDescription>Bundles individual manager workbooks for every department in one archive</CardDescription>
              </CardHeader>
              <CardContent>
                <Button
                  variant="gold"
                  className="w-full"
                  disabled={!ttData.generated}
                  onClick={() =>
                    downloadAuthFile(`/api/timetable/export/all-departments-zip?semester=${semester}`, `${semester}_All_Department_Manager_Sheets.zip`).catch((e) => setMsg({ type: "error", text: e.message }))
                  }
                >
                  <FolderArchive className="h-4 w-4" /> Download All Depts ZIP
                </Button>
              </CardContent>
            </Card>
          )}
        </div>
      )}

      {/* TAB 5: PUBLISH CENTER (Admin Only) */}
      {subTab === "publish" && isAdmin && (
        <Card>
          <CardHeader>
            <CardTitle>Publish {semester} Timetable to Student Portal</CardTitle>
            <CardDescription>Control live visibility for students on the open campus portal</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap items-center justify-between gap-3">
            <div className="space-y-1">
              <div className="text-sm font-semibold text-iu-navy">
                Current Status:{" "}
                <Badge variant={termPub.timetable_published ? "success" : "gold"}>
                  {termPub.timetable_published ? "PUBLISHED LIVE" : "DRAFT (HIDDEN)"}
                </Badge>
              </div>
              <p className="text-xs text-slate-500">
                Publishing automatically activates Daily Classes, Degree Schedules, and Term Holidays on the Student Portal.
              </p>
            </div>
            <div className="flex gap-2">
              {termPub.timetable_published ? (
                <Button
                  variant="outline"
                  onClick={() =>
                    apiFetch("/api/admin/publish/action", {
                      method: "POST",
                      body: JSON.stringify({ semester, target: "timetable", publish: false }),
                    }).then((r) => { setMsg({ type: "info", text: r.message }); loadMetaAndPending(); })
                      .catch((e) => setMsg({ type: "error", text: e.message }))
                  }
                >
                  Unpublish
                </Button>
              ) : (
                <Button
                  variant="gold"
                  disabled={!ttData.generated}
                  onClick={() =>
                    apiFetch("/api/admin/publish/action", {
                      method: "POST",
                      body: JSON.stringify({ semester, target: "timetable", publish: true }),
                    }).then((r) => { setMsg({ type: "success", text: r.message }); loadMetaAndPending(); })
                      .catch((e) => setMsg({ type: "error", text: e.message }))
                  }
                >
                  Publish {semester} Timetable Live
                </Button>
              )}
              <Link href="/dashboard/admin">
                <Button variant="outline">Full Publish Center</Button>
              </Link>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Clash-Free Reschedule Modal */}
      <Dialog
        open={Boolean(moveTarget)}
        onClose={() => setMoveTarget(null)}
        title="Clash-Free Slot Rescheduler"
        description={moveTarget ? `${moveTarget.course} (${moveTarget.section}) — Current: ${moveTarget.day} ${moveTarget.time} in ${moveTarget.room}` : ""}
      >
        {loadingMoves ? (
          <div className="flex items-center justify-center py-8 text-xs text-slate-500">
            <Loader2 className="h-4 w-4 animate-spin mr-2" /> Checking available rooms &amp; slots...
          </div>
        ) : freeMoves.length === 0 ? (
          <Alert variant="warning">No alternative clash-free slots available for this class.</Alert>
        ) : (
          <div className="max-h-72 overflow-y-auto space-y-2 pr-1">
            {freeMoves.map((mv, i) => (
              <div key={i} className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-xs hover:bg-slate-50">
                <div>
                  <div className="font-semibold text-iu-navy">{mv.day} • {mv.time}</div>
                  <div className="text-slate-500">Room: {mv.room} (Capacity {mv.capacity})</div>
                </div>
                <Button size="sm" variant="gold" disabled={moving} onClick={() => applyMove(mv)}>Apply Move</Button>
              </div>
            ))}
          </div>
        )}
      </Dialog>

      {/* Add Extra Section / Class Modal */}
      <Dialog
        open={addOpen}
        onClose={() => setAddOpen(false)}
        title="Add New Section / Class to Schedule"
        description="Automatically places the new section/class into the first clash-free room and time slot."
      >
        <form onSubmit={handleAddSession} className="space-y-3 text-xs">
          <div className="grid grid-cols-2 gap-2.5">
            <div>
              <label className="mb-1 block font-semibold text-slate-600">Department</label>
              <Select value={addDept} onChange={(e) => setAddDept(e.target.value)} disabled={!isAdmin}>
                {(departmentsList.length ? departmentsList : ["Computing"]).map((d) => (
                  <option key={d} value={d}>{d}</option>
                ))}
              </Select>
            </div>
            <div>
              <label className="mb-1 block font-semibold text-slate-600">Semester</label>
              <Select value={addSemNum} onChange={(e) => setAddSemNum(e.target.value)}>
                {[1, 2, 3, 4, 5, 6, 7, 8, 9, 10].map((n) => <option key={n} value={`Semester ${n}`}>Semester {n}</option>)}
              </Select>
            </div>
            <div className="col-span-2">
              <label className="mb-1 block font-semibold text-slate-600">Degree Program</label>
              <Input value={addDegree} onChange={(e) => setAddDegree(e.target.value)} required />
            </div>
            <div>
              <label className="mb-1 block font-semibold text-slate-600">Course Code</label>
              <Input placeholder="e.g. CSC211" value={addCode} onChange={(e) => setAddCode(e.target.value)} required />
            </div>
            <div>
              <label className="mb-1 block font-semibold text-slate-600">Section Label</label>
              <Input placeholder="e.g. BSCS S1-C" value={addSec} onChange={(e) => setAddSec(e.target.value)} required />
            </div>
            <div className="col-span-2">
              <label className="mb-1 block font-semibold text-slate-600">Course Title</label>
              <Input placeholder="e.g. Data Structures" value={addTitle} onChange={(e) => setAddTitle(e.target.value)} required />
            </div>
            <div>
              <label className="mb-1 block font-semibold text-slate-600">Room Type</label>
              <Select value={addRoomType} onChange={(e) => setAddRoomType(e.target.value)}>
                <option value="Lecture">Lecture</option>
                <option value="Computer Lab">Computer Lab</option>
                <option value="Science/Health Lab">Science/Health Lab</option>
                <option value="Studio">Studio</option>
              </Select>
            </div>
            <div>
              <label className="mb-1 block font-semibold text-slate-600">Level</label>
              <Select value={addLevel} onChange={(e) => setAddLevel(e.target.value)}>
                <option value="UG/MS">UG/MS</option>
                <option value="PhD">PhD</option>
              </Select>
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" size="sm" onClick={() => setAddOpen(false)}>Cancel</Button>
            <Button type="submit" variant="gold" size="sm" disabled={adding}>
              {adding ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Plus className="h-3.5 w-3.5" />}
              Add Clash-Free Section
            </Button>
          </div>
        </form>
      </Dialog>
    </div>
  );
}
