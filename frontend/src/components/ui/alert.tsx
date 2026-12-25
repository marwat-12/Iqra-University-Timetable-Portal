import * as React from "react";
import { cn } from "@/lib/utils";
export function Alert({ variant = "info", className, children }: { variant?: "info" | "success" | "error" | "warning"; className?: string; children: React.ReactNode; }) {
  const styles = {
    info: "border-blue-200 bg-blue-50 text-blue-900",
    success: "border-emerald-200 bg-emerald-50 text-emerald-900",
    error: "border-red-200 bg-red-50 text-red-900",
    warning: "border-amber-200 bg-amber-50 text-amber-900",
  }[variant];
  return <div className={cn("rounded-lg border px-4 py-3 text-sm", styles, className)}>{children}</div>;
}
