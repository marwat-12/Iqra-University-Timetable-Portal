"use client";

import React, { useEffect, useState, useCallback } from "react";
import Link from "next/link";
import {
  ArrowLeft,
  CalendarDays,
  Download,
  FileText,
  Search,
  Table2,
} from "lucide-react";
import { API_BASE, apiFetch, CalendarEventItem, ScheduleRecord } from "@/lib/api";
import { TimetableCalendar } from "@/components/calendar/TimetableCalendar";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { cn } from "@/lib/utils";

type PublicTab = "home" | "daily" | "degrees" | "exams" | "holidays";

function formatHolidayTile(iso: string) {
  const d = new Date(`${iso}T00:00:00`);
  const dayNum = String(d.getDate()).padStart(2, "0");
  const mon = d.toLocaleString("en-US", { month: "short" }).toUpperCase();
  const yr = String(d.getFullYear()).slice(-2);
  const full = d.toLocaleDateString("en-GB", {
    weekday: "long",
    day: "2-digit",
    month: "long",
    year: "numeric",
  });
  return { dayNum, monYr: `${mon} ${yr}`, full };
}

export default function PublicStudentPortal() {
  const [tab, setTab] = useState<PublicTab>("home");
  const [viewMode, setViewMode] = useState<"calendar" | "table">("calendar");
  const [statusData, setStatusData] = useState<any>(null);
  const [ttData, setTtData] = useState<{
    published: boolean;
    semester?: string;
    week_monday?: string;
    total_classes?: number;
    filters?: any;
    records: ScheduleRecord[];
    events: CalendarEventItem[];
  }>({ published: false, records: [], events: [] });
  const [examType, setExamType] = useState<"Midterm" | "Final">("Midterm");
  const [examData, setExamData] = useState<any>(null);
  const [holData, setHolData] = useState<any>(null);

  const [dept, setDept] = useState("All");
  const [degree, setDegree] = useState("All");
  const [semNum, setSemNum] = useState("All");
  const [currYear, setCurrYear] = useState("All");
  const [dayFilter, setDayFilter] = useState("All");
  const [search, setSearch] = useState("");
  const [holScope, setHolScope] = useState("all");
  const [holSearch, setHolSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [pubPage, setPubPage] = useState(1);
  const [pubPageSize, setPubPageSize] = useState<number>(50);

  const loadStatusAndTimetable = useCallback(async () => {
    setLoading(true);
    try {
      const st = await apiFetch("/api/public/status");
      setStatusData(st);
      const params = new URLSearchParams();
      if (dept !== "All") params.set("department", dept);
      if (degree !== "All") params.set("degree", degree);
      if (semNum !== "All") params.set("semester_num", semNum);
      if (currYear !== "All") params.set("curriculum_year", currYear);
      if (dayFilter !== "All") params.set("day", dayFilter);
      if (search.trim()) params.set("search", search.trim());
      setTtData(await apiFetch(`/api/public/timetable?${params.toString()}`));
    } catch {
      // handled cleanly by empty state
    } finally {
      setLoading(false);
    }
  }, [dept, degree, semNum, currYear, dayFilter, search]);

  useEffect(() => {
    loadStatusAndTimetable();
  }, [loadStatusAndTimetable]);

  useEffect(() => {
    if (tab === "exams") {
      apiFetch(`/api/public/exams?exam_type=${examType}`).then(setExamData).catch(() => {});
    } else if (tab === "holidays") {
      apiFetch("/api/public/holidays").then(setHolData).catch(() => {});
    }
  }, [tab, examType]);

  const pubSem = statusData?.published_semester;
  const termInfo = statusData?.term_info || {};

  const navButtons: { id: PublicTab; label: string }[] = [
    { id: "home", label: "Home" },
    { id: "daily", label: "Daily Classes" },
    { id: "degrees", label: "Degrees" },
    { id: "exams", label: "Exams" },
    { id: "holidays", label: "Holidays" },
  ];

  const displayedHolidays = (
    holScope === "term" ? holData?.term_holidays || [] : holData?.all_holidays || []
  ).filter(
    (h: any) =>
      !holSearch.trim() ||
      `${h.name} ${h.category} ${h.date}`.toLowerCase().includes(holSearch.trim().toLowerCase())
  );

  return (
    <div className="min-h-screen bg-slate-50">
      {/* Floating Single-Row Navy Header matching Iqra University Branding */}
      <div className="sticky top-0 z-40 bg-slate-50/95 backdrop-blur-sm pt-3 pb-2 px-4">
        <header className="mx-auto max-w-[1380px] rounded-xl border-b-[3px] border-iu-gold bg-iu-navy px-4 py-2 text-white shadow-md">
          <div className="flex items-center justify-between gap-2 overflow-x-auto">
            <button
              type="button"
              onClick={() => setTab("home")}
              className="flex items-center shrink-0"
            >
              <img
                src="/iu_logo.png"
                alt="Iqra University"
                className="h-9 w-auto rounded-md bg-white px-2 py-0.5 object-contain"
              />
            </button>

            <nav className="flex items-center gap-1 shrink-0">
              {navButtons.map((b) => (
                <button
                  key={b.id}
                  type="button"
                  onClick={() => setTab(b.id)}
                  className={cn(
                    "rounded-lg px-4 py-2 text-xs font-semibold transition-colors whitespace-nowrap",
                    tab === b.id
                      ? "bg-iu-gold text-iu-navy shadow-sm"
                      : "text-slate-100 hover:bg-iu-navyLight"
                  )}
                >
                  {b.label}
                </button>
              ))}
            </nav>

            <Link href="/login" className="shrink-0">
              <Button variant="gold" size="sm" className="h-9 px-5 rounded-lg font-semibold">
                Staff Login
              </Button>
            </Link>
          </div>
        </header>
      </div>

      <main className="mx-auto max-w-[1380px] px-4 pt-3 pb-10 space-y-5">
        {/* HOME TAB */}
        {tab === "home" && (
          <>
            {/* Campus Hero Banner */}
            <div
              className="relative overflow-hidden rounded-2xl bg-iu-navy bg-cover bg-center px-8 py-10 text-white shadow-md"
              style={{ backgroundImage: "url('/iu_campus_bg.jpg')" }}
            >
              <div className="absolute inset-0 bg-gradient-to-r from-iu-navy/95 via-iu-navy/85 to-iu-navy/70" />
              <div className="relative z-10 max-w-3xl space-y-3">
                <span className="inline-block rounded-full border border-amber-400/50 bg-amber-500/15 px-3 py-1 text-[11px] font-bold uppercase tracking-wider text-amber-300">
                  IQRA UNIVERSITY • H-9 CAMPUS, ISLAMABAD
                </span>
                <h1 className="text-2xl sm:text-3xl font-bold tracking-tight">
                  Academic Timetable &amp; Examination Portal
                </h1>
                <p className="text-sm text-slate-200">
                  Official student portal for daily class timings, degree schedules, examination date sheets, and gazetted campus holidays.
                </p>
                {pubSem && (
                  <div className="pt-2 flex flex-wrap gap-2">
                    <Button variant="gold" size="sm" onClick={() => setTab("degrees")}>
                      View {pubSem} Timetable
                    </Button>
                    <a
                      href={`${API_BASE}/api/public/download/timetable?semester=${pubSem}`}
                      target="_blank"
                      rel="noreferrer"
                    >
                      <Button variant="outline" size="sm" className="bg-white/10 text-white border-white/30 hover:bg-white/20">
                        <Download className="h-3.5 w-3.5" />
                        Download Timetable Excel
                      </Button>
                    </a>
                    {termInfo.calendar_published && (
                      <a
                        href={`${API_BASE}/api/public/download/calendar-pdf?semester=${pubSem}`}
                        target="_blank"
                        rel="noreferrer"
                      >
                        <Button variant="outline" size="sm" className="bg-white/10 text-white border-white/30 hover:bg-white/20">
                          <FileText className="h-3.5 w-3.5" />
                          Download Calendar PDF
                        </Button>
                      </a>
                    )}
                  </div>
                )}
              </div>
            </div>

            {/* Official Notice Card */}
            <div className="rounded-xl border border-slate-200 border-l-4 border-l-iu-gold bg-white p-6 shadow-sm space-y-2.5">
              <span className="inline-block rounded bg-amber-100 px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider text-amber-900">
                {pubSem
                  ? `OFFICIAL NOTICE • ${pubSem.toUpperCase()} SEMESTER PUBLISHED`
                  : "OFFICIAL NOTICE • SCHEDULE UNDER PREPARATION"}
              </span>
              <h2 className="text-lg font-bold text-iu-navy">
                {statusData?.announcement_title || "Semester Schedule Announcement"}
              </h2>
              <p className="text-sm text-slate-600 leading-relaxed">
                {statusData?.announcement_body}
              </p>
            </div>

            {/* Standard Campus Timings Strip */}
            <div className="space-y-2.5">
              <div className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
                STANDARD CAMPUS TIMINGS
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                <div className="rounded-xl border border-slate-200 border-t-[3px] border-t-iu-gold bg-white p-4 shadow-sm">
                  <div className="text-[10px] font-bold uppercase tracking-wider text-slate-500">WORKING DAYS</div>
                  <div className="mt-1 text-lg font-bold text-iu-navy">Mon – Fri</div>
                  <div className="mt-0.5 text-xs text-slate-500">Weekends &amp; Gazetted Holidays Off</div>
                </div>
                <div className="rounded-xl border border-slate-200 border-t-[3px] border-t-blue-600 bg-white p-4 shadow-sm">
                  <div className="text-[10px] font-bold uppercase tracking-wider text-slate-500">UG &amp; MS CLASSES</div>
                  <div className="mt-1 text-lg font-bold text-iu-navy">08:00 – 17:55</div>
                  <div className="mt-0.5 text-xs text-slate-500">Six 1.5-Hour Teaching Blocks</div>
                </div>
                <div className="rounded-xl border border-slate-200 border-t-[3px] border-t-emerald-600 bg-white p-4 shadow-sm">
                  <div className="text-[10px] font-bold uppercase tracking-wider text-slate-500">LUNCH &amp; PRAYER</div>
                  <div className="mt-1 text-lg font-bold text-iu-navy">12:41 – 13:14</div>
                  <div className="mt-0.5 text-xs text-slate-500">Daily Campus Break Window</div>
                </div>
                <div className="rounded-xl border border-slate-200 border-t-[3px] border-t-iu-navy bg-white p-4 shadow-sm">
                  <div className="text-[10px] font-bold uppercase tracking-wider text-slate-500">PHD CLASSES</div>
                  <div className="mt-1 text-lg font-bold text-iu-navy">06:00 – 09:00 PM</div>
                  <div className="mt-0.5 text-xs text-slate-500">Dedicated Evening Sessions</div>
                </div>
              </div>
            </div>
          </>
        )}

        {/* DAILY CLASSES & DEGREES TABS */}
        {(tab === "daily" || tab === "degrees") && (
          <div className="space-y-4">
            <div className="flex items-center gap-3">
              <Button variant="outline" size="sm" onClick={() => setTab("home")}>
                <ArrowLeft className="h-3.5 w-3.5" /> Back
              </Button>
              <h1 className="text-xl font-bold text-iu-navy">
                {tab === "daily" ? "Daily Classes" : "Degree Schedules"}
              </h1>
            </div>

            {!loading && !ttData.published ? (
              <div className="rounded-xl border border-slate-200 border-l-4 border-l-iu-gold bg-white p-6 shadow-sm space-y-2">
                <span className="inline-block rounded bg-amber-100 px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider text-amber-900">
                  AWAITING OFFICIAL PUBLICATION
                </span>
                <h2 className="text-base font-bold text-iu-navy">
                  {tab === "daily" ? "Daily Classes Not Published Yet" : "Degree Timetables Not Published Yet"}
                </h2>
                <p className="text-sm text-slate-600">
                  Department and degree-specific weekly timetables will become available for viewing and download once officially published by the Office of the Registrar.
                </p>
              </div>
            ) : (
              <>
                <Card>
                  <CardContent className="pt-4">
                    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-7 gap-3">
                      <Select value={dept} onChange={(e) => { setDept(e.target.value); setDegree("All"); setSemNum("All"); }}>
                        <option value="All">All Departments</option>
                        {(ttData.filters?.departments || []).map((d: string) => <option key={d} value={d}>{d}</option>)}
                      </Select>
                      <Select value={degree} onChange={(e) => { setDegree(e.target.value); setSemNum("All"); }}>
                        <option value="All">All Degrees</option>
                        {(ttData.filters?.degrees || []).map((d: string) => <option key={d} value={d}>{d}</option>)}
                      </Select>
                      <Select value={currYear} onChange={(e) => setCurrYear(e.target.value)}>
                        <option value="All">All Curricula</option>
                        {(ttData.filters?.curricula || []).map((c: string) => <option key={c} value={c}>{c}</option>)}
                      </Select>
                      <Select value={semNum} onChange={(e) => setSemNum(e.target.value)}>
                        <option value="All">All Semesters</option>
                        {(ttData.filters?.semesters || []).map((s: string) => <option key={s} value={s}>{s}</option>)}
                      </Select>
                      <Select value={dayFilter} onChange={(e) => setDayFilter(e.target.value)}>
                        <option value="All">Mon – Fri (All Days)</option>
                        {["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"].map((dy) => <option key={dy} value={dy}>{dy}</option>)}
                      </Select>
                      <div className="relative">
                        <Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-slate-400" />
                        <Input className="pl-8" placeholder="Course, Room, Teacher..." value={search} onChange={(e) => setSearch(e.target.value)} />
                      </div>
                      <div className="flex gap-1.5">
                        <Button variant={viewMode === "calendar" ? "default" : "outline"} size="sm" className="flex-1" onClick={() => setViewMode("calendar")}>
                          <CalendarDays className="h-3.5 w-3.5" /> Weekly Grid
                        </Button>
                        <Button variant={viewMode === "table" ? "default" : "outline"} size="sm" className="flex-1" onClick={() => setViewMode("table")}>
                          <Table2 className="h-3.5 w-3.5" /> Table
                        </Button>
                      </div>
                    </div>
                  </CardContent>
                </Card>

                {viewMode === "calendar" ? (
                  <TimetableCalendar events={ttData.events} initialDate={ttData.week_monday} />
                ) : (
                  <Card>
                    <CardHeader className="flex flex-row items-center justify-between">
                      <div className="flex flex-wrap items-center gap-3">
                        <CardTitle>Published Class Schedule ({ttData.records.length} classes)</CardTitle>
                        <Select value={String(pubPageSize)} onChange={(e) => { setPubPageSize(Number(e.target.value)); setPubPage(1); }} className="h-8 w-28 text-xs">
                          <option value="50">50 / page</option>
                          <option value="100">100 / page</option>
                          <option value="0">Show All</option>
                        </Select>
                        {pubPageSize > 0 && ttData.records.length > pubPageSize && (
                          <div className="flex items-center gap-1.5 text-xs">
                            <Button size="sm" variant="outline" className="h-7 px-2" disabled={pubPage <= 1} onClick={() => setPubPage((p) => p - 1)}>Prev</Button>
                            <span className="font-semibold text-iu-navy">Page {pubPage} / {Math.ceil(ttData.records.length / pubPageSize)}</span>
                            <Button size="sm" variant="outline" className="h-7 px-2" disabled={pubPage >= Math.ceil(ttData.records.length / pubPageSize)} onClick={() => setPubPage((p) => p + 1)}>Next</Button>
                          </div>
                        )}
                      </div>
                      {pubSem && (
                        <a href={`${API_BASE}/api/public/download/timetable?semester=${pubSem}`} target="_blank" rel="noreferrer">
                          <Button variant="outline" size="sm"><Download className="h-3.5 w-3.5" /> Download Excel</Button>
                        </a>
                      )}
                    </CardHeader>
                    <CardContent className="overflow-x-auto">
                      <table className="w-full text-left text-xs border-collapse">
                        <thead>
                          <tr className="bg-iu-navy text-white">
                            <th className="p-2.5">Day</th><th className="p-2.5">Time</th><th className="p-2.5">Course</th>
                            <th className="p-2.5">Degree / Sem</th><th className="p-2.5">Section</th><th className="p-2.5">Room</th><th className="p-2.5">Teacher</th>
                          </tr>
                        </thead>
                        <tbody>
                          {ttData.records.slice((pubPage - 1) * (pubPageSize || Math.max(1, ttData.records.length)), pubPage * (pubPageSize || Math.max(1, ttData.records.length))).map((r) => (
                            <tr key={r.index} className="border-b border-slate-100 hover:bg-slate-50">
                              <td className="p-2.5 font-semibold">{r.day}</td>
                              <td className="p-2.5 whitespace-nowrap">{r.time}</td>
                              <td className="p-2.5 font-medium text-iu-navy">{r.course}</td>
                              <td className="p-2.5"><div>{r.degree} ({r.semester_num})</div>{r.curriculum_year && <Badge variant="gold" className="mt-0.5 text-[10px]">{r.curriculum_year}</Badge>}</td>
                              <td className="p-2.5">{r.section}</td>
                              <td className="p-2.5"><Badge variant="secondary">{r.room}</Badge></td>
                              <td className="p-2.5">{r.teacher}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </CardContent>
                  </Card>
                )}
              </>
            )}
          </div>
        )}

        {/* EXAMS TAB */}
        {tab === "exams" && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-3">
                <Button variant="outline" size="sm" onClick={() => setTab("home")}>
                  <ArrowLeft className="h-3.5 w-3.5" /> Back
                </Button>
                <h1 className="text-xl font-bold text-iu-navy">Examination Date Sheets</h1>
              </div>
              <div className="flex items-center gap-2">
                <Button size="sm" variant={examType === "Midterm" ? "default" : "outline"} onClick={() => setExamType("Midterm")}>Midterm Exams</Button>
                <Button size="sm" variant={examType === "Final" ? "default" : "outline"} onClick={() => setExamType("Final")}>Final Exams</Button>
                {examData?.published && (
                  <a href={`${API_BASE}/api/public/download/exam?exam_type=${examType}`} target="_blank" rel="noreferrer">
                    <Button size="sm" variant="gold"><Download className="h-3.5 w-3.5" /> Download Excel</Button>
                  </a>
                )}
              </div>
            </div>

            {!examData?.published ? (
              <div className="rounded-xl border border-slate-200 border-l-4 border-l-iu-gold bg-white p-6 shadow-sm space-y-2">
                <span className="inline-block rounded bg-amber-100 px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider text-amber-900">
                  AWAITING OFFICIAL PUBLICATION
                </span>
                <h2 className="text-base font-bold text-iu-navy">{examType} Date Sheet Not Published Yet</h2>
                <p className="text-sm text-slate-600">
                  The official {examType} Examination Date Sheet will appear here once finalized and published by the Office of the Registrar.
                </p>
              </div>
            ) : (
              <Card>
                <CardContent className="pt-5 overflow-x-auto">
                  <table className="w-full text-left text-xs border-collapse">
                    <thead>
                      <tr className="bg-iu-navy text-white">
                        <th className="p-2.5">Date</th><th className="p-2.5">Time</th><th className="p-2.5">Course</th>
                        <th className="p-2.5">Department</th><th className="p-2.5">Section</th><th className="p-2.5">Room</th>
                      </tr>
                    </thead>
                    <tbody>
                      {(examData.records || []).map((row: any, i: number) => (
                        <tr key={i} className="border-b border-slate-100 hover:bg-slate-50">
                          <td className="p-2.5 font-semibold whitespace-nowrap">{row.Date}</td>
                          <td className="p-2.5 whitespace-nowrap">{row.Time}</td>
                          <td className="p-2.5 font-medium text-iu-navy">{row.CourseCode || row["Course Code"]} — {row.CourseName || row["Course Name"]}</td>
                          <td className="p-2.5">{row.Department}</td>
                          <td className="p-2.5">{row.Section}</td>
                          <td className="p-2.5"><Badge variant="secondary">{row.Room}</Badge></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </CardContent>
              </Card>
            )}
          </div>
        )}

        {/* HOLIDAYS & ACADEMIC CALENDAR TAB (Matches v17 Date-Tile Design!) */}
        {tab === "holidays" && (
          <div className="space-y-4">
            <div className="flex items-center gap-3">
              <Button variant="outline" size="sm" onClick={() => setTab("home")}>
                <ArrowLeft className="h-3.5 w-3.5" /> Back
              </Button>
              <h1 className="text-xl font-bold text-iu-navy">Holidays &amp; Academic Calendar</h1>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-3 items-end">
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600">Holiday Scope</label>
                <Select value={holScope} onChange={(e) => setHolScope(e.target.value)}>
                  <option value="all">Full Academic Year (2026–2027)</option>
                  <option value="term">Active Semester Term Only</option>
                </Select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600">Search Holiday</label>
                <Input placeholder="e.g. Eid, Iqbal, Independence..." value={holSearch} onChange={(e) => setHolSearch(e.target.value)} />
              </div>
              <div>
                {termInfo.calendar_published && pubSem ? (
                  <a href={`${API_BASE}/api/public/download/calendar-pdf?semester=${pubSem}`} target="_blank" rel="noreferrer" className="block">
                    <Button className="w-full h-9">Download Calendar PDF</Button>
                  </a>
                ) : (
                  <Button className="w-full h-9" disabled>Calendar PDF Pending Publication</Button>
                )}
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
              {displayedHolidays.map((h: any, idx: number) => {
                const { dayNum, monYr, full } = formatHolidayTile(h.date);
                const tileColor = h.category?.includes("Eid")
                  ? "bg-emerald-700"
                  : h.category?.includes("Islamic")
                  ? "bg-amber-700"
                  : "bg-iu-navy";
                return (
                  <div
                    key={`${h.date}-${idx}`}
                    className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white p-3.5 shadow-sm"
                  >
                    <div className={cn("flex h-12 w-12 shrink-0 flex-col items-center justify-center rounded-lg text-white", tileColor)}>
                      <span className="text-sm font-bold leading-none">{dayNum}</span>
                      <span className="mt-1 text-[9px] font-semibold uppercase tracking-wide opacity-90">{monYr}</span>
                    </div>
                    <div className="min-w-0">
                      <div className="text-xs font-bold text-iu-navy truncate">{h.name}</div>
                      <div className="mt-0.5 text-[11px] text-slate-500 truncate">
                        {full} • {h.category}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
