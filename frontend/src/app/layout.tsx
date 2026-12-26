import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import { AuthProvider } from "@/lib/auth-context";

const inter = Inter({ subsets: ["latin"] });
export const metadata: Metadata = {
  title: "Iqra University — Academic Timetable & Exam Portal",
  description: "Official Academic Timetable, Exam Date Sheets & Campus Scheduler for Iqra University, H-9 Campus, Islamabad.",
};
export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (<html lang="en"><body className={inter.className}><AuthProvider>{children}</AuthProvider></body></html>);
}
