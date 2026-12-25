"use client";
import React, { useEffect, useState, useCallback } from "react";
import { Building2, Calendar, DoorOpen, FileText, Plus, Search, Sun, Trash2, Users } from "lucide-react";
import { apiFetch, downloadAuthFile } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { TabsBar } from "@/components/ui/tabs";
import { Alert } from "@/components/ui/alert";
import { PageHeader } from "@/components/layout/PageHeader";

export default function CampusWorkspacePage() {
  const { user, isAdmin, semester } = useAuth();
  const [tab, setTab] = useState("rooms");
  const [msg, setMsg] = useState<{ type: "success" | "error" | "info"; text: string } | null>(null);

  const [rooms, setRooms] = useState<any[]>([]);
  const [roomSearch, setRoomSearch] = useState("");
  const [facSearch, setFacSearch] = useState("");
  const [facTypeFilter, setFacTypeFilter] = useState("All");
  const [freeSearch, setFreeSearch] = useState("");
  const [rName, setRName] = useState(""); const [rType, setRType] = useState("Lecture"); const [rCap, setRCap] = useState(50);
  const [facultyRows, setFacultyRows] = useState<any[]>([]);
  const [fDept, setFDept] = useState(user?.department && user.department !== "All" ? user.department : "Computing"); const [fName, setFName] = useState(""); const [fType, setFType] = useState<"Permanent" | "Visiting">("Visiting"); const [fEmail, setFEmail] = useState("");
  const [calData, setCalData] = useState<any>(null); const [startDateInput, setStartDateInput] = useState("");
  const [holidays, setHolidays] = useState<any[]>([]);
  const [hDate, setHDate] = useState("2026-12-25"); const [hName, setHName] = useState(""); const [hCat, setHCat] = useState("National Holiday");
  const [freeData, setFreeData] = useState<any>(null); const [freeDay, setFreeDay] = useState("Monday"); const [mkCourse, setMkCourse] = useState(""); const [mkTeacher, setMkTeacher] = useState("");

  const loadTab = useCallback(async () => {
    try {
      if (tab === "rooms") setRooms((await apiFetch("/api/campus/rooms")).rooms || []);
      else if (tab === "faculty") setFacultyRows((await apiFetch("/api/campus/faculty")).rows || []);
      else if (tab === "calendar") { const res = await apiFetch(`/api/campus/calendar?semester=${semester}`); setCalData(res); setStartDateInput(res.config?.old_students_start || ""); }
      else if (tab === "holidays") setHolidays((await apiFetch("/api/campus/holidays")).holidays || []);
      else if (tab === "free") setFreeData(await apiFetch(`/api/campus/free-rooms?semester=${semester}&day=${freeDay}${freeSearch.trim() ? `&search=${encodeURIComponent(freeSearch.trim())}` : ""}`));
    } catch (e: any) { setMsg({ type: "error", text: e.message }); }
  }, [tab, semester, freeDay, freeSearch]);

  useEffect(() => { loadTab(); }, [loadTab]);

  const addRoom = async (e: React.FormEvent) => { e.preventDefault(); try { const r = await apiFetch("/api/campus/rooms", { method: "POST", body: JSON.stringify({ name: rName, room_type: rType, capacity: rCap }) }); setRName(""); setMsg({ type: "success", text: r.message }); loadTab(); } catch (err: any) { setMsg({ type: "error", text: err.message }); } };
  const removeRoom = async (name: string) => { try { const r = await apiFetch(`/api/campus/rooms/${encodeURIComponent(name)}`, { method: "DELETE" }); setMsg({ type: "info", text: r.message }); loadTab(); } catch (err: any) { setMsg({ type: "error", text: err.message }); } };
  const addFaculty = async (e: React.FormEvent) => { e.preventDefault(); try { const r = await apiFetch("/api/campus/faculty", { method: "POST", body: JSON.stringify({ department: fDept, teacher_name: fName, faculty_type: fType, email: fEmail }) }); setFName(""); setFEmail(""); setMsg({ type: "success", text: r.message }); loadTab(); } catch (err: any) { setMsg({ type: "error", text: err.message }); } };
  const removeFaculty = async (dept: string, tname: string) => { try { const r = await apiFetch(`/api/campus/faculty?department=${encodeURIComponent(dept)}&teacher_name=${encodeURIComponent(tname)}`, { method: "DELETE" }); setMsg({ type: "info", text: r.message }); loadTab(); } catch (err: any) { setMsg({ type: "error", text: err.message }); } };
  const cascadeCalendar = async () => { try { const r = await apiFetch("/api/campus/calendar", { method: "POST", body: JSON.stringify({ semester, auto_cascade_from: startDateInput }) }); setMsg({ type: "success", text: r.message }); loadTab(); } catch (err: any) { setMsg({ type: "error", text: err.message }); } };
  const generateCalPdf = async () => { try { const r = await apiFetch(`/api/campus/calendar/generate-pdf?semester=${semester}`, { method: "POST" }); setMsg({ type: "success", text: r.message }); loadTab(); } catch (err: any) { setMsg({ type: "error", text: err.message }); } };
  const addHoliday = async (e: React.FormEvent) => { e.preventDefault(); try { const r = await apiFetch("/api/campus/holidays", { method: "POST", body: JSON.stringify({ date: hDate, name: hName, category: hCat }) }); setHName(""); setMsg({ type: "success", text: r.message }); loadTab(); } catch (err: any) { setMsg({ type: "error", text: err.message }); } };
  const removeHoliday = async (iso: string, name: string) => { try { const r = await apiFetch(`/api/campus/holidays?h_date=${encodeURIComponent(iso)}&name=${encodeURIComponent(name)}`, { method: "DELETE" }); setMsg({ type: "info", text: r.message }); loadTab(); } catch (err: any) { setMsg({ type: "error", text: err.message }); } };
  const bookFreeSlot = async (slot: any) => {
    if (!mkCourse.trim() || !mkTeacher.trim()) { setMsg({ type: "error", text: "Enter Course/Section and Teacher name above before clicking Book." }); return; }
    try { const r = await apiFetch("/api/campus/makeup-bookings", { method: "POST", body: JSON.stringify({ semester, week: slot.Week, date: slot.Date, day: slot.Day, time: slot.Time, room: slot.Room, department: user?.department && user.department !== "All" ? user.department : "Computing", course_section: mkCourse.trim(), teacher: mkTeacher.trim(), reason: "Makeup / Extra Class" }) }); setMsg({ type: "success", text: r.message }); loadTab(); } catch (err: any) { setMsg({ type: "error", text: err.message }); }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="Campus Resources & Academic Calendar"
        subtitle="Manage rooms/labs, faculty directory, auto-cascading semester calendar, Pakistan/Eid holidays & makeup bookings"
        backHref="/dashboard"
      />
      <TabsBar active={tab} onChange={setTab} tabs={[
        { id: "rooms", label: "Rooms & Labs", icon: <Building2 className="h-3.5 w-3.5" /> },
        { id: "faculty", label: "Faculty", icon: <Users className="h-3.5 w-3.5" /> },
        { id: "calendar", label: "Academic Calendar", icon: <Calendar className="h-3.5 w-3.5" /> },
        { id: "holidays", label: "PK Holidays", icon: <Sun className="h-3.5 w-3.5" /> },
        { id: "free", label: "Free Rooms & Makeup", icon: <DoorOpen className="h-3.5 w-3.5" /> },
      ]} />
      {msg && <Alert variant={msg.type}>{msg.text}</Alert>}

      {tab === "rooms" && (<div className="space-y-4">
        {isAdmin && (<Card><CardHeader><CardTitle>Add New Room / Lab / Studio</CardTitle></CardHeader><CardContent><form onSubmit={addRoom} className="grid grid-cols-1 sm:grid-cols-4 gap-3"><Input placeholder="Room Name (e.g. C-304)" value={rName} onChange={(e) => setRName(e.target.value)} required /><Select value={rType} onChange={(e) => setRType(e.target.value)}><option value="Lecture">Lecture</option><option value="Computer Lab">Computer Lab</option><option value="Science/Health Lab">Science/Health Lab</option><option value="Studio">Studio</option></Select><Input type="number" min={10} max={300} value={rCap} onChange={(e) => setRCap(Number(e.target.value))} /><Button type="submit" variant="gold"><Plus className="h-3.5 w-3.5" /> Add Room</Button></form></CardContent></Card>)}
        <Card><CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2"><CardTitle>Campus Room Inventory ({rooms.length})</CardTitle><div className="relative w-64"><Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-slate-400" /><Input className="pl-8" placeholder="Search room or type..." value={roomSearch} onChange={(e) => setRoomSearch(e.target.value)} /></div></CardHeader><CardContent className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">{rooms.filter((r) => !roomSearch.trim() || `${r.name} ${r.room_type}`.toLowerCase().includes(roomSearch.trim().toLowerCase())).map((r) => (<div key={r.name} className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-xs"><div><div className="font-bold text-iu-navy">{r.name}</div><div className="text-slate-500">{r.room_type} • Cap {r.capacity}</div></div>{isAdmin && <button type="button" onClick={() => removeRoom(r.name)} className="text-slate-400 hover:text-red-600 p-1"><Trash2 className="h-3.5 w-3.5" /></button>}</div>))}</CardContent></Card>
      </div>)}

      {tab === "faculty" && (<div className="space-y-4">
        <Card><CardHeader><CardTitle>Add Permanent or Visiting Faculty Member</CardTitle></CardHeader><CardContent><form onSubmit={addFaculty} className="grid grid-cols-1 sm:grid-cols-5 gap-3"><Select value={fDept} onChange={(e) => setFDept(e.target.value)} disabled={!isAdmin}>{["Computing","Business Administration","Pharmacy","Nursing","Allied Health Sciences","Social Sciences","Fashion and Design","Media Studies"].map((d) => <option key={d} value={d}>{d}</option>)}</Select><Select value={fType} onChange={(e) => setFType(e.target.value as any)}><option value="Visiting">Visiting Faculty</option><option value="Permanent">Permanent Faculty</option></Select><Input placeholder="Full Name" value={fName} onChange={(e) => setFName(e.target.value)} required /><Input type="email" placeholder="Email (optional)" value={fEmail} onChange={(e) => setFEmail(e.target.value)} /><Button type="submit" variant="gold"><Plus className="h-3.5 w-3.5" /> Add Faculty</Button></form></CardContent></Card>
        <Card><CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2"><CardTitle>Faculty Directory ({facultyRows.length})</CardTitle><div className="flex flex-wrap gap-2"><Select value={facTypeFilter} onChange={(e) => setFacTypeFilter(e.target.value)} className="w-36 h-9 text-xs"><option value="All">All Types</option><option value="Permanent">Permanent</option><option value="Visiting">Visiting</option></Select><div className="relative w-64"><Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-slate-400" /><Input className="pl-8" placeholder="Search teacher or dept..." value={facSearch} onChange={(e) => setFacSearch(e.target.value)} /></div></div></CardHeader><CardContent className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5 max-h-[500px] overflow-y-auto">{facultyRows.filter((row) => (facTypeFilter === "All" || (row.faculty_type || "Permanent") === facTypeFilter) && (!facSearch.trim() || `${row.teacher} ${row.department}`.toLowerCase().includes(facSearch.trim().toLowerCase()))).map((row, idx) => (<div key={idx} className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-xs"><div><div className="font-semibold text-iu-navy">{row.teacher}</div><div className="text-slate-500 flex items-center gap-1.5 mt-0.5"><span>{row.department}</span><Badge variant={row.faculty_type === "Visiting" ? "purple" : "secondary"} className="text-[10px]">{row.faculty_type || "Permanent"}</Badge></div></div><button type="button" onClick={() => removeFaculty(row.department, row.teacher)} className="text-slate-400 hover:text-red-600 p-1"><Trash2 className="h-3.5 w-3.5" /></button></div>))}</CardContent></Card>
      </div>)}

      {tab === "calendar" && calData && (<Card>
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
          <div><CardTitle>{semester} Academic Calendar Milestones (Auto-Cascading)</CardTitle><CardDescription>Changing semester start date automatically recalculates Midterms, Finals &amp; Result Dates</CardDescription></div>
          <div className="flex gap-2">{isAdmin && <Button size="sm" variant="gold" onClick={generateCalPdf}><FileText className="h-3.5 w-3.5" /> Generate Academic Calendar PDF</Button>}{calData.pdf_exists && <Button size="sm" variant="default" onClick={() => downloadAuthFile(`/api/campus/calendar/pdf?semester=${semester}`, `Iqra_University_${semester}_Academic_Calendar.pdf`).catch((e) => setMsg({ type: "error", text: e.message }))}>Download PDF</Button>}</div>
        </CardHeader>
        <CardContent className="space-y-4">
          {isAdmin && (<div className="flex flex-wrap items-end gap-3"><div><label className="mb-1 block text-xs font-semibold text-slate-600">Semester Teaching Start Date (Auto-Cascade)</label><Input type="date" value={startDateInput} onChange={(e) => setStartDateInput(e.target.value)} /></div><Button size="sm" onClick={cascadeCalendar}>Auto-Cascade &amp; Save</Button></div>)}
          <div className="overflow-x-auto"><table className="w-full text-left text-xs border-collapse"><thead><tr className="bg-iu-navy text-white"><th className="p-2">Week</th><th className="p-2">Monday</th><th className="p-2">Friday</th><th className="p-2">Pakistan Holidays</th><th className="p-2">Academic Status</th></tr></thead><tbody>{(calData.weeks || []).map((w: any, i: number) => (<tr key={i} className="border-b border-slate-100"><td className="p-2 font-bold text-iu-navy">{w.Week}</td><td className="p-2">{w.Monday}</td><td className="p-2">{w.Friday}</td><td className="p-2 text-amber-800 font-medium">{w.Pakistan_Holidays}</td><td className="p-2">{w.Academic_Status}</td></tr>))}</tbody></table></div>
        </CardContent>
      </Card>)}

      {tab === "holidays" && (<div className="space-y-4">
        {isAdmin && (<Card><CardHeader><CardTitle>Add Pakistan Public / Eid Holiday</CardTitle></CardHeader><CardContent><form onSubmit={addHoliday} className="grid grid-cols-1 sm:grid-cols-4 gap-3"><Input type="date" value={hDate} onChange={(e) => setHDate(e.target.value)} required /><Input placeholder="Holiday Name" value={hName} onChange={(e) => setHName(e.target.value)} required /><Select value={hCat} onChange={(e) => setHCat(e.target.value)}><option value="National Holiday">National Holiday</option><option value="Eid Holiday">Eid Holiday</option><option value="Islamic Holiday">Islamic Holiday</option></Select><Button type="submit" variant="gold"><Plus className="h-3.5 w-3.5" /> Add Holiday</Button></form></CardContent></Card>)}
        <Card><CardHeader><CardTitle>Gazetted Holidays ({holidays.length})</CardTitle></CardHeader><CardContent className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">{holidays.map((h, i) => (<div key={i} className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-xs"><div><div className="font-semibold text-iu-navy">{h.name}</div><div className="text-slate-500">{h.date} • {h.category}</div></div>{isAdmin && <button type="button" onClick={() => removeHoliday(h.date, h.name)} className="text-slate-400 hover:text-red-600 p-1"><Trash2 className="h-3.5 w-3.5" /></button>}</div>))}</CardContent></Card>
      </div>)}

      {tab === "free" && freeData && (<div className="space-y-4">
        <Card><CardHeader><CardTitle>Find Free Rooms &amp; Book Makeup Class ({semester})</CardTitle><CardDescription>Showing {freeData.total_free_slots} available slots on {freeDay}</CardDescription></CardHeader><CardContent className="space-y-3">
          <div className="grid grid-cols-1 sm:grid-cols-4 gap-3"><Select value={freeDay} onChange={(e) => setFreeDay(e.target.value)}>{["Monday","Tuesday","Wednesday","Thursday","Friday"].map((d) => <option key={d} value={d}>{d}</option>)}</Select><Input placeholder="Filter room or time..." value={freeSearch} onChange={(e) => setFreeSearch(e.target.value)} /><Input placeholder="Course & Section" value={mkCourse} onChange={(e) => setMkCourse(e.target.value)} /><Input placeholder="Teacher Name" value={mkTeacher} onChange={(e) => setMkTeacher(e.target.value)} /></div>
          <div className="max-h-72 overflow-y-auto grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2">{(freeData.free_slots || []).slice(0, 180).map((slot: any, idx: number) => (<div key={idx} className="flex items-center justify-between rounded border border-slate-200 px-3 py-2 text-xs"><div><div className="font-bold text-iu-navy">{slot.Room} ({slot.RoomType})</div><div className="text-slate-500">{slot.Time} • Cap {slot.Capacity}</div></div><Button size="sm" variant="outline" onClick={() => bookFreeSlot(slot)}>Book</Button></div>))}</div>
        </CardContent></Card>
        <Card><CardHeader><CardTitle>Approved Makeup Bookings ({(freeData.bookings || []).length})</CardTitle></CardHeader><CardContent className="space-y-2">{(freeData.bookings || []).length === 0 ? <p className="text-xs text-slate-400">No makeup classes booked for {semester}.</p> : (freeData.bookings || []).map((b: any, i: number) => (<div key={i} className="flex items-center justify-between rounded border border-slate-200 px-3 py-2 text-xs"><div><span className="font-bold text-iu-navy">{b.Course_Section}</span> — {b.Teacher} • <Badge variant="secondary">{b.Room}</Badge> ({b.Day}, {b.Date} {b.Time})</div><button type="button" onClick={() => apiFetch(`/api/campus/makeup-bookings/${i}?semester=${semester}`, { method: "DELETE" }).then(() => loadTab()).catch((e) => setMsg({ type: "error", text: e.message }))} className="text-slate-400 hover:text-red-600 p-1"><Trash2 className="h-3.5 w-3.5" /></button></div>))}</CardContent></Card>
      </div>)}
    </div>
  );
}
