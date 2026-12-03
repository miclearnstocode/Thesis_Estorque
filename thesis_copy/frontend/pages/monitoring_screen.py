"""Student appraisal, notifications and semester reports."""

import csv
from concurrent.futures import Future
import logging
from threading import Thread
import tkinter as tk
from tkinter import filedialog, messagebox
from xml.sax.saxutils import escape

import customtkinter as ctk
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from frontend.components import academic_ui as ui
from backend.data.database import DatabaseHandler
from backend.services.student_monitoring import SEMESTERS, load_student_appraisal, registration_courses
from backend.services.student_notices import send_missing_grade_notice


def course_action(course):
    if course.status == "Passed":
        return "Completed"
    if course.status == "INC":
        return "Complete INC requirements"
    if course.has_attempt and course.status == "No Grade":
        return "Resolve missing grade"
    if course.blocked_by:
        return "Blocked by prerequisites"
    return "Eligible to enroll"


def write_preregistration(path, appraisal, term, school_year):
    styles = getSampleStyleSheet()
    normal = styles["BodyText"]
    eligible = registration_courses(appraisal, term)
    content = [
        Paragraph("Capiz State University · Computer Studies Department", normal),
        Paragraph("Pre-registration form", styles["Title"]),
        Paragraph(f"Student: {escape(appraisal.name)} ({escape(appraisal.student_id)})", normal),
        Paragraph(f"Classification: {appraisal.classification} · School year: {escape(school_year)} · Curriculum semester: {term}", normal),
        Spacer(1, 14),
    ]
    if eligible:
        rows = [["Course", "Descriptive title", "Units"]]
        rows += [[course.code, Paragraph(escape(course.title), normal), course.units] for course in eligible]
        rows.append(["", "Total units", sum(course.units for course in eligible)])
        table = Table(rows, colWidths=(105, 330, 55), repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#102F37")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#EEF4F3")]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        content.extend((table, Spacer(1, 18)))
    else:
        content.append(Paragraph("No courses are currently eligible for this semester.", normal))
    held = [course for course in appraisal.enrollment(term) if course not in eligible]
    if held:
        content.append(Paragraph("Requirements to resolve", styles["Heading2"]))
        for course in held:
            reason = ", ".join(course.blocked_by) if course_action(course) == "Blocked by prerequisites" else course_action(course)
            content.append(Paragraph(f"{escape(course.code)} · {escape(reason)}", normal))
    content.extend((Spacer(1, 24), Paragraph("Student signature: __________________    Adviser: __________________", normal)))
    SimpleDocTemplate(str(path), pagesize=A4).build(content)


class MonitoringScreen(ctk.CTkFrame):
    def __init__(self, master, student_id=""):
        super().__init__(master, fg_color=ui.BACKGROUND, corner_radius=0)
        ui.header(self, "Appraisal & monitoring", master.show_main_menu)
        self.appraisal = None
        self.notice_poll = None
        toolbar = ui.card(self)
        toolbar.pack(fill="x", padx=17, pady=(0, 8))
        tools = ctk.CTkFrame(toolbar, fg_color="transparent")
        tools.pack(fill="x", padx=13, pady=10)
        tools.grid_columnconfigure(0, weight=1)
        self.student_id = tk.StringVar(master=self, value=student_id)
        self.term = tk.StringVar(master=self, value=SEMESTERS[0])
        self.school_year = tk.StringVar(master=self)
        self.channel = tk.StringVar(master=self, value="Email")
        for column, (caption, variable, width) in enumerate((
            ("Student ID", self.student_id, 102), ("School year", self.school_year, 105),
        )):
            ui.label(tools, caption, bold=True).grid(row=0, column=column, sticky="w")
            entry = ctk.CTkEntry(tools, textvariable=variable, width=width, height=34, corner_radius=10,
                                 fg_color=ui.BACKGROUND, border_color=ui.BORDER, text_color=ui.INK)
            entry.grid(row=1, column=column, sticky="ew", padx=(0, 7))
            if column == 0:
                entry.bind("<Return>", lambda _: self.load())
        ui.label(tools, "Curriculum semester", bold=True).grid(row=0, column=2, sticky="w")
        ctk.CTkOptionMenu(
            tools, values=list(SEMESTERS), variable=self.term, command=lambda _: self.render(),
            width=116, height=34, corner_radius=10, fg_color=ui.TEAL, button_color="#07564B",
        ).grid(row=1, column=2, padx=(0, 7))
        ui.button(tools, "Appraise", self.load, primary=True, width=75).grid(row=1, column=3, padx=(0, 7))
        ui.button(tools, "Irregular report", self.export_irregular, width=105).grid(row=1, column=4)

        panel = ui.card(self)
        panel.pack(fill="both", expand=True, padx=17, pady=(0, 13))
        row = ctk.CTkFrame(panel, fg_color="transparent")
        row.pack(fill="x", padx=13, pady=(8, 0))
        self.heading = ui.label(row, "Student appraisal", 17, True)
        self.heading.pack(side="left")
        self.print_button = ui.button(row, "Pre-registration PDF", self.export_pdf, width=138, state="disabled")
        self.print_button.pack(side="right")
        actions = ctk.CTkFrame(panel, fg_color="transparent")
        actions.pack(fill="x", padx=13, pady=4)
        ctk.CTkOptionMenu(
            actions, values=["Email", "SMS"], variable=self.channel, width=78, height=32, corner_radius=10,
            fg_color=ui.TEAL, button_color="#07564B",
        ).pack(side="left", padx=(0, 7))
        self.notify_button = ui.button(actions, "Send missing-grade notice", self.notify, width=172, state="disabled")
        self.notify_button.pack(side="left")
        self.status = ui.label(panel, "Enter a student ID to see grades and prerequisites.", color=ui.MUTED)
        self.status.pack(fill="x", padx=13)
        self.tree = ui.table(panel, (
            ("code", "Course", 80), ("title", "Descriptive title", 165),
            ("term", "Semester", 72), ("grade", "Grade", 52),
            ("status", "Status", 89), ("prereq", "Prerequisites", 113),
            ("action", "Enrollment action", 156),
        ))
        if student_id:
            self.load()

    def load(self):
        identifier = self.student_id.get().strip()
        if not identifier:
            messagebox.showinfo("Appraisal", "Enter a student ID.", parent=self)
            return
        self.appraisal = None
        self.render()
        try:
            database = DatabaseHandler()
            try:
                self.appraisal = load_student_appraisal(database, identifier, include_model=True)
            finally:
                database.close_db_connection()
        except Exception as error:
            self.status.configure(text=f"Could not load appraisal: {error}")
            return
        self.render()

    def render(self):
        self.tree.delete(*self.tree.get_children())
        self.print_button.configure(state="normal" if self.appraisal else "disabled")
        active = self.appraisal and self.appraisal.missing_grades() and self.notice_poll is None
        self.notify_button.configure(state="normal" if active else "disabled")
        if not self.appraisal:
            self.heading.configure(text="Student appraisal")
            return
        appraisal = self.appraisal
        self.heading.configure(text=f"{appraisal.classification} · {appraisal.student_id}")
        model = f"ML advisory: {appraisal.model_estimate}" if appraisal.model_estimate else "ML advisory: unavailable or uncertain"
        self.status.configure(text=f"{appraisal.name} · {len(appraisal.missing_grades())} missing grades · {model}")
        for index, course in enumerate(appraisal.courses):
            self.tree.insert("", "end", values=(
                course.code, course.title, course.term, course.grade if course.grade is not None else "—",
                course.status if course.has_attempt else "Not yet taken",
                ", ".join(course.prerequisites), course_action(course) if course.term == self.term.get() else "",
            ), tags=("oddrow",) if index % 2 else ())

    def export_pdf(self):
        if not self.appraisal:
            return
        school_year = self.school_year.get().strip()
        parts = school_year.split("-")
        if len(parts) != 2 or any(len(part) != 4 or not part.isdecimal() for part in parts) or int(parts[1]) != int(parts[0]) + 1:
            messagebox.showinfo("Pre-registration", "Enter a school year such as 2026-2027.", parent=self)
            return
        path = filedialog.asksaveasfilename(parent=self, defaultextension=".pdf", filetypes=[("PDF", "*.pdf")])
        if path:
            try:
                write_preregistration(path, self.appraisal, self.term.get(), school_year)
                self.status.configure(text="Pre-registration form saved.")
            except Exception as error:
                messagebox.showerror("Pre-registration", str(error), parent=self)

    def export_irregular(self):
        path = filedialog.asksaveasfilename(parent=self, defaultextension=".csv", filetypes=[("CSV", "*.csv")])
        if not path:
            return
        term = self.term.get()
        try:
            database = DatabaseHandler()
            try:
                appraisals = [
                    load_student_appraisal(database, student[0])
                    for student in database.list_student_directory(irregular=True)
                ]
            finally:
                database.close_db_connection()
            with open(path, "w", encoding="utf-8-sig", newline="") as output:
                writer = csv.writer(output)
                writer.writerow(("Student ID", "Name", "Classification", "Semester", "Course", "Title", "Grade status", "Enrollment action", "Unmet prerequisites"))
                for appraisal in appraisals:
                    courses = appraisal.enrollment(term)
                    if not courses:
                        writer.writerow((appraisal.student_id, appraisal.name, "Irregular", term, "", "", "", "No outstanding courses", ""))
                    for course in courses:
                        writer.writerow((appraisal.student_id, appraisal.name, "Irregular", term,
                                         course.code, course.title, course.status if course.has_attempt else "Not yet taken",
                                         course_action(course), ", ".join(course.blocked_by)))
            self.status.configure(text=f"Irregular-student report saved for semester {term}.")
        except Exception as error:
            messagebox.showerror("Irregular-student report", str(error), parent=self)

    def notify(self):
        appraisal = self.appraisal
        if not appraisal or not appraisal.missing_grades() or self.notice_poll is not None:
            return
        channel = self.channel.get()
        count = len(appraisal.missing_grades())
        if not messagebox.askyesno("Send notice", f"Send {appraisal.name} a {channel} notice for {count} outstanding grade requirement(s)?", parent=self):
            return
        self.notify_button.configure(state="disabled")
        self.status.configure(text=f"Submitting {channel} notice…")
        result = Future()

        def submit():
            try:
                send_missing_grade_notice(appraisal, channel)
                result.set_result(None)
            except Exception as error:
                result.set_exception(error)

        def poll():
            if not result.done():
                self.notice_poll = self.after(80, poll)
                return
            self.notice_poll = None
            self.render()
            try:
                result.result()
            except ValueError as error:
                messagebox.showerror("Student notice", str(error), parent=self)
            except Exception:
                logging.exception("Student notice failed")
                messagebox.showerror("Student notice", f"The {channel} provider did not accept the notice.", parent=self)
            else:
                self.status.configure(text=f"{channel} provider accepted the notice.")

        Thread(target=submit, daemon=True).start()
        self.notice_poll = self.after(80, poll)

    def destroy(self):
        if self.notice_poll is not None:
            self.after_cancel(self.notice_poll)
        super().destroy()

