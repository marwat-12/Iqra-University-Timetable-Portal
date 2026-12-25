"use client";

import React, { useState, useRef, useEffect } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  LayoutDashboard,
  BookOpen,
  CalendarClock,
  Users,
  FileSpreadsheet,
  Building2,
  ShieldCheck,
  LogOut,
  Globe,
  ChevronDown,
  Menu,
  X,
} from "lucide-react";
import { useAuth } from "@/lib/auth-context";
import { cn } from "@/lib/utils";

export function TopNav() {
  const pathname = usePathname();
  const router = useRouter();
  const { user, isAdmin, semester, setSemester, logout } = useAuth();
  const [moreOpen, setMoreOpen] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const moreRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const onDocClick = (e: MouseEvent) => {
      if (moreRef.current && !moreRef.current.contains(e.target as Node)) {
        setMoreOpen(false);
      }
    };
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, []);

  useEffect(() => {
    setMoreOpen(false);
    setMobileOpen(false);
  }, [pathname]);

  const primaryItems = [
    { href: "/dashboard", label: "Home", icon: LayoutDashboard },
    { href: "/dashboard/departments", label: "Departments", icon: BookOpen },
    { href: "/dashboard/timetable", label: "Timetable", icon: CalendarClock },
    { href: "/dashboard/teachers", label: "Teachers", icon: Users },
  ];

  const secondaryItems = [
    ...(isAdmin
      ? [{ href: "/dashboard/exams", label: "Examination Date Sheets", desc: "Midterm & Final scheduling", icon: FileSpreadsheet }]
      : []),
    { href: "/dashboard/campus", label: "Campus & Academic Calendar", desc: "Rooms, Faculty, Holidays & PDF", icon: Building2 },
    {
      href: "/dashboard/admin",
      label: isAdmin ? "Publish Center & Governance" : "Change Requests",
      desc: isAdmin ? "Publish live, review requests & users" : "Submit timing / teacher requests",
      icon: ShieldCheck,
    },
    { href: "/", label: "Open Student Portal", desc: "Public timetable & date sheets view", icon: Globe },
  ];

  const isSecondaryActive = secondaryItems.some(
    (item) => item.href !== "/" && pathname.startsWith(item.href)
  );

  return (
    <header className="sticky top-0 z-40 w-full border-b-[3px] border-iu-gold bg-iu-navy text-white shadow-lg">
      <div className="mx-auto flex h-[72px] max-w-[1440px] items-center justify-between gap-4 px-4 sm:px-6">
        {/* Left: Official Logo + Campus Title */}
        <Link href="/dashboard" className="flex items-center gap-3.5 shrink-0 group">
          <div className="flex h-11 items-center rounded-lg bg-white px-3 py-1.5 shadow-sm">
            <img
              src="/iu_logo.png"
              alt="Iqra University"
              className="h-8 w-auto object-contain"
            />
          </div>
          <div className="hidden sm:flex flex-col leading-tight border-l border-white/15 pl-3.5">
            <span className="text-sm font-bold tracking-wider text-white group-hover:text-amber-200 transition-colors">
              IQRA UNIVERSITY
            </span>
            <span className="text-[11px] font-medium text-amber-300/95">
              H-9 Campus • {user?.role || "Staff"} Portal
            </span>
          </div>
        </Link>

        {/* Center: Spacious Primary Navigation + Clean "More ▾" Dropdown (Desktop) */}
        <nav className="hidden lg:flex items-center gap-2">
          {primaryItems.map((item) => {
            const Icon = item.icon;
            const active =
              item.href === "/dashboard"
                ? pathname === "/dashboard"
                : pathname.startsWith(item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "inline-flex items-center gap-2 rounded-lg px-4 py-2.5 text-sm font-semibold transition-all whitespace-nowrap",
                  active
                    ? "bg-iu-gold text-iu-navy shadow-sm"
                    : "text-slate-100 hover:bg-white/10 hover:text-white"
                )}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </Link>
            );
          })}

          {/* Secondary Menu Dropdown ("More ▾") */}
          <div className="relative" ref={moreRef}>
            <button
              type="button"
              onClick={() => setMoreOpen((v) => !v)}
              className={cn(
                "inline-flex items-center gap-1.5 rounded-lg px-4 py-2.5 text-sm font-semibold transition-all whitespace-nowrap",
                isSecondaryActive || moreOpen
                  ? "bg-iu-gold text-iu-navy shadow-sm"
                  : "text-slate-100 hover:bg-white/10 hover:text-white"
              )}
            >
              <span>More</span>
              <ChevronDown
                className={cn(
                  "h-4 w-4 transition-transform duration-150",
                  moreOpen && "rotate-180"
                )}
              />
            </button>

            {moreOpen && (
              <div className="absolute right-0 mt-2.5 w-72 rounded-xl border border-slate-200 bg-white p-2 text-slate-900 shadow-2xl z-50">
                <div className="px-3 py-1.5 text-[10px] font-bold uppercase tracking-wider text-slate-400">
                  Campus &amp; Administration
                </div>
                {secondaryItems.map((item) => {
                  const Icon = item.icon;
                  const active = item.href !== "/" && pathname.startsWith(item.href);
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      className={cn(
                        "flex items-start gap-3 rounded-lg px-3 py-2.5 transition-colors",
                        active ? "bg-amber-50 text-iu-navy" : "hover:bg-slate-50"
                      )}
                    >
                      <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-iu-navy/10 text-iu-navy">
                        <Icon className="h-4 w-4" />
                      </div>
                      <div className="min-w-0">
                        <div className="text-xs font-bold text-iu-navy">{item.label}</div>
                        <div className="text-[11px] text-slate-500">{item.desc}</div>
                      </div>
                    </Link>
                  );
                })}
              </div>
            )}
          </div>
        </nav>

        {/* Right: Term Selector + Role Chip + Logout + Mobile Hamburger */}
        <div className="flex items-center gap-2.5 shrink-0">
          <div className="flex items-center rounded-lg border border-white/25 bg-white/10 px-3 h-10">
            <span className="hidden sm:inline text-[11px] font-semibold uppercase tracking-wider text-amber-300 mr-2">
              Term
            </span>
            <select
              value={semester}
              onChange={(e) => setSemester(e.target.value as "Fall" | "Spring" | "Summer")}
              aria-label="Active Semester"
              className="bg-transparent text-xs font-bold text-white focus:outline-none cursor-pointer pr-1"
            >
              <option value="Fall" className="text-iu-navy bg-white">Fall</option>
              <option value="Spring" className="text-iu-navy bg-white">Spring</option>
              <option value="Summer" className="text-iu-navy bg-white">Summer</option>
            </select>
          </div>

          <button
            type="button"
            onClick={() => {
              logout();
              router.push("/login");
            }}
            className="hidden sm:inline-flex h-10 items-center gap-2 rounded-lg border border-red-400/40 bg-red-500/20 px-3.5 text-xs font-semibold text-red-100 hover:bg-red-600 hover:text-white transition-colors"
          >
            <LogOut className="h-4 w-4" />
            <span>Logout</span>
          </button>

          {/* Mobile Drawer Trigger */}
          <button
            type="button"
            onClick={() => setMobileOpen((v) => !v)}
            aria-label="Toggle Navigation Menu"
            className="inline-flex lg:hidden h-10 w-10 items-center justify-center rounded-lg border border-white/20 bg-white/10 text-white hover:bg-white/20"
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {/* Responsive Mobile Navigation Drawer */}
      {mobileOpen && (
        <div className="lg:hidden border-t border-white/15 bg-iu-navyLight px-4 py-4 space-y-2 shadow-inner">
          {user && (
            <div className="mb-3 flex items-center justify-between rounded-lg bg-iu-navy/60 px-3 py-2 text-xs">
              <span className="font-semibold text-white">{user.full_name}</span>
              <span className="rounded bg-iu-gold px-2 py-0.5 text-[10px] font-bold text-iu-navy uppercase">
                {user.role} • {user.department}
              </span>
            </div>
          )}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5">
            {[...primaryItems, ...secondaryItems].map((item) => {
              const Icon = item.icon;
              const active =
                item.href === "/dashboard"
                  ? pathname === "/dashboard"
                  : item.href !== "/" && pathname.startsWith(item.href);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={cn(
                    "flex items-center gap-2.5 rounded-lg px-3.5 py-2.5 text-sm font-semibold transition-colors",
                    active
                      ? "bg-iu-gold text-iu-navy"
                      : "text-slate-100 hover:bg-white/10"
                  )}
                >
                  <Icon className="h-4 w-4 shrink-0" />
                  <span>{item.label}</span>
                </Link>
              );
            })}
          </div>
          <div className="pt-2 border-t border-white/15">
            <button
              type="button"
              onClick={() => {
                logout();
                router.push("/login");
              }}
              className="flex w-full items-center justify-center gap-2 rounded-lg bg-red-600 px-4 py-2.5 text-sm font-semibold text-white"
            >
              <LogOut className="h-4 w-4" /> Sign Out
            </button>
          </div>
        </div>
      )}
    </header>
  );
}
