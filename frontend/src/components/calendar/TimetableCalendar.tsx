"use client";

import React, { useMemo, useState, useEffect } from "react";
import FullCalendar from "@fullcalendar/react";
import timeGridPlugin from "@fullcalendar/timegrid";
import dayGridPlugin from "@fullcalendar/daygrid";
import interactionPlugin from "@fullcalendar/interaction";
import type { EventContentArg, EventClickArg } from "@fullcalendar/core";
import {
  Calendar as CalendarIcon,
  Clock,
  MapPin,
  User,
  GraduationCap,
  Layers,
  ArrowRightLeft,
  Filter,
} from "lucide-react";
import { CalendarEventItem, ScheduleRecord } from "@/lib/api";
import { Dialog } from "@/components/ui/dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/select";
import { cn } from "@/lib/utils";

interface TimetableCalendarProps {
  events: CalendarEventItem[];
  initialDate?: string;
  onRescheduleClick?: (rec: ScheduleRecord) => void;
}

type FocusMode = "section" | "room" | "teacher";

function baseSectionName(sec: string): string {
  return String(sec || "").replace(/\s+(LAB|STUDIO)$/i, "").trim();
}

export function TimetableCalendar({
  events,
  initialDate,
  onRescheduleClick,
}: TimetableCalendarProps) {
  const [selected, setSelected] = useState<ScheduleRecord | null>(null);
  const [focusMode, setFocusMode] = useState<FocusMode>("section");
  const [focusValue, setFocusValue] = useState<string>("");

  // Extract clean unique focus entities (Sections, Rooms, Teachers) from current filtered events
  const focusOptions = useMemo(() => {
    const set = new Set<string>();
    for (const ev of events) {
      const p = ev.extendedProps;
      if (!p) continue;
      if (focusMode === "section") set.add(baseSectionName(p.section || p.student_group));
      else if (focusMode === "room") set.add(p.room);
      else set.add(p.teacher || "TBD");
    }
    return Array.from(set).filter(Boolean).sort();
  }, [events, focusMode]);

  // Keep focusValue always locked to a valid entity so the weekly grid is ALWAYS spacious & crisp (never crammed!)
  useEffect(() => {
    if (focusOptions.length === 0) {
      setFocusValue("");
    } else if (!focusOptions.includes(focusValue)) {
      setFocusValue(focusOptions[0]);
    }
  }, [focusOptions, focusValue]);

  const focusedEvents = useMemo(() => {
    if (!focusValue) return [];
    return events.filter((ev) => {
      const p = ev.extendedProps;
      if (!p) return false;
      if (focusMode === "section") return baseSectionName(p.section || p.student_group) === focusValue;
      if (focusMode === "room") return p.room === focusValue;
      return (p.teacher || "TBD") === focusValue;
    });
  }, [events, focusMode, focusValue]);

  // STRICTLY CLAMPED COURSE CARD RENDERER — ZERO OVERFLOW GUARANTEE
  const renderEventContent = (arg: EventContentArg) => {
    const props = arg.event.extendedProps as ScheduleRecord;
    const isShort = (props?.blocks_needed ?? 1) === 1;
    const code = props?.course_code || "";
    const rawTitle = props?.course || arg.event.title || "";
    const cleanCourse = code
      ? rawTitle.replace(new RegExp(`^${code.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\s*[-—:]\\s*`, "i"), "")
      : rawTitle;

    return (
      <div
        className="h-full w-full max-w-full min-w-0 overflow-hidden box-border px-2 py-1.5 flex flex-col justify-start leading-snug select-none"
        title={`${code} — ${cleanCourse} | ${props?.room || ""} | ${props?.teacher || ""}`}
      >
        <div className="flex items-center justify-between gap-1.5 min-w-0 overflow-hidden">
          <span className="text-[11px] font-bold truncate min-w-0">{code || "COURSE"}</span>
          <span className="rounded bg-white/75 px-1.5 py-0.5 text-[10px] font-bold shrink-0 truncate max-w-[48%]">
            {props?.room || ""}
          </span>
        </div>
        <div className="text-[11px] font-semibold truncate min-w-0 mt-0.5">{cleanCourse}</div>
        <div className="text-[10px] opacity-85 truncate min-w-0 mt-0.5">
          {focusMode === "section"
            ? `${props?.teacher || "TBD"}`
            : `${props?.section || ""}${!isShort && props?.teacher ? ` • ${props.teacher}` : ""}`}
        </div>
      </div>
    );
  };

  const handleEventClick = (info: EventClickArg) => {
    const props = info.event.extendedProps as ScheduleRecord;
    if (props) setSelected(props);
  };

  const selectedCleanTitle = selected
    ? selected.course.toUpperCase().startsWith((selected.course_code || "").toUpperCase())
      ? selected.course
      : `${selected.course_code} — ${selected.course}`
    : "";

  return (
    <div className="space-y-3">
      {/* Focused Cohort / Room / Teacher Switcher — Prevents crowded overlapping slivers! */}
      <div className="rounded-xl border border-slate-200 bg-white p-3.5 shadow-sm space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Filter className="h-4 w-4 text-iu-gold shrink-0" />
            <span className="text-xs font-bold text-iu-navy">Focused Weekly Grid View:</span>
            <div className="inline-flex rounded-lg border border-slate-200 bg-slate-100 p-0.5">
              {(["section", "room", "teacher"] as FocusMode[]).map((m) => (
                <button
                  key={m}
                  type="button"
                  onClick={() => setFocusMode(m)}
                  className={cn(
                    "rounded-md px-3 py-1 text-xs font-semibold capitalize transition-all",
                    focusMode === m
                      ? "bg-iu-navy text-white shadow-sm"
                      : "text-slate-600 hover:text-iu-navy"
                  )}
                >
                  By {m}
                </button>
              ))}
            </div>
          </div>

          <div className="flex items-center gap-2 min-w-[260px]">
            <Select
              value={focusValue}
              onChange={(e) => setFocusValue(e.target.value)}
              className="h-9 text-xs font-semibold"
            >
              {focusOptions.length === 0 ? (
                <option value="">No classes match filter</option>
              ) : (
                focusOptions.map((opt) => (
                  <option key={opt} value={opt}>
                    {focusMode === "section"
                      ? `Section: ${opt}`
                      : focusMode === "room"
                      ? `Room: ${opt}`
                      : `Faculty: ${opt}`}
                  </option>
                ))
              )}
            </Select>
            <Badge variant="gold" className="shrink-0 whitespace-nowrap">
              {focusedEvents.length} classes
            </Badge>
          </div>
        </div>

        {/* Quick-pick chips for rapid switching across sections/rooms */}
        {focusOptions.length > 1 && (
          <div className="flex flex-wrap items-center gap-1.5 pt-1 border-t border-slate-100">
            {focusOptions.slice(0, 12).map((opt) => (
              <button
                key={opt}
                type="button"
                onClick={() => setFocusValue(opt)}
                className={cn(
                  "rounded-full border px-2.5 py-0.5 text-[11px] font-semibold transition-colors",
                  focusValue === opt
                    ? "border-iu-navy bg-iu-navy text-white"
                    : "border-slate-200 bg-slate-50 text-slate-600 hover:border-iu-gold hover:text-iu-navy"
                )}
              >
                {opt}
              </button>
            ))}
            {focusOptions.length > 12 && (
              <span className="text-[11px] text-slate-400 pl-1">
                +{focusOptions.length - 12} more in dropdown
              </span>
            )}
          </div>
        )}
      </div>

      {/* Legend */}
      <div className="flex flex-wrap items-center gap-3 text-xs text-slate-600 px-1">
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-sm bg-blue-600" /> Lecture
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-sm bg-emerald-600" /> Computer Lab (3h)
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-sm bg-cyan-600" /> Science/Health Lab (3h)
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-sm bg-amber-500" /> Studio (3h)
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-sm bg-purple-600" /> PhD Evening (6–9 PM)
        </span>
        <span className="ml-auto text-[11px] text-slate-400">
          Click any course card for full details
        </span>
      </div>

      <div className="iu-fc-wrapper rounded-xl border border-slate-200 bg-white p-3 shadow-sm">
        <FullCalendar
          key={`${initialDate || "default"}-${focusMode}-${focusValue}-${focusedEvents.length}`}
          plugins={[timeGridPlugin, dayGridPlugin, interactionPlugin]}
          initialView="timeGridWeek"
          initialDate={initialDate}
          headerToolbar={{
            left: "prev,next today",
            center: "title",
            right: "timeGridWeek,timeGridDay",
          }}
          weekends={false}
          allDaySlot={false}
          slotMinTime="08:00:00"
          slotMaxTime="21:30:00"
          slotDuration="00:30:00"
          slotLabelInterval="01:00:00"
          slotEventOverlap={false}
          eventOverlap={false}
          expandRows={true}
          height="auto"
          events={focusedEvents}
          eventContent={renderEventContent}
          eventClick={handleEventClick}
        />
      </div>

      <Dialog
        open={Boolean(selected)}
        onClose={() => setSelected(null)}
        title={selectedCleanTitle}
        description={
          selected
            ? `${selected.department} • ${selected.degree} • ${selected.semester_num}${selected.curriculum_year ? ` • Offered under ${selected.curriculum_year}` : ""}`
            : ""
        }
      >
        {selected && (
          <div className="space-y-4 text-sm">
            <div className="flex flex-wrap gap-2">
              <Badge variant="default">{selected.section}</Badge>
              {selected.curriculum_year && <Badge variant="gold">{selected.curriculum_year}</Badge>}
              <Badge
                variant={
                  selected.level === "PhD"
                    ? "purple"
                    : selected.room_type.includes("Lab")
                    ? "success"
                    : selected.room_type === "Studio"
                    ? "gold"
                    : "secondary"
                }
              >
                {selected.room_type}
              </Badge>
              <Badge variant="secondary">{selected.level}</Badge>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 rounded-lg border border-slate-200 bg-slate-50 p-3.5 text-xs">
              <div className="flex items-start gap-2">
                <CalendarIcon className="h-4 w-4 text-iu-navy shrink-0 mt-0.5" />
                <div>
                  <div className="text-slate-500">Day &amp; Date</div>
                  <div className="font-semibold text-slate-900">
                    {selected.day} ({selected.date})
                  </div>
                </div>
              </div>
              <div className="flex items-start gap-2">
                <Clock className="h-4 w-4 text-iu-navy shrink-0 mt-0.5" />
                <div>
                  <div className="text-slate-500">Time Slot</div>
                  <div className="font-semibold text-slate-900">{selected.time}</div>
                </div>
              </div>
              <div className="flex items-start gap-2">
                <MapPin className="h-4 w-4 text-iu-navy shrink-0 mt-0.5" />
                <div>
                  <div className="text-slate-500">Assigned Room</div>
                  <div className="font-semibold text-slate-900">{selected.room}</div>
                </div>
              </div>
              <div className="flex items-start gap-2">
                <User className="h-4 w-4 text-iu-navy shrink-0 mt-0.5" />
                <div>
                  <div className="text-slate-500">Faculty / Instructor</div>
                  <div className="font-semibold text-slate-900">{selected.teacher}</div>
                </div>
              </div>
              <div className="flex items-start gap-2">
                <GraduationCap className="h-4 w-4 text-iu-navy shrink-0 mt-0.5" />
                <div>
                  <div className="text-slate-500">Degree &amp; Semester</div>
                  <div className="font-semibold text-slate-900">
                    {selected.degree} • {selected.semester_num}
                  </div>
                </div>
              </div>
              <div className="flex items-start gap-2">
                <Layers className="h-4 w-4 text-iu-navy shrink-0 mt-0.5" />
                <div>
                  <div className="text-slate-500">Student Cohort</div>
                  <div className="font-semibold text-slate-900">{selected.student_group}</div>
                </div>
              </div>
            </div>
            <div className="flex items-center justify-end gap-2 pt-1">
              {onRescheduleClick && (
                <Button
                  variant="gold"
                  size="sm"
                  onClick={() => {
                    const t = selected;
                    setSelected(null);
                    onRescheduleClick(t);
                  }}
                >
                  <ArrowRightLeft className="h-3.5 w-3.5" /> Reschedule Slot
                </Button>
              )}
              <Button variant="outline" size="sm" onClick={() => setSelected(null)}>
                Close
              </Button>
            </div>
          </div>
        )}
      </Dialog>
    </div>
  );
}
