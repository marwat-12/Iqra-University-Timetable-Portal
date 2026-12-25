"use client";

import React, { useEffect, useState, useCallback } from "react";
import {
  Archive,
  Check,
  ClipboardList,
  Globe,
  Loader2,
  Plus,
  SearchCheck,
  Shield,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { TabsBar } from "@/components/ui/tabs";
import { Alert } from "@/components/ui/alert";
import { Dialog } from "@/components/ui/dialog";

const DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"];
const BLOCK_OPTIONS = [
  { id: 1, label: "Block 1 (08:00 - 09:30)" },
  { id: 2, label: "Block 2 (09:35 - 11:05)" },
  { id: 3, label: "Block 3 (11:10 - 12:40)" },
  { id: 4, label: "Block 4 (01:15 - 02:45)" },
  { id: 5, label: "Block 5 (02:50 - 04:20)" },
  { id: 6, label: "Block 6 (04:25 - 05:55)" },
  { id: 7, label: "Block 7 (06:00 - 09:00 PM - PhD)" },
];

export default function AdminWorkspacePage() {
  const { user, isAdmin, semester } = useAuth();
  const [tab, setTab] = useState(isAdmin ? "publish" : "requests");

  useEffect(() => {
    if (typeof window === "undefined") return;
    const qp = new URLSearchParams(window.location.search).get("tab");
    if (qp === "requests") setTab("requests");
    else if (isAdmin && (qp === "publish" || qp === "users" || qp === "archives")) setTab(qp);
  }, [isAdmin]);
  const [msg, setMsg] = useState<{ type: "success" | "error" | "info"; text: string } | null>(null);

  // Publish
  const [pubData, setPubData] = useState<any>(null);
  const [annTitle, setAnnTitle] = useState("");
  const [annBody, setAnnBody] = useState("");

  // Requests (Structured with live schedule picker!)
  const [requests, setRequests] = useState<any[]>([]);
  const [activeClasses, setActiveClasses] = useState<any[]>([]);
  const [reqType, setReqType] = useState("Teacher Timing Change");
  const [selectedClassIdx, setSelectedClassIdx] = useState<string>("");
  const [classPickerSearch, setClassPickerSearch] = useState<string>("");
  const [reqTarget, setReqTarget] = useState("");
  const [desiredDay, setDesiredDay] = useState<string>("");
  const [desiredBlock, setDesiredBlock] = useState<string>("");
  const [reqChange, setReqChange] = useState("");
  const [reqReason, setReqReason] = useState("");

  // Feasibility & Auto-Adjust Modal (Admin)
  const [analyzeReq, setAnalyzeReq] = useState<any>(null);
  const [analyzing, setAnalyzing] = useState(false);
  const [analysis, setAnalysis] = useState<any>(null);
  const [applying, setApplying] = useState(false);

  // Users & Audit
  const [usersData, setUsersData] = useState<any>({ users: [], audit_log: [] });
  const [uName, setUName] = useState("");
  const [uFull, setUFull] = useState("");
  const [uPass, setUPass] = useState("");
  const [uRole, setURole] = useState("HOD");
  const [uDept, setUDept] = useState("Computing");

  // Archives
  const [archives, setArchives] = useState<any[]>([]);
  const [arcLabel, setArcLabel] = useState("");

  const loadTab = useCallback(async () => {
    try {
      if (tab === "publish" && isAdmin) {
        const res = await apiFetch("/api/admin/publish/state");
        setPubData(res);
        setAnnTitle(res.state?.announcement_title || "");
        setAnnBody(res.state?.announcement_body || "");
      } else if (tab === "requests") {
        const [reqRes, ttRes] = await Promise.all([
          apiFetch("/api/admin/requests"),
          apiFetch(`/api/timetable/active?semester=${semester}`).catch(() => ({ generated: false, records: [] })),
        ]);
        setRequests(reqRes.requests || []);
        setActiveClasses(ttRes.records || []);
      } else if (tab === "users" && isAdmin) {
        setUsersData(await apiFetch("/api/admin/users"));
      } else if (tab === "archives" && isAdmin) {
        setArchives((await apiFetch("/api/admin/archives")).archives || []);
      }
    } catch (e: any) {
      setMsg({ type: "error", text: e.message });
    }
  }, [tab, isAdmin, semester]);

  useEffect(() => {
    loadTab();
  }, [loadTab]);

  const togglePublish = async (target: string, publish: boolean) => {
    try {
      const r = await apiFetch("/api/admin/publish/action", {
        method: "POST",
        body: JSON.stringify({ semester, target, publish }),
      });
      setMsg({ type: "success", text: r.message });
      loadTab();
    } catch (e: any) {
      setMsg({ type: "error", text: e.message });
    }
  };

  const saveAnnouncement = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const r = await apiFetch("/api/admin/publish/announcement", {
        method: "POST",
        body: JSON.stringify({ title: annTitle, body: annBody }),
      });
      setMsg({ type: "success", text: r.message });
      loadTab();
    } catch (err: any) {
      setMsg({ type: "error", text: err.message });
    }
  };

  const submitRequest = async (e: React.FormEvent) => {
    e.preventDefault();
    const chosen = selectedClassIdx !== "" ? activeClasses.find((c) => String(c.index) === selectedClassIdx) : null;
    const autoTarget = chosen
      ? `${chosen.course_code} (${chosen.section}) — ${chosen.teacher} [${chosen.day} ${chosen.time}]`
      : reqTarget;
    const autoChange =
      reqChange.trim() ||
      (desiredDay !== "" || desiredBlock !== ""
        ? `Move to ${desiredDay !== "" ? DAY_NAMES[Number(desiredDay)] : "any day"} ${
            desiredBlock !== "" ? BLOCK_OPTIONS.find((b) => b.id === Number(desiredBlock))?.label || "" : ""
          }`.trim()
        : "Schedule adjustment requested");

    try {
      await apiFetch("/api/admin/requests", {
        method: "POST",
        body: JSON.stringify({
          req_type: reqType,
          department: chosen?.department || (user?.department && user.department !== "All" ? user.department : "Computing"),
          semester,
          target: autoTarget,
          requested_change: autoChange,
          reason: reqReason,
          session_index: chosen ? chosen.index : null,
          course_code: chosen ? chosen.course_code : null,
          section: chosen ? chosen.section : null,
          student_group: chosen ? chosen.student_group : null,
          desired_day: desiredDay !== "" ? Number(desiredDay) : null,
          desired_block: desiredBlock !== "" ? Number(desiredBlock) : null,
        }),
      });
      setSelectedClassIdx("");
      setReqTarget("");
      setDesiredDay("");
      setDesiredBlock("");
      setReqChange("");
      setReqReason("");
      setMsg({ type: "success", text: "Change request submitted to Admin for feasibility check & approval." });
      loadTab();
    } catch (err: any) {
      setMsg({ type: "error", text: err.message });
    }
  };

  const openFeasibilityModal = async (req: any) => {
    setAnalyzeReq(req);
    setAnalyzing(true);
    setAnalysis(null);
    try {
      const res = await apiFetch(`/api/admin/requests/${req.id}/analyze`, { method: "POST" });
      setAnalysis(res);
    } catch (e: any) {
      setMsg({ type: "error", text: e.message });
      setAnalyzeReq(null);
    } finally {
      setAnalyzing(false);
    }
  };

  const applySuggestedSlot = async (mv: any) => {
    if (!analyzeReq || analysis?.primary_index === undefined) return;
    setApplying(true);
    try {
      const res = await apiFetch(`/api/admin/requests/${analyzeReq.id}/approve-and-apply`, {
        method: "POST",
        body: JSON.stringify({
          session_index: analysis.primary_index,
          new_day: mv.day_idx,
          new_start_block: mv.start_block,
          new_room: mv.room,
          admin_note: "Approved & adjusted in timetable",
        }),
      });
      setMsg({ type: "success", text: res.message });
      setAnalyzeReq(null);
      loadTab();
    } catch (e: any) {
      setMsg({ type: "error", text: e.message });
    } finally {
      setApplying(false);
    }
  };

  const applySuggestedTeacher = async (tname: string) => {
    if (!analyzeReq || analysis?.primary_index === undefined) return;
    setApplying(true);
    try {
      const res = await apiFetch(`/api/admin/requests/${analyzeReq.id}/approve-and-apply`, {
        method: "POST",
        body: JSON.stringify({
          session_index: analysis.primary_index,
          new_teacher: tname,
          admin_note: `Approved & assigned ${tname}`,
        }),
      });
      setMsg({ type: "success", text: res.message });
      setAnalyzeReq(null);
      loadTab();
    } catch (e: any) {
      setMsg({ type: "error", text: e.message });
    } finally {
      setApplying(false);
    }
  };

  const reviewRequest = async (reqId: string, status: "Approved" | "Rejected") => {
    try {
      const r = await apiFetch(`/api/admin/requests/${reqId}`, {
        method: "PATCH",
        body: JSON.stringify({ status, admin_note: `${status} by Admin` }),
      });
      setMsg({ type: "success", text: r.message });
      loadTab();
    } catch (err: any) {
      setMsg({ type: "error", text: err.message });
    }
  };

  const createUser = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const r = await apiFetch("/api/admin/users", {
        method: "POST",
        body: JSON.stringify({
          username: uName,
          full_name: uFull,
          password: uPass,
          role: uRole,
          department: uDept,
        }),
      });
      setUName("");
      setUFull("");
      setUPass("");
      setMsg({ type: "success", text: r.message });
      loadTab();
    } catch (err: any) {
      setMsg({ type: "error", text: err.message });
    }
  };

  const termPub = pubData?.state?.terms?.[semester] || {};
  const termAvail = pubData?.availability?.[semester] || {};

  return (
    <div className="space-y-5">
      <PageHeader
        title={isAdmin ? "Admin Governance & Publish Center" : "Department Change Requests"}
        subtitle="Control Student Portal visibility, review & auto-adjust HOD/Manager timing requests, manage staff accounts & archives"
        backHref="/dashboard"
      />

      <TabsBar
        active={tab}
        onChange={setTab}
        tabs={[
          ...(isAdmin ? [{ id: "publish", label: "Publish Center", icon: <Globe className="h-3.5 w-3.5" /> }] : []),
          { id: "requests", label: "Change Requests", icon: <ClipboardList className="h-3.5 w-3.5" /> },
          ...(isAdmin ? [{ id: "users", label: "Users & Audit", icon: <Shield className="h-3.5 w-3.5" /> }] : []),
          ...(isAdmin ? [{ id: "archives", label: "Term Archives", icon: <Archive className="h-3.5 w-3.5" /> }] : []),
        ]}
      />

      {msg && <Alert variant={msg.type}>{msg.text}</Alert>}

      {/* PUBLISH CENTER */}
      {tab === "publish" && isAdmin && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          <Card>
            <CardHeader>
              <CardTitle>Student Portal Publication Controls — {semester}</CardTitle>
              <CardDescription>Nothing is visible on the Student Portal until explicitly published</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              {[
                { key: "timetable", label: "Class Timetable & Daily Classes", pub: termPub.timetable_published, ready: termAvail.timetable_ready },
                { key: "midterm", label: "Midterm Exam Date Sheet", pub: termPub.midterm_published, ready: termAvail.midterm_ready },
                { key: "final", label: "Final Exam Date Sheet", pub: termPub.final_published, ready: termAvail.final_ready },
                { key: "calendar", label: "Official Academic Calendar PDF", pub: termPub.calendar_published, ready: termAvail.calendar_ready },
              ].map((item) => (
                <div key={item.key} className="flex items-center justify-between rounded-lg border border-slate-200 p-3">
                  <div>
                    <div className="font-semibold text-iu-navy">{item.label}</div>
                    <div className="mt-0.5 flex gap-2">
                      <Badge variant={item.pub ? "success" : "secondary"}>{item.pub ? "Published Live" : "Draft / Hidden"}</Badge>
                      {!item.ready && <Badge variant="destructive">Generate First</Badge>}
                    </div>
                  </div>
                  {item.pub ? (
                    <Button size="sm" variant="outline" onClick={() => togglePublish(item.key, false)}>Unpublish</Button>
                  ) : (
                    <Button size="sm" variant="gold" disabled={!item.ready} onClick={() => togglePublish(item.key, true)}>Publish Live</Button>
                  )}
                </div>
              ))}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Public Portal Announcement</CardTitle>
              <CardDescription>Displayed to students before schedules are published</CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={saveAnnouncement} className="space-y-3">
                <Input value={annTitle} onChange={(e) => setAnnTitle(e.target.value)} required />
                <textarea rows={5} value={annBody} onChange={(e) => setAnnBody(e.target.value)} className="w-full rounded-md border border-slate-300 p-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-iu-navy" required />
                <Button type="submit" size="sm">Update Announcement</Button>
              </form>
            </CardContent>
          </Card>
        </div>
      )}

      {/* CHANGE REQUESTS QUEUE WITH SMART FEASIBILITY CHECK & AUTO-ADJUST */}
      {tab === "requests" && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          <Card>
            <CardHeader>
              <CardTitle>Submit Timing / Teacher Request</CardTitle>
              <CardDescription>Select a scheduled class so Admin can instantly check clash-free slot possibilities</CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={submitRequest} className="space-y-3 text-xs">
                <div>
                  <label className="mb-1 block font-semibold text-slate-600">Request Type</label>
                  <Select value={reqType} onChange={(e) => setReqType(e.target.value)}>
                    <option value="Teacher Timing Change">Teacher Timing Change</option>
                    <option value="Course Timing Change">Course Timing Change</option>
                    <option value="Teacher Replacement">Teacher Replacement</option>
                    <option value="Section Count Adjustment">Section Count Adjustment</option>
                  </Select>
                </div>

                {activeClasses.length > 0 && (
                  <div className="space-y-1.5">
                    <label className="block font-semibold text-slate-600">Find &amp; Select Scheduled Class ({activeClasses.length} total)</label>
                    <Input
                      placeholder="Filter classes by course, section, room or teacher..."
                      value={classPickerSearch}
                      onChange={(e) => setClassPickerSearch(e.target.value)}
                    />
                    <Select
                      value={selectedClassIdx}
                      onChange={(e) => {
                        setSelectedClassIdx(e.target.value);
                        const found = activeClasses.find((c) => String(c.index) === e.target.value);
                        if (found) {
                          setReqTarget(`${found.course_code} (${found.section}) — ${found.teacher}`);
                        }
                      }}
                    >
                      <option value="">— Choose matching class from {semester} schedule —</option>
                      {activeClasses
                        .filter((c) => {
                          const q = classPickerSearch.trim().toLowerCase();
                          if (!q) return true;
                          return `${c.course_code} ${c.course} ${c.section} ${c.room} ${c.teacher} ${c.day}`.toLowerCase().includes(q);
                        })
                        .slice(0, 250)
                        .map((c) => (
                          <option key={c.index} value={String(c.index)}>
                            {c.course_code} ({c.section}) • {c.day} {c.time} • {c.room} • {c.teacher}
                          </option>
                        ))}
                    </Select>
                  </div>
                )}

                <div>
                  <label className="mb-1 block font-semibold text-slate-600">Target Course / Teacher</label>
                  <Input
                    placeholder="e.g. CSC111 (BSCS S1-A) — Dr. Ali"
                    value={reqTarget}
                    onChange={(e) => setReqTarget(e.target.value)}
                    required={!selectedClassIdx}
                  />
                </div>

                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="mb-1 block font-semibold text-slate-600">Preferred Day</label>
                    <Select value={desiredDay} onChange={(e) => setDesiredDay(e.target.value)}>
                      <option value="">Any Day</option>
                      {DAY_NAMES.map((dn, idx) => <option key={dn} value={String(idx)}>{dn}</option>)}
                    </Select>
                  </div>
                  <div>
                    <label className="mb-1 block font-semibold text-slate-600">Preferred Time</label>
                    <Select value={desiredBlock} onChange={(e) => setDesiredBlock(e.target.value)}>
                      <option value="">Any Slot</option>
                      {BLOCK_OPTIONS.map((b) => <option key={b.id} value={String(b.id)}>{b.label}</option>)}
                    </Select>
                  </div>
                </div>

                <div>
                  <label className="mb-1 block font-semibold text-slate-600">Requested Change Details</label>
                  <Input
                    placeholder="e.g. Move to Wednesday 09:35 or swap teacher"
                    value={reqChange}
                    onChange={(e) => setReqChange(e.target.value)}
                    required={desiredDay === "" && desiredBlock === ""}
                  />
                </div>

                <div>
                  <label className="mb-1 block font-semibold text-slate-600">Reason</label>
                  <Input placeholder="e.g. Faculty availability conflict" value={reqReason} onChange={(e) => setReqReason(e.target.value)} required />
                </div>

                <Button type="submit" variant="gold" className="w-full">Submit Request</Button>
              </form>
            </CardContent>
          </Card>

          <Card className="lg:col-span-2">
            <CardHeader>
              <CardTitle>Change Request Queue ({requests.length})</CardTitle>
              <CardDescription>
                {isAdmin
                  ? "Click 'Check & Adjust' to verify clash-free slot availability and apply approved changes directly to the live timetable"
                  : "Track approval status of your department's requests"}
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-2.5">
              {requests.length === 0 ? (
                <p className="text-xs text-slate-400">No change requests logged.</p>
              ) : (
                requests.map((r) => (
                  <div key={r.id} className="rounded-lg border border-slate-200 p-3.5 text-xs flex flex-wrap items-center justify-between gap-3">
                    <div className="min-w-0 flex-1">
                      <div className="font-bold text-iu-navy">{r.id} • {r.type} ({r.department})</div>
                      <div className="text-slate-800 mt-0.5">
                        <strong>{r.details?.target}</strong> → {r.details?.requested_change}
                      </div>
                      <div className="text-slate-500 mt-0.5">
                        Reason: {r.reason} • By {r.submitted_by} ({r.created_at})
                      </div>
                      {r.admin_note && (
                        <div className="mt-1 text-[11px] font-medium text-emerald-700">
                          Registrar Note: {r.admin_note}
                        </div>
                      )}
                    </div>
                    <div className="flex flex-wrap items-center gap-1.5 shrink-0">
                      <Badge variant={r.status === "Approved" ? "success" : r.status === "Rejected" ? "destructive" : "gold"}>
                        {r.status}
                      </Badge>
                      {isAdmin && r.status === "Pending" && (
                        <>
                          <Button size="sm" variant="gold" className="h-7 px-2.5 text-xs" onClick={() => openFeasibilityModal(r)}>
                            <SearchCheck className="h-3.5 w-3.5" /> Check &amp; Adjust
                          </Button>
                          <Button size="sm" variant="outline" className="h-7 px-2" title="Approve note only" onClick={() => reviewRequest(r.id, "Approved")}>
                            <Check className="h-3.5 w-3.5 text-emerald-600" />
                          </Button>
                          <Button size="sm" variant="outline" className="h-7 px-2" title="Reject request" onClick={() => reviewRequest(r.id, "Rejected")}>
                            <X className="h-3.5 w-3.5 text-red-600" />
                          </Button>
                        </>
                      )}
                      <button
                        type="button"
                        onClick={() =>
                          apiFetch(`/api/admin/requests/${r.id}`, { method: "DELETE" })
                            .then(() => loadTab())
                            .catch((e) => setMsg({ type: "error", text: e.message }))
                        }
                        className="text-slate-400 hover:text-red-600 p-1"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </div>
      )}

      {/* USERS & AUDIT */}
      {tab === "users" && isAdmin && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          <div className="space-y-4">
            <Card>
              <CardHeader><CardTitle>Create Staff Account</CardTitle></CardHeader>
              <CardContent>
                <form onSubmit={createUser} className="grid grid-cols-2 gap-2.5 text-xs">
                  <Input placeholder="Username" value={uName} onChange={(e) => setUName(e.target.value)} required />
                  <Input placeholder="Full Name" value={uFull} onChange={(e) => setUFull(e.target.value)} required />
                  <Input type="password" placeholder="Strong Password (8+ chars, Aa1)" value={uPass} onChange={(e) => setUPass(e.target.value)} required />
                  <Select value={uRole} onChange={(e) => setURole(e.target.value)}>
                    <option value="HOD">HOD</option>
                    <option value="Manager">Manager</option>
                    <option value="Admin">Admin</option>
                  </Select>
                  <Select className="col-span-2" value={uDept} onChange={(e) => setUDept(e.target.value)}>
                    {["Computing", "Business Administration", "Pharmacy", "Nursing", "Allied Health Sciences", "Social Sciences", "Fashion and Design", "Media Studies"].map((d) => (
                      <option key={d} value={d}>{d}</option>
                    ))}
                  </Select>
                  <Button type="submit" variant="gold" className="col-span-2"><Plus className="h-3.5 w-3.5" /> Create Account</Button>
                </form>
              </CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle>Active Staff Accounts ({usersData.users.length})</CardTitle></CardHeader>
              <CardContent className="space-y-2">
                {usersData.users.map((u: any) => (
                  <div key={u.username} className="flex items-center justify-between rounded border border-slate-200 px-3 py-2 text-xs">
                    <div>
                      <span className="font-bold text-iu-navy">{u.username}</span> ({u.full_name}) • <Badge variant="secondary">{u.role}</Badge> {u.department}
                    </div>
                    {u.username !== "admin" && (
                      <button type="button" onClick={() => apiFetch(`/api/admin/users/${u.username}`, { method: "DELETE" }).then(() => loadTab()).catch((e) => setMsg({ type: "error", text: e.message }))} className="text-slate-400 hover:text-red-600 p-1">
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    )}
                  </div>
                ))}
              </CardContent>
            </Card>
          </div>
          <Card>
            <CardHeader>
              <CardTitle>Security Audit Log</CardTitle>
              <CardDescription>Recent login attempts, lockouts, and governance actions</CardDescription>
            </CardHeader>
            <CardContent className="max-h-[460px] overflow-y-auto space-y-1 font-mono text-[11px] text-slate-600">
              {(usersData.audit_log || []).map((ln: string, idx: number) => (
                <div key={idx} className="rounded bg-slate-50 px-2 py-1 border border-slate-100">{ln}</div>
              ))}
            </CardContent>
          </Card>
        </div>
      )}

      {/* ARCHIVES */}
      {tab === "archives" && isAdmin && (
        <Card>
          <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle>Term Schedule Archives</CardTitle>
              <CardDescription>Snapshot history of finalized Fall, Spring &amp; Summer timetables</CardDescription>
            </div>
            <div className="flex gap-2">
              <Input placeholder="Snapshot Label" value={arcLabel} onChange={(e) => setArcLabel(e.target.value)} className="w-60" />
              <Button size="sm" variant="gold" onClick={() => apiFetch(`/api/admin/archives?semester=${semester}&label=${encodeURIComponent(arcLabel || `${semester} Snapshot`)}`, { method: "POST" }).then(() => { setArcLabel(""); loadTab(); }).catch((e) => setMsg({ type: "error", text: e.message }))}>
                Save Snapshot
              </Button>
            </div>
          </CardHeader>
          <CardContent className="space-y-2">
            {archives.length === 0 ? (
              <p className="text-xs text-slate-400">No term archive snapshots saved yet.</p>
            ) : (
              archives.map((a, i) => (
                <div key={i} className="flex items-center justify-between rounded border border-slate-200 px-3 py-2 text-xs">
                  <div>
                    <span className="font-bold text-iu-navy">{a.label}</span> ({a.semester}) — Saved {a.saved_at} by {a.saved_by}
                  </div>
                  <button type="button" onClick={() => apiFetch(`/api/admin/archives/${i}`, { method: "DELETE" }).then(() => loadTab()).catch((e) => setMsg({ type: "error", text: e.message }))} className="text-slate-400 hover:text-red-600 p-1">
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      )}

      {/* SMART FEASIBILITY CHECK & AUTO-ADJUST MODAL */}
      <Dialog
        open={Boolean(analyzeReq)}
        onClose={() => setAnalyzeReq(null)}
        title={analyzeReq ? `Feasibility & Adjustment — ${analyzeReq.id}` : ""}
        description={analyzeReq ? `${analyzeReq.details?.target} → ${analyzeReq.details?.requested_change}` : ""}
        className="max-w-2xl"
      >
        {analyzing ? (
          <div className="flex items-center justify-center py-10 text-xs text-slate-500">
            <Loader2 className="h-4 w-4 animate-spin mr-2" /> Checking timetable slots, rooms &amp; teacher availability...
          </div>
        ) : analysis ? (
          <div className="space-y-4 text-xs">
            <Alert variant={analysis.direct_match ? "success" : analysis.feasible ? "info" : "warning"}>
              <div className="font-semibold flex items-center gap-1.5">
                <Sparkles className="h-4 w-4 shrink-0" />
                <span>{analysis.summary}</span>
              </div>
            </Alert>

            {analysis.direct_match && (
              <div className="rounded-lg border-2 border-emerald-400 bg-emerald-50 p-3 flex items-center justify-between gap-2">
                <div>
                  <div className="font-bold text-emerald-900">Exact Requested Slot Available (0 Clashes)</div>
                  <div className="text-emerald-800">
                    {analysis.direct_match.day} • {analysis.direct_match.time} • Room {analysis.direct_match.room}
                  </div>
                </div>
                <Button variant="gold" size="sm" disabled={applying} onClick={() => applySuggestedSlot(analysis.direct_match)}>
                  Approve &amp; Apply Now
                </Button>
              </div>
            )}

            {(analysis.suggested_slots || []).length > 0 && (
              <div className="space-y-2">
                <div className="font-bold text-iu-navy">
                  Clash-Free Timetable Adjustment Possibilities ({analysis.suggested_slots.length})
                </div>
                <div className="max-h-48 overflow-y-auto space-y-1.5 pr-1">
                  {analysis.suggested_slots.map((mv: any, i: number) => (
                    <div key={i} className="flex items-center justify-between rounded border border-slate-200 px-3 py-2 hover:bg-slate-50">
                      <div>
                        <span className="font-semibold text-iu-navy">{mv.day} • {mv.time}</span>
                        <span className="text-slate-500 ml-2">Room {mv.room} (Cap {mv.capacity})</span>
                      </div>
                      <Button size="sm" variant="outline" disabled={applying} onClick={() => applySuggestedSlot(mv)}>
                        Approve &amp; Move Here
                      </Button>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {(analysis.suggested_teachers || []).length > 0 && (
              <div className="space-y-2">
                <div className="font-bold text-iu-navy">
                  Available Clash-Free Faculty Within Max-4 Cap ({analysis.suggested_teachers.length})
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {analysis.suggested_teachers.map((t: any) => (
                    <Button
                      key={t.name}
                      size="sm"
                      variant="outline"
                      disabled={applying}
                      onClick={() => applySuggestedTeacher(t.name)}
                    >
                      Assign {t.name} ({t.current_courses}/4)
                    </Button>
                  ))}
                </div>
              </div>
            )}
          </div>
        ) : null}
      </Dialog>
    </div>
  );
}
