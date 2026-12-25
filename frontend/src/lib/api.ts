export const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

export interface StaffUser {
  username: string;
  full_name: string;
  role: "Admin" | "HOD" | "Manager";
  department: string;
}

export interface ScheduleRecord {
  index: number;
  session_id?: string;
  course_id?: string;
  course_code: string;
  course: string;
  department: string;
  degree: string;
  curriculum_year?: string;
  semester_num: string;
  section: string;
  student_group: string;
  day: string;
  day_idx: number;
  date: string;
  start_block?: number;
  blocks_needed?: number;
  time: string;
  room: string;
  room_type: string;
  teacher: string;
  level: string;
}

export interface CalendarEventItem {
  id: string;
  title: string;
  start: string;
  end: string;
  backgroundColor: string;
  borderColor: string;
  textColor: string;
  extendedProps: ScheduleRecord;
}

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("iu_jwt_token");
}

export function setToken(token: string | null) {
  if (typeof window === "undefined") return;
  if (token) localStorage.setItem("iu_jwt_token", token);
  else localStorage.removeItem("iu_jwt_token");
}

export async function apiFetch<T = any>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = { ...(options.headers as Record<string, string> | undefined) };
  const isFormData = typeof FormData !== "undefined" && options.body instanceof FormData;
  if (!isFormData && !headers["Content-Type"]) headers["Content-Type"] = "application/json";
  if (token) headers["Authorization"] = `Bearer ${token}`;

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers, cache: "no-store" });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try { const data = await res.json(); if (data?.detail) detail = String(data.detail); } catch {}
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export async function downloadAuthFile(path: string, filename: string) {
  const token = getToken();
  const headers: Record<string, string> = {};
  if (token) headers["Authorization"] = `Bearer ${token}`;
  const res = await fetch(`${API_BASE}${path}`, { headers });
  if (!res.ok) {
    let detail = "Download failed";
    try { const d = await res.json(); if (d?.detail) detail = d.detail; } catch {}
    throw new Error(detail);
  }
  const blob = await res.blob();
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url; a.download = filename; document.body.appendChild(a); a.click(); a.remove();
  window.URL.revokeObjectURL(url);
}
