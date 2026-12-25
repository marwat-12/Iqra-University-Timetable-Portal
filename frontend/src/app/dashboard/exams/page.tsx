"use client";
import React, { useEffect, useState, useCallback } from "react";
import { Download, FileSpreadsheet, Globe, Loader2, Play, Search, ShieldAlert } from "lucide-react";
import { apiFetch, downloadAuthFile } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Alert } from "@/components/ui/alert";
import { PageHeader } from "@/components/layout/PageHeader";

export default function AdminExamsPage() {
  const { isAdmin, semester } = useAuth();
  const [examType, setExamType] = useState<"Midterm" | "Final">("Midterm");
  const [numDays, setNumDays] = useState(10);
  const [maxPerDay, setMaxPerDay] = useState(2);
  const [deptFilter, setDeptFilter] = useState("All");
  const [examSearch, setExamSearch] = useState("");
  const [exPage, setExPage] = useState(1);
  const [exPageSize, setExPageSize] = useState<number>(50);
  const [generating, setGenerating] = useState(false);
  const [examData, setExamData] = useState<any>(null);
  const [lastStats, setLastStats] = useState<any>(null);
  const [msg, setMsg] = useState<{ type: "success" | "error"; text: string } | null>(null);

  const loadExams = useCallback(async () => {
    if (!isAdmin) return;
    try {
      const p = new URLSearchParams({ semester, exam_type: examType });
      if (deptFilter !== "All") p.set("department", deptFilter);
      if (examSearch.trim()) p.set("search", examSearch.trim());
      setExamData(await apiFetch(`/api/exams/view?${p.toString()}`));
    } catch (e: any) { setMsg({ type: "error", text: e.message }); }
  }, [isAdmin, semester, examType, deptFilter, examSearch]);

  useEffect(() => { loadExams(); }, [loadExams]);

  if (!isAdmin) return (<Alert variant="error" className="flex items-center gap-2"><ShieldAlert className="h-5 w-5 shrink-0" /><div><strong>Access Restricted:</strong> Examination Date Sheet Scheduling is strictly reserved for the System Admin / Office of the Registrar.</div></Alert>);

  const handleGenerate = async () => {
    setGenerating(true); setMsg(null);
    try {
      const res = await apiFetch("/api/exams/generate", { method: "POST", body: JSON.stringify({ semester, exam_type: examType, num_days: numDays, max_per_day: maxPerDay, seed: 42 }) });
      setLastStats(res.stats);
      setMsg({ type: "success", text: `Generated ${res.stats?.total_exams} ${examType} exams across ${res.stats?.days_used} working days (Clashes: ${res.stats?.clashes}, Max/Day: ${res.stats?.max_per_group_day}, Skipped Holidays: ${res.stats?.skipped_holidays?.length || 0}).` });
      await loadExams();
    } catch (e: any) { setMsg({ type: "error", text: e.message }); }
    finally { setGenerating(false); }
  };

  const handlePublish = async () => {
    try {
      const res = await apiFetch("/api/admin/publish/action", { method: "POST", body: JSON.stringify({ semester, target: examType.toLowerCase(), publish: true }) });
      setMsg({ type: "success", text: res.message });
    } catch (e: any) { setMsg({ type: "error", text: e.message }); }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title={`Examination Date Sheets — ${semester} Semester`}
        subtitle="Holiday-aware Midterm & Final Exam Scheduler • Hard Cap: Max 2 Papers/Day • Weekends & Gazetted Holidays Skipped"
        backHref="/dashboard"
        actions={
          examData?.exists ? (
            <>
              <Button size="sm" variant="outline" onClick={() => downloadAuthFile(`/api/exams/export?semester=${semester}&exam_type=${examType}`, `Iqra_University_${semester}_${examType}_DateSheet.xlsx`).catch((e) => setMsg({ type: "error", text: e.message }))}><Download className="h-3.5 w-3.5" />Export Excel</Button>
              <Button size="sm" variant="gold" onClick={handlePublish}><Globe className="h-3.5 w-3.5" />Publish to Student Portal</Button>
            </>
          ) : undefined
        }
      />
      {msg && <Alert variant={msg.type}>{msg.text}</Alert>}
      <Card>
        <CardHeader><div className="flex flex-wrap items-center justify-between gap-2"><CardTitle className="flex items-center gap-2"><FileSpreadsheet className="h-4 w-4 text-iu-gold" />Exam Generation Controls</CardTitle>{lastStats && <div className="flex flex-wrap gap-2"><Badge variant="success">Clashes: {lastStats.clashes}</Badge><Badge variant="gold">Max Papers/Day: {lastStats.max_per_group_day}</Badge><Badge variant="secondary">Double-Exam Days: {lastStats.double_exam_days}</Badge></div>}</div></CardHeader>
        <CardContent><div className="grid grid-cols-1 sm:grid-cols-4 gap-3 items-end">
          <div><label className="mb-1 block text-xs font-semibold text-slate-600">Exam Type</label><Select value={examType} onChange={(e) => setExamType(e.target.value as "Midterm" | "Final")}><option value="Midterm">Midterm Examinations</option><option value="Final">Final Examinations</option></Select></div>
          <div><label className="mb-1 block text-xs font-semibold text-slate-600">Exam Working Days</label><Input type="number" min={5} max={20} value={numDays} onChange={(e) => setNumDays(Number(e.target.value || 10))} /></div>
          <div><label className="mb-1 block text-xs font-semibold text-slate-600">Hard Cap / Day</label><Select value={String(maxPerDay)} onChange={(e) => setMaxPerDay(Number(e.target.value))}><option value="1">Max 1 Paper / Day (Strict)</option><option value="2">Max 2 Papers / Day (Prefer 1)</option></Select></div>
          <Button variant="gold" onClick={handleGenerate} disabled={generating}>{generating ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}Generate {examType} Date Sheet</Button>
        </div></CardContent>
      </Card>
      {examData?.exists ? (
        <Card>
          <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle>{semester} {examType} Date Sheet ({examData.total} exams)</CardTitle>
              <CardDescription className="mt-1 flex flex-wrap gap-1.5">
                {examData.audit && (
                  <>
                    <Badge variant={examData.audit.passed ? "success" : "destructive"}>
                      {examData.audit.passed ? "Verified: 0 Clashes" : "Audit Alert"}
                    </Badge>
                    <Badge variant="gold">Max Papers/Day: {examData.audit.max_per_group_day}</Badge>
                  </>
                )}
              </CardDescription>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <div className="relative w-52">
                <Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-slate-400" />
                <Input className="pl-8" placeholder="Search course, room, teacher..." value={examSearch} onChange={(e) => { setExamSearch(e.target.value); setExPage(1); }} />
              </div>
              <div className="w-48">
                <Select value={deptFilter} onChange={(e) => { setDeptFilter(e.target.value); setExPage(1); }}>
                  <option value="All">All Departments</option>
                  {(examData.departments || []).map((d: string) => <option key={d} value={d}>{d}</option>)}
                </Select>
              </div>
              <Select value={String(exPageSize)} onChange={(e) => { setExPageSize(Number(e.target.value)); setExPage(1); }} className="w-28 h-9 text-xs">
                <option value="50">50 / page</option>
                <option value="100">100 / page</option>
                <option value="0">Show All</option>
              </Select>
              {exPageSize > 0 && (examData.records || []).length > exPageSize && (
                <div className="flex items-center gap-1 text-xs">
                  <Button size="sm" variant="outline" className="h-8 px-2" disabled={exPage <= 1} onClick={() => setExPage((p) => p - 1)}>Prev</Button>
                  <span className="font-semibold text-iu-navy">{exPage}/{Math.ceil((examData.records || []).length / exPageSize)}</span>
                  <Button size="sm" variant="outline" className="h-8 px-2" disabled={exPage >= Math.ceil((examData.records || []).length / exPageSize)} onClick={() => setExPage((p) => p + 1)}>Next</Button>
                </div>
              )}
            </div>
          </CardHeader>
          <CardContent className="overflow-x-auto"><table className="w-full text-left text-xs border-collapse"><thead><tr className="bg-iu-navy text-white"><th className="p-2.5">Date</th><th className="p-2.5">Time</th><th className="p-2.5">Course</th><th className="p-2.5">Department</th><th className="p-2.5">Section</th><th className="p-2.5">Room</th><th className="p-2.5">Teacher</th></tr></thead><tbody>
            {(examData.records || []).slice((exPage - 1) * (exPageSize || Math.max(1, (examData.records || []).length)), exPage * (exPageSize || Math.max(1, (examData.records || []).length))).map((row: any, i: number) => (<tr key={i} className="border-b border-slate-100 hover:bg-slate-50"><td className="p-2.5 font-semibold whitespace-nowrap">{row.Date}</td><td className="p-2.5 whitespace-nowrap">{row.Time}</td><td className="p-2.5 font-medium text-iu-navy">{row.CourseCode || row["Course Code"]} — {row.CourseName || row["Course Name"]}</td><td className="p-2.5">{row.Department}</td><td className="p-2.5">{row.Section}</td><td className="p-2.5"><Badge variant="secondary">{row.Room}</Badge></td><td className="p-2.5">{row.Teacher || "TBD"}</td></tr>))}
          </tbody></table></CardContent>
        </Card>
      ) : <Alert variant="info">No {semester} {examType} date sheet has been generated yet.</Alert>}
    </div>
  );
}
