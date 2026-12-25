"use client";

import React, { createContext, useContext, useEffect, useState, useCallback } from "react";
import { apiFetch, getToken, setToken, StaffUser } from "@/lib/api";

interface AuthContextValue {
  user: StaffUser | null;
  loading: boolean;
  semester: "Fall" | "Spring" | "Summer";
  setSemester: (s: "Fall" | "Spring" | "Summer") => void;
  login: (username: string, password: string) => Promise<void>;
  logout: () => void;
  isAdmin: boolean;
}

const AuthContext = createContext<AuthContextValue>({
  user: null, loading: true, semester: "Fall", setSemester: () => {},
  login: async () => {}, logout: () => {}, isAdmin: false,
});

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<StaffUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [semester, setSemesterState] = useState<"Fall" | "Spring" | "Summer">("Fall");

  const setSemester = useCallback((s: "Fall" | "Spring" | "Summer") => {
    setSemesterState(s);
    if (typeof window !== "undefined") localStorage.setItem("iu_active_semester", s);
  }, []);

  useEffect(() => {
    if (typeof window !== "undefined") {
      const saved = localStorage.getItem("iu_active_semester");
      if (saved === "Fall" || saved === "Spring" || saved === "Summer") setSemesterState(saved);
    }
    if (!getToken()) { setLoading(false); return; }
    apiFetch<{ user: StaffUser }>("/api/auth/me")
      .then((res) => setUser(res.user))
      .catch(() => { setToken(null); setUser(null); })
      .finally(() => setLoading(false));
  }, []);

  const login = useCallback(async (username: string, password: string) => {
    const res = await apiFetch<{ access_token: string; user: StaffUser }>("/api/auth/login", {
      method: "POST", body: JSON.stringify({ username, password }),
    });
    setToken(res.access_token);
    setUser(res.user);
  }, []);

  const logout = useCallback(() => { setToken(null); setUser(null); }, []);

  return (
    <AuthContext.Provider value={{ user, loading, semester, setSemester, login, logout, isAdmin: user?.role === "Admin" }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() { return useContext(AuthContext); }
