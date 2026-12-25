"use client";
import React, { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, Loader2, LogIn } from "lucide-react";
import { useAuth } from "@/lib/auth-context";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Alert } from "@/components/ui/alert";

export default function StaffLoginPage() {
  const { user, login } = useAuth();
  const router = useRouter();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => { if (user) router.replace("/dashboard"); }, [user, router]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault(); setError(""); setSubmitting(true);
    try { await login(username.trim(), password); router.push("/dashboard"); }
    catch (err: any) { setError(err.message || "Invalid username or password."); }
    finally { setSubmitting(false); }
  };

  return (
    <div className="relative flex min-h-screen items-center justify-center bg-iu-navy bg-cover bg-center p-4" style={{ backgroundImage: "url('/iu_campus_bg.jpg')" }}>
      <div className="absolute inset-0 bg-iu-navy/75 backdrop-blur-[2px]" />
      <div className="relative z-10 w-full max-w-md rounded-2xl border border-white/15 bg-white p-8 shadow-2xl">
        <div className="mb-6 flex flex-col items-center text-center">
          <img src="/iu_logo.png" alt="Iqra University" className="mb-4 h-16 w-auto object-contain" />
          <h1 className="text-xl font-bold text-iu-navy">Staff Portal Sign In</h1>
          <p className="mt-1 text-xs text-slate-500">Iqra University, H-9 Campus, Islamabad</p>
        </div>
        {error && <Alert variant="error" className="mb-4 text-xs">{error}</Alert>}
        <form onSubmit={handleSubmit} className="space-y-4">
          <div><label className="mb-1.5 block text-xs font-semibold text-slate-700">Username</label><Input type="text" placeholder="e.g. admin or hod_computing" value={username} onChange={(e) => setUsername(e.target.value)} required autoFocus /></div>
          <div><label className="mb-1.5 block text-xs font-semibold text-slate-700">Password</label><Input type="password" placeholder="Enter password" value={password} onChange={(e) => setPassword(e.target.value)} required /></div>
          <Button type="submit" className="w-full" size="lg" disabled={submitting}>{submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <LogIn className="h-4 w-4" />}Sign In</Button>
        </form>
        <div className="mt-6 border-t border-slate-100 pt-4 text-center">
          <Link href="/" className="inline-flex items-center gap-1.5 text-xs font-medium text-iu-navy hover:underline"><ArrowLeft className="h-3.5 w-3.5" />Back to Open Student Portal</Link>
        </div>
      </div>
    </div>
  );
}
