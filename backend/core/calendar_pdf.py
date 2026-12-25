"""
calendar_pdf.py
---------------
Generates a complete, multi-page Official Academic Calendar PDF for
Iqra University (H-9 Campus, Islamabad):
  - Page 1: Official Iqra University Logo, Semester Milestones Table,
            Pakistan Public & Eid Holidays Observed During Term, and Campus Policy.
  - Pages 2+: Complete Week-by-Week, Day-by-Day Academic Schedule (Week 1 to Week 18 / 8)
              listing EVERY weekday (Monday–Friday) with exact Date, Day, Teaching / Exam Status,
              and prominently highlighted Gazetted / Eid Holidays (Campus Closed).
"""

import os
from datetime import date, timedelta
from typing import List, Dict, Optional
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Image,
    HRFlowable,
    PageBreak,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT


def _to_monday(d: date) -> date:
    return d - timedelta(days=d.weekday())


def generate_academic_calendar_pdf(
    out_path: str,
    semester_name: str,
    teaching_start: date,
    teaching_end: date,
    mid_start: date,
    mid_end: date,
    final_start: date,
    final_end: date,
    new_sem_start: date,
    logo_path: str = "assets/iu_logo.png",
    entry_test_date: Optional[date] = None,
    new_comers_start: Optional[date] = None,
    mid_result_date: Optional[date] = None,
    final_result_date: Optional[date] = None,
    phd_timing: str = "06:00 PM - 09:00 PM",
    holidays_in_term: Optional[List[Dict]] = None,
    all_holidays: Optional[List[Dict]] = None,
) -> str:
    """Generates a complete multi-page Official Academic Calendar PDF."""
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    doc = SimpleDocTemplate(
        out_path,
        pagesize=A4,
        rightMargin=0.5 * inch,
        leftMargin=0.5 * inch,
        topMargin=0.45 * inch,
        bottomMargin=0.45 * inch,
    )

    styles = getSampleStyleSheet()
    navy = colors.HexColor("#0A2240")
    gold = colors.HexColor("#C99716")
    slate = colors.HexColor("#334155")
    light_bg = colors.HexColor("#F8FAFC")
    eid_bg = colors.HexColor("#FEF3C7")
    exam_bg = colors.HexColor("#EFF6FF")
    hol_text = colors.HexColor("#92400E")
    exam_text = colors.HexColor("#1D4ED8")

    title_style = ParagraphStyle(
        "IUTitle", parent=styles["Heading1"], fontName="Helvetica-Bold",
        fontSize=14.5, leading=18, textColor=navy, alignment=TA_CENTER, spaceAfter=2,
    )
    sub_style = ParagraphStyle(
        "IUSub", parent=styles["Normal"], fontName="Helvetica",
        fontSize=9, leading=12.5, textColor=slate, alignment=TA_CENTER, spaceAfter=6,
    )
    sec_style = ParagraphStyle(
        "IUSec", parent=styles["Heading2"], fontName="Helvetica-Bold",
        fontSize=10.5, leading=14, textColor=navy, spaceBefore=10, spaceAfter=5,
    )
    th_style = ParagraphStyle(
        "IUTH", parent=styles["Normal"], fontName="Helvetica-Bold",
        fontSize=8.8, leading=11, textColor=colors.white, alignment=TA_CENTER,
    )
    td_bold = ParagraphStyle(
        "IUTDB", parent=styles["Normal"], fontName="Helvetica-Bold",
        fontSize=8.3, leading=11, textColor=navy, alignment=TA_LEFT,
    )
    td_norm = ParagraphStyle(
        "IUTDN", parent=styles["Normal"], fontName="Helvetica",
        fontSize=8.2, leading=11, textColor=colors.HexColor("#0F172A"), alignment=TA_LEFT,
    )
    td_center = ParagraphStyle(
        "IUTDC", parent=styles["Normal"], fontName="Helvetica",
        fontSize=8.2, leading=11, textColor=colors.HexColor("#0F172A"), alignment=TA_CENTER,
    )
    td_hol = ParagraphStyle(
        "IUTDH", parent=styles["Normal"], fontName="Helvetica-Bold",
        fontSize=8.2, leading=11, textColor=hol_text, alignment=TA_LEFT,
    )
    td_exam = ParagraphStyle(
        "IUTDE", parent=styles["Normal"], fontName="Helvetica-Bold",
        fontSize=8.2, leading=11, textColor=exam_text, alignment=TA_LEFT,
    )
    body_style = ParagraphStyle(
        "IUBody", parent=styles["Normal"], fontName="Helvetica",
        fontSize=8.8, leading=13, textColor=colors.HexColor("#1E293B"),
    )

    story = []
    if os.path.exists(logo_path):
        img = Image(logo_path, width=2.9 * inch, height=0.80 * inch)
        img.hAlign = "CENTER"
        story.append(img)
        story.append(Spacer(1, 5))

    story.append(Paragraph(f"ACADEMIC CALENDAR — {semester_name.upper()} SEMESTER", title_style))
    story.append(Paragraph("Iqra University, H-9 Campus, Islamabad  |  Office of the Registrar", sub_style))
    story.append(HRFlowable(width="100%", thickness=1.8, color=gold, spaceBefore=2, spaceAfter=8))

    fmt = lambda d: d.strftime("%A, %d %B %Y")

    # ---- Table 1: Academic Milestones ----
    raw_rows = []
    if entry_test_date is not None:
        raw_rows.append(("Admissions Entry Test", fmt(entry_test_date), "Undergraduate, MS & PhD Intake"))
    raw_rows.append(("Continuing (Old) Students Commence", fmt(teaching_start), "All 8 Departments (Monday–Friday)"))
    if new_comers_start is not None:
        raw_rows.append(("Freshmen (New Comers) Commence", fmt(new_comers_start), "Orientation & Regular Classes"))
    raw_rows.append(("Midterm Examinations", f"{fmt(mid_start)} to {fmt(mid_end)}", "5 Daily Exam Slots (Weekends & Holidays Off)"))
    if mid_result_date is not None:
        raw_rows.append(("Midterm Result Announcement", fmt(mid_result_date), "Published on Student Portal"))
    raw_rows.append(("Teaching Classes Conclude", fmt(teaching_end), "Completion of Semester Teaching Weeks"))
    raw_rows.append(("Final Examinations", f"{fmt(final_start)} to {fmt(final_end)}", "5 Daily Exam Slots (Weekends & Holidays Off)"))
    if final_result_date is not None:
        raw_rows.append(("Final Result Announcement", fmt(final_result_date), "Official Transcript & Portal Release"))
    raw_rows.append(("Next Semester Commencement", fmt(new_sem_start), "Upcoming Term Classes Begin"))

    table_data = [[
        Paragraph("Academic Milestone", th_style),
        Paragraph("Scheduled Date(s)", th_style),
        Paragraph("Details / Notes", th_style),
    ]]
    for m_lbl, m_dt, m_det in raw_rows:
        table_data.append([Paragraph(m_lbl, td_bold), Paragraph(m_dt, td_norm), Paragraph(m_det, td_norm)])

    tbl = Table(table_data, colWidths=[2.2 * inch, 2.55 * inch, 2.5 * inch], repeatRows=1)
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), navy),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, light_bg]),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("LINEBELOW", (0, 0), (-1, 0), 2.0, gold),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
    ]))
    story.append(tbl)

    # ---- Table 2: Gazetted Pakistan & Eid Holidays ----
    hol_list = holidays_in_term or []
    hmap: Dict[str, Dict] = {}
    for h in (all_holidays or hol_list):
        hmap[h["date"]] = h

    if hol_list:
        story.append(Paragraph("Pakistan Public & Eid Holidays Observed During Term", sec_style))
        h_data = [[
            Paragraph("Date", th_style),
            Paragraph("Day", th_style),
            Paragraph("Holiday / Occasion", th_style),
            Paragraph("Category", th_style),
        ]]
        for h in hol_list:
            d_obj = date.fromisoformat(h["date"])
            h_data.append([
                Paragraph(d_obj.strftime("%d %B %Y"), td_bold),
                Paragraph(d_obj.strftime("%A"), td_norm),
                Paragraph(h["name"], td_hol),
                Paragraph(h.get("category", "Public Holiday"), td_norm),
            ])
        htbl = Table(h_data, colWidths=[1.4 * inch, 1.15 * inch, 3.15 * inch, 1.55 * inch], repeatRows=1)
        htbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), navy),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, eid_bg]),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ("LINEBELOW", (0, 0), (-1, 0), 1.8, gold),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 4.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ]))
        story.append(htbl)

    story.append(Paragraph("Standard Campus Schedule Policy", sec_style))
    rules = [
        "• <b>Working Days:</b> Monday to Friday (Saturdays, Sundays & Gazetted Pakistan/Eid Holidays are OFF).",
        "• <b>UG & MS Timings:</b> 08:00 AM to 05:55 PM (6 blocks of 1.5 hours each).",
        "• <b>Lunch & Prayer Break:</b> 12:41 PM to 01:14 PM daily.",
        f"• <b>PhD Schedule Policy:</b> {phd_timing}.",
        "• <b>Labs & Studios:</b> 3-hour continuous sessions (2 adjacent blocks, never crossing lunch break).",
        "• <b>Islamic / Eid Dates:</b> Subject to official Ruet-e-Hilal Committee moon-sighting notification.",
    ]
    for r in rules:
        story.append(Paragraph(r, body_style))

    # ---- PAGE 2+: COMPLETE WEEK-BY-WEEK, DAY-BY-DAY SCHEDULE (MON-FRI + HOLIDAYS) ----
    story.append(PageBreak())
    story.append(Paragraph(f"COMPLETE WEEKLY DAY-BY-DAY SCHEDULE — {semester_name.upper()}", title_style))
    story.append(Paragraph("Every Working Weekday (Monday–Friday), Examination Period, and Gazetted / Eid Holiday", sub_style))
    story.append(HRFlowable(width="100%", thickness=1.5, color=gold, spaceBefore=2, spaceAfter=8))

    base_mon = _to_monday(teaching_start)
    is_summer = "summer" in semester_name.lower()
    total_weeks = 9 if is_summer else 18

    day_rows = [[
        Paragraph("Week", th_style),
        Paragraph("Date", th_style),
        Paragraph("Day", th_style),
        Paragraph("Campus Status", th_style),
        Paragraph("Schedule / Holiday Details", th_style),
    ]]
    row_styles = [
        ("BACKGROUND", (0, 0), (-1, 0), navy),
        ("GRID", (0, 0), (-1, -1), 0.45, colors.HexColor("#CBD5E1")),
        ("LINEBELOW", (0, 0), (-1, 0), 1.8, gold),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 5.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5.5),
    ]

    r_idx = 1
    for w in range(1, total_weeks + 1):
        w_mon = base_mon + timedelta(days=(w - 1) * 7)
        # Check Mon..Fri + also list any Saturday/Sunday Eid/National holiday if it falls that weekend
        for offset in range(7):
            cur = w_mon + timedelta(days=offset)
            iso = cur.isoformat()
            is_weekend = offset >= 5
            hol = hmap.get(iso)

            if is_weekend and not hol:
                continue  # Regular Sat/Sun omitted to keep table focused; Eid/National holidays on weekends ARE printed!

            if hol:
                status_p = Paragraph("CAMPUS CLOSED", td_hol)
                detail_p = Paragraph(f"<b>{hol['name']}</b> ({hol.get('category', 'Public Holiday')}) — No Classes / Exams", td_hol)
                row_styles.append(("BACKGROUND", (0, r_idx), (-1, r_idx), eid_bg))
            elif mid_start <= cur <= mid_end:
                status_p = Paragraph("MIDTERM EXAMS", td_exam)
                detail_p = Paragraph("Midterm Examinations in progress (5 Daily Exam Slots)", td_norm)
                row_styles.append(("BACKGROUND", (0, r_idx), (-1, r_idx), exam_bg))
            elif final_start <= cur <= final_end:
                status_p = Paragraph("FINAL EXAMS", td_exam)
                detail_p = Paragraph("Final Examinations in progress (5 Daily Exam Slots)", td_norm)
                row_styles.append(("BACKGROUND", (0, r_idx), (-1, r_idx), exam_bg))
            elif cur > final_end:
                status_p = Paragraph("SEMESTER BREAK", td_norm)
                note = "Final Result Announcement" if (final_result_date and cur == final_result_date) else "Post-Exam Grading & Term Break"
                detail_p = Paragraph(note, td_norm)
                if r_idx % 2 == 0:
                    row_styles.append(("BACKGROUND", (0, r_idx), (-1, r_idx), light_bg))
            else:
                notes = []
                if cur == teaching_start:
                    notes.append("Continuing Students Classes Commence")
                if new_comers_start and cur == new_comers_start:
                    notes.append("Freshmen / New Comers Classes Commence")
                if mid_result_date and cur == mid_result_date:
                    notes.append("Midterm Result Announcement")
                if cur == teaching_end:
                    notes.append("Last Day of Semester Classes")
                status_p = Paragraph("CLASSES ON", td_bold)
                detail_p = Paragraph(" | ".join(notes) if notes else "Regular University Classes (08:00 AM – 09:00 PM)", td_norm)
                if r_idx % 2 == 0:
                    row_styles.append(("BACKGROUND", (0, r_idx), (-1, r_idx), light_bg))

            day_rows.append([
                Paragraph(f"Week {w}", td_bold),
                Paragraph(cur.strftime("%d-%b-%Y"), td_center),
                Paragraph(cur.strftime("%A"), td_norm),
                status_p,
                detail_p,
            ])
            r_idx += 1

    dtbl = Table(day_rows, colWidths=[0.75 * inch, 1.0 * inch, 0.95 * inch, 1.25 * inch, 3.3 * inch], repeatRows=1)
    dtbl.setStyle(TableStyle(row_styles))
    story.append(dtbl)

    story.append(Spacer(1, 10))
    story.append(HRFlowable(width="100%", thickness=0.6, color=colors.HexColor("#CBD5E1"), spaceAfter=4))
    story.append(Paragraph("Official Document — Iqra University Academic Timetable Portal (H-9 Campus, Islamabad)", sub_style))
    doc.build(story)
    return out_path
