"use client";
import * as React from "react";
import { cn } from "@/lib/utils";
export interface TabOption { id: string; label: string; icon?: React.ReactNode; }
export function TabsBar({ tabs, active, onChange, className }: { tabs: TabOption[]; active: string; onChange: (id: string) => void; className?: string; }) {
  return (
    <div className={cn("flex flex-wrap items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-100/80 p-1", className)}>
      {tabs.map((t) => (
        <button key={t.id} type="button" onClick={() => onChange(t.id)} className={cn("inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition-all", t.id === active ? "bg-iu-navy text-white shadow-sm" : "text-slate-600 hover:bg-white hover:text-iu-navy")}>
          {t.icon}{t.label}
        </button>
      ))}
    </div>
  );
}
