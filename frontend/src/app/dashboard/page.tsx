"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  BookOpen,
  Building2,
  CalendarClock,
  ChevronDown,
  ChevronRight,
  ClipboardList,
  FileSpreadsheet,
  Globe,
  Shield,
  Users,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

export default function RegistrarDashboardPage() {
  const { user, isAdmin, semester } = useAuth();
  const [summary, setSummary] = useState<any>(null);
  const [matrixOpen, setMatrixOpen] = useState(false);

  useEffect(() => {
    apiFetch(`/api/admin/dashboard-summary?semester=${semester}`)
      .then(setSummary)
      .catch(() => {});
  }, [semester]);

  const confCount = summary?.confirmed_departments ?? 0;
  const totalDepts = summary?.departments_count ?? 8;
  const pubLive = Boolean(summary?.timetable_published);
  const pendingReqs = summary?.pending_requests ?? 0;

  const cards = [
    {
      href: "/dashboard/departments",
      title: "Departments & Degrees",
      desc: "Edit semester sections, courses & batch curriculum versions.",
      badge: `${totalDepts} DEPTS`,
      badgeVariant: "secondary" as const,
      btnLabel: "Open Departments",
      primary: true,
      icon: BookOpen,
      iconBg: "bg-slate-100 text-iu-navy",
      adminOnly: false,
    },
    {
      href: "/dashboard/timetable",
      title: isAdmin ? "Timetable Studio" : "Department Timetable",
      desc: isAdmin ? "Generate clash-free timetable, inspect weekly grid, reschedule & export." : "View weekly class grid, verify schedule & download Department Excel.",
      badge: semester.toUpperCase(),
      badgeVariant: "secondary" as const,
      btnLabel: "Open Timetable",
      primary: true,
      icon: CalendarClock,
      iconBg: "bg-amber-50 text-amber-700",
      adminOnly: false,
    },
    {
      href: "/dashboard/teachers",
      title: "Teacher Assignment",
      desc: "Assign permanent or visiting faculty (Max 4 courses/teacher, zero clashes).",
      badge: "MANUAL",
      badgeVariant: "secondary" as const,
      btnLabel: "Assign Teachers",
      primary: true,
      icon: Users,
      iconBg: "bg-emerald-50 text-emerald-700",
      adminOnly: false,
    },
    {
      href: "/dashboard/admin",
      title: "Publish Center",
      desc: "Control Timetable, Exams, Holidays & Student Notice visibility.",
      badge: pubLive ? "LIVE" : "HIDDEN",
      badgeVariant: pubLive ? ("success" as const) : ("gold" as const),
      btnLabel: "Open Publish Center",
      primary: true,
      icon: Globe,
      iconBg: "bg-amber-50 text-amber-700",
      adminOnly: true,
    },
    {
      href: "/dashboard/exams",
      title: "Exam Date Sheets",
      desc: "Holiday-aware Midterm & Final scheduler (max 2 papers/day cap).",
      badge: "ADMIN ONLY",
      badgeVariant: "secondary" as const,
      btnLabel: "Open Exams",
      primary: false,
      icon: FileSpreadsheet,
      iconBg: "bg-slate-100 text-iu-navy",
      adminOnly: true,
    },
    {
      href: "/dashboard/admin?tab=requests",
      title: "Staff Requests",
      desc: "Review, approve, reject, or delete timing change requests.",
      badge: `${pendingReqs} PENDING`,
      badgeVariant: pendingReqs > 0 ? ("gold" as const) : ("success" as const),
      btnLabel: "Review Requests",
      primary: false,
      icon: ClipboardList,
      iconBg: "bg-emerald-50 text-emerald-700",
      adminOnly: false,
    },
    {
      href: "/dashboard/campus",
      title: "Rooms, Faculty & Makeup",
      desc: "Manage rooms/labs, faculty directory & free-room bookings.",
      badge: `${summary?.total_rooms ?? 83} ROOMS`,
      badgeVariant: "secondary" as const,
      btnLabel: "Open Campus",
      primary: false,
      icon: Building2,
      iconBg: "bg-slate-100 text-iu-navy",
      adminOnly: false,
    },
    {
      href: "/dashboard/admin?tab=users",
      title: "Admin & Governance",
      desc: "Academic Calendar PDF, Pakistan Holidays, Security & Archive.",
      badge: "ADMIN",
      badgeVariant: "secondary" as const,
      btnLabel: "Open Admin",
      primary: false,
      icon: Shield,
      iconBg: "bg-slate-100 text-iu-navy",
      adminOnly: true,
    },
  ].filter((c) => !c.adminOnly || isAdmin);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-iu-navy">
          {isAdmin ? "Registrar Dashboard" : `${user?.department} Workspace`} — {semester} Semester
        </h1>
      </div>

      {/* 4 KPI Strip with Colored Top Accents */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="rounded-xl border border-slate-200 border-t-[3px] border-t-blue-600 bg-white p-4 shadow-sm">
          <div className="text-[10px] font-bold uppercase tracking-wider text-slate-500">CONFIRMED DEPTS</div>
          <div className="mt-1 text-2xl font-bold text-iu-navy">{confCount} / {totalDepts}</div>
          <div className="mt-0.5 text-xs text-slate-500">{semester} readiness</div>
        </div>
        <div className="rounded-xl border border-slate-200 border-t-[3px] border-t-iu-gold bg-white p-4 shadow-sm">
          <div className="text-[10px] font-bold uppercase tracking-wider text-slate-500">STUDENT PORTAL</div>
          <div className="mt-1 text-2xl font-bold text-iu-navy">{pubLive ? "PUBLISHED" : "DRAFT"}</div>
          <div className="mt-0.5 text-xs text-slate-500">Publish Center</div>
        </div>
        <div className="rounded-xl border border-slate-200 border-t-[3px] border-t-slate-400 bg-white p-4 shadow-sm">
          <div className="text-[10px] font-bold uppercase tracking-wider text-slate-500">PENDING REQUESTS</div>
          <div className="mt-1 text-2xl font-bold text-iu-navy">{pendingReqs}</div>
          <div className="mt-0.5 text-xs text-slate-500">HOD &amp; Manager queue</div>
        </div>
        <div className="rounded-xl border border-slate-200 border-t-[3px] border-t-emerald-600 bg-white p-4 shadow-sm">
          <div className="text-[10px] font-bold uppercase tracking-wider text-slate-500">CAMPUS INVENTORY</div>
          <div className="mt-1 text-2xl font-bold text-iu-navy">{summary?.total_rooms ?? 83} Rooms</div>
          <div className="mt-0.5 text-xs text-slate-500">
            {summary?.total_faculty ?? 364} Faculty • {summary?.total_active_sections ?? 0} Sections
          </div>
        </div>
      </div>

      {/* 8-Card Action Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {cards.map((c) => {
          const Icon = c.icon;
          return (
            <div
              key={c.title}
              className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-4 shadow-sm hover:border-iu-gold/70 transition-colors"
            >
              <div>
                <div className="flex items-center justify-between mb-3">
                  <div className={`flex h-9 w-9 items-center justify-center rounded-lg ${c.iconBg}`}>
                    <Icon className="h-4 w-4" />
                  </div>
                  <Badge variant={c.badgeVariant} className="text-[10px] uppercase tracking-wide">
                    {c.badge}
                  </Badge>
                </div>
                <h3 className="text-sm font-bold text-iu-navy">{c.title}</h3>
                <p className="mt-1 text-xs text-slate-500 leading-relaxed">{c.desc}</p>
              </div>
              <div className="mt-4">
                <Link href={c.href}>
                  <Button
                    variant={c.primary ? "default" : "outline"}
                    size="sm"
                    className="w-full h-9 text-xs font-semibold"
                  >
                    {c.btnLabel}
                  </Button>
                </Link>
              </div>
            </div>
          );
        })}
      </div>

      {/* Expandable Department Readiness Matrix */}
      <div className="rounded-xl border border-slate-200 bg-white shadow-sm overflow-hidden">
        <button
          type="button"
          onClick={() => setMatrixOpen((v) => !v)}
          className="flex w-full items-center justify-between px-4 py-3 text-left text-xs font-semibold text-iu-navy hover:bg-slate-50"
        >
          <span className="flex items-center gap-2">
            {matrixOpen ? <ChevronDown className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}
            Department Readiness Matrix — {semester} Semester ({confCount}/{totalDepts} Confirmed)
          </span>
        </button>
        {matrixOpen && (
          <div className="border-t border-slate-200 overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="bg-slate-100 text-iu-navy">
                  <th className="p-2.5">Department</th>
                  <th className="p-2.5">Degrees Confirmed</th>
                  <th className="p-2.5">Active Sections</th>
                  <th className="p-2.5">Status</th>
                </tr>
              </thead>
              <tbody>
                {(summary?.department_matrix || []).map((row: any) => (
                  <tr key={row.department} className="border-t border-slate-100">
                    <td className="p-2.5 font-semibold text-iu-navy">{row.department}</td>
                    <td className="p-2.5">{row.confirmed_degrees} / {row.degrees}</td>
                    <td className="p-2.5">{row.active_sections}</td>
                    <td className="p-2.5">
                      <Badge variant={row.confirmed ? "success" : "gold"}>
                        {row.confirmed ? "CONFIRMED" : "PENDING"}
                      </Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
