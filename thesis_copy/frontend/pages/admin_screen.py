"""Administrator workspace for student records, staff accounts, and analytics."""

from collections import Counter
import logging
import re
import tkinter as tk
from tkinter import messagebox, ttk

import customtkinter as ctk

from backend.data.database import DatabaseHandler, SEMESTER_TABLES

BG = "#F0F5F4"
PAPER = "#FFFFFF"
INK = "#163036"
MUTED = "#526970"
LINE = "#D4E1DF"
TEAL = "#087465"
HOVER = "#075C52"
NAVY = "#12353D"
ERROR = "#9F2F32"
SURFACE_RADIUS = 18
CONTROL_RADIUS = 11

STUDENT_COLUMNS = (
    "ID_NO", "LAST_NAME", "FIRST_NAME", "MIDDLE_NAME", "YR", "SEX",
    "EMAIL_ADDRESS", "ENROLLED_YEAR", "student_type", "is_active",
)


def font(size, weight="normal"):
    return ctk.CTkFont("Segoe UI", size, weight)


def text(parent, value, size=14, weight="normal", color=INK, **kwargs):
    return ctk.CTkLabel(
        parent, text=value, font=font(size, weight), text_color=color, anchor="w", **kwargs,
    )


def action(parent, value, command, primary=False, **kwargs):
    return ctk.CTkButton(
        parent, text=value, command=command, height=34, corner_radius=CONTROL_RADIUS,
        font=font(13, "bold"), fg_color=TEAL if primary else "#E5F1EE",
        text_color=PAPER if primary else NAVY, hover_color=HOVER if primary else "#CEDFDA",
        **kwargs,
    )


def student_name(student):
    first_middle = " ".join(part for part in (student[2], student[3]) if part)
    return f"{student[1]}, {first_middle}"


class BarChart(ctk.CTkFrame):
    def __init__(self, parent, title, empty_text, color):
        super().__init__(parent, fg_color=PAPER, border_color=LINE, border_width=1, corner_radius=SURFACE_RADIUS)
        text(self, title, 17, "bold").pack(fill="x", padx=16, pady=(12, 4))
        self.canvas = tk.Canvas(self, bg=PAPER, highlightthickness=0, height=160)
        self.canvas.pack(fill="x", padx=16, pady=(0, 14))
        self.canvas.bind("<Configure>", self.draw)
        self.empty_text = empty_text
        self.color = color
        self.rows = []

    def set_rows(self, rows):
        self.rows = list(rows)
        self.canvas.configure(height=max(130, 28 * len(self.rows) + 12))
        self.draw()

    def draw(self, event=None):
        canvas = self.canvas
        canvas.delete("all")
        if not self.rows:
            canvas.create_text(2, 26, text=self.empty_text, anchor="w", fill=MUTED, font=("Segoe UI", 10))
            return
        width = canvas.winfo_width()
        if width < 100:
            return
        left = min(114, width // 3)
        track = max(18, width - left - 45)
        peak = max(count for _, count in self.rows) or 1
        for index, (label, count) in enumerate(self.rows):
            y = 11 + index * 28
            canvas.create_text(2, y + 8, text=label, fill=INK, font=("Segoe UI", 10), anchor="w")
            canvas.create_rectangle(left, y, left + track, y + 16, fill="#EAF2F0", width=0)
            if count:
                canvas.create_rectangle(
                    left, y, left + max(2, track * count / peak), y + 16, fill=self.color, width=0,
                )
            canvas.create_text(width - 2, y + 8, text=f"{count:,}", fill=INK, font=("Segoe UI", 10, "bold"), anchor="e")


class AdminScreen(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color=BG, corner_radius=0)
        self.controller = controller
        self.students = []
        self.accounts = []
        self.selected_student = {}
        self.selected_account = {}

        header = ctk.CTkFrame(self, fg_color=NAVY, corner_radius=SURFACE_RADIUS)
        header.pack(fill="x", padx=17, pady=(12, 0))
        text(header, "Administration", 26, "bold", PAPER).pack(side="left", padx=22, pady=15)
        action(header, "Main menu", self.controller.show_main_menu, width=94).pack(side="right", padx=(6, 20))
        action(header, "Refresh data", self.refresh, primary=True, width=98).pack(side="right")

        self.tabs = ctk.CTkTabview(
            self, fg_color=BG, corner_radius=CONTROL_RADIUS, anchor="nw", segmented_button_fg_color="#E0EBE8",
            segmented_button_selected_color=TEAL, segmented_button_selected_hover_color=HOVER,
            segmented_button_unselected_color="#829C97", segmented_button_unselected_hover_color="#617E79",
            text_color=PAPER,
        )
        self.tabs.pack(fill="both", expand=True, padx=17, pady=(4, 0))
        for name in ("Overview", "Students", "Staff accounts"):
            self.tabs.add(name)

        self.footer = text(self, "", 12, color=MUTED)
        self.footer.pack(fill="x", padx=23, pady=(0, 6))
        self.build_overview()
        self.build_students()
        self.build_accounts()
        self.refresh()

    def build_overview(self):
        page = ctk.CTkScrollableFrame(
            self.tabs.tab("Overview"), fg_color=BG, corner_radius=0, scrollbar_button_color=LINE,
        )
        page.pack(fill="both", expand=True)
        page.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="dashboard")
        text(page, "Student overview", 23, "bold").grid(row=0, column=0, columnspan=4, sticky="ew", pady=(4, 11))
        self.metrics = {}
        for index, name in enumerate(("Students", "Active students", "Inactive students", "Pending staff")):
            card = ctk.CTkFrame(page, fg_color=PAPER, border_width=1, border_color=LINE, corner_radius=SURFACE_RADIUS)
            card.grid(row=1, column=index, padx=(0, 8), sticky="nsew")
            text(card, name, 12, color=MUTED).pack(fill="x", padx=12, pady=(10, 0))
            number = text(card, "—", 27, "bold", TEAL)
            number.pack(fill="x", padx=12, pady=(0, 9))
            self.metrics[name] = number

        self.cohorts = BarChart(page, "Students by entry year", "No enrollment years recorded", TEAL)
        self.levels = BarChart(page, "Students by year level", "No year levels recorded", "#326D94")
        self.grades = BarChart(page, "Term grade outcomes", "No grade records available", "#74579D")
        self.cohorts.grid(row=2, column=0, columnspan=2, sticky="nsew", padx=(0, 8), pady=(12, 0))
        self.levels.grid(row=2, column=2, columnspan=2, sticky="nsew", padx=(0, 8), pady=(12, 0))
        self.grades.grid(row=3, column=0, columnspan=4, sticky="ew", padx=(0, 8), pady=(12, 10))

    def make_table(self, parent, columns):
        frame = ctk.CTkFrame(parent, fg_color=PAPER, border_width=1, border_color=LINE, corner_radius=SURFACE_RADIUS)
        frame.pack(fill="both", expand=True, pady=(8, 0))
        frame.grid_rowconfigure(0, weight=1)
        frame.grid_columnconfigure(0, weight=1)
        style = ttk.Style(self)
        style.configure(
            "Admin.Treeview", background=PAPER, fieldbackground=PAPER, foreground=INK, rowheight=31,
            borderwidth=0, font=("Segoe UI", 10),
        )
        style.configure("Admin.Treeview.Heading", font=("Segoe UI", 10, "bold"), foreground=INK)
        style.map("Admin.Treeview", background=[("selected", TEAL)], foreground=[("selected", PAPER)])
        tree = ttk.Treeview(
            frame, columns=[name for name, _ in columns], show="headings",
            style="Admin.Treeview", selectmode="browse",
        )
        for name, width in columns:
            tree.heading(name, text=name)
            tree.column(name, width=width, minwidth=min(width, 65), anchor="w")
        tree.tag_configure("alternate", background="#F3F8F7")
        y_scroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        x_scroll = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)
        tree.grid(row=0, column=0, sticky="nsew", padx=(12, 0), pady=(12, 0))
        y_scroll.grid(row=0, column=1, sticky="ns", padx=(0, 8), pady=(12, 0))
        x_scroll.grid(row=1, column=0, sticky="ew", padx=(12, 0), pady=(0, 8))
        return tree

    def build_students(self):
        page = self.tabs.tab("Students")
        text(page, "Student records", 23, "bold").pack(fill="x", pady=(4, 7))
        toolbar = ctk.CTkFrame(page, fg_color="transparent")
        toolbar.pack(fill="x")
        self.search = tk.StringVar(master=self)
        ctk.CTkEntry(
            toolbar, textvariable=self.search, placeholder_text="Search by ID, name, or email",
            width=240, height=34, corner_radius=CONTROL_RADIUS, fg_color=PAPER, border_width=1, border_color=LINE, text_color=INK,
        ).pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.student_filter = ctk.CTkOptionMenu(
            toolbar, values=["All statuses", "Active", "Inactive"], command=lambda _: self.render_students(),
            width=116, height=34, corner_radius=CONTROL_RADIUS, fg_color=TEAL, button_color=HOVER,
        )
        self.student_filter.pack(side="left", padx=(0, 8))
        self.edit_button = action(toolbar, "Edit details", self.edit_student, primary=True, state="disabled", width=94)
        self.edit_button.pack(side="left", padx=(0, 8))
        self.student_status_button = action(
            toolbar, "Change status", self.change_student_status, state="disabled", width=115,
        )
        self.student_status_button.pack(side="left")
        self.student_tree = self.make_table(page, (
            ("Student ID", 109), ("Name", 200), ("Year level", 86),
            ("Entry year", 91), ("Type", 100), ("Email", 190), ("Status", 83),
        ))
        self.student_tree.bind("<<TreeviewSelect>>", self.update_student_actions)
        self.student_tree.bind("<Double-1>", lambda event: self.edit_student()
                               if self.student_tree.identify_row(event.y) else None)
        self.search.trace_add("write", lambda *_: self.render_students())
        self.student_count = text(page, "", 12, color=MUTED)
        self.student_count.pack(fill="x", pady=(3, 0))

    def build_accounts(self):
        page = self.tabs.tab("Staff accounts")
        toolbar = ctk.CTkFrame(page, fg_color="transparent")
        toolbar.pack(fill="x", pady=(4, 0))
        text(toolbar, "Staff accounts", 23, "bold").pack(side="left")
        self.account_status_button = action(
            toolbar, "Change status", self.change_account_status, primary=True, state="disabled", width=128,
        )
        self.account_status_button.pack(side="right")
        self.account_tree = self.make_table(page, (
            ("ID", 60), ("Name", 200), ("Email", 225), ("Role", 110), ("Status", 105),
        ))
        self.account_tree.bind("<<TreeviewSelect>>", self.update_account_action)

    def refresh(self):
        try:
            with DatabaseHandler().conn as connection, connection.cursor() as cursor:
                cursor.execute(
                    "SELECT " + ", ".join(STUDENT_COLUMNS) +
                    " FROM student_information ORDER BY LAST_NAME, FIRST_NAME, ID_NO"
                )
                students = cursor.fetchall()
                cursor.execute(
                    "SELECT id, username, email, role, is_active FROM admin_management "
                    "ORDER BY is_active, username, id"
                )
                accounts = cursor.fetchall()
                grades = self.grade_counts(cursor)
        except Exception:
            logging.exception("Unable to load admin data")
            self.footer.configure(text="Could not load admin data. Use Refresh data to retry.", text_color=ERROR)
            return
        self.students = students
        self.accounts = accounts
        self.render_students()
        self.render_accounts()
        self.render_overview(grades)
        self.footer.configure(text="", text_color=MUTED)

    @staticmethod
    def grade_counts(cursor):
        cursor.execute(
            """
            SELECT CASE WHEN grade_status = 'No Grade' AND grade IS NOT NULL
                       THEN IF(grade <= 3, 'Passed', 'Failed')
                       ELSE grade_status END AS outcome,
                   COUNT(*)
            FROM student_grades GROUP BY outcome
            """
        )
        counts = Counter(dict(cursor.fetchall()))
        for level, table in SEMESTER_TABLES.items():
            semester = "1st" if level.endswith(".1") else "2nd"
            cursor.execute(
                f"""
                SELECT IF(legacy.GRADES <= 3, 'Passed', 'Failed') AS outcome, COUNT(*)
                FROM {table} legacy
                WHERE legacy.GRADES BETWEEN 1 AND 5 AND NOT EXISTS (
                    SELECT 1
                    FROM student_grades g
                    JOIN curriculum_regular cr
                      ON cr.curriculum_id = g.curriculum_id AND cr.COURSE_NO = g.COURSE_NO
                    WHERE g.ID_NO = legacy.ID_NO AND g.COURSE_NO = legacy.COURSE_NO
                      AND g.school_year = legacy.SCHOOL_YEAR AND g.semester = %s
                      AND cr.YEAR_LEVEL = %s
                )
                GROUP BY outcome
                """, (semester, level),
            )
            counts.update(dict(cursor.fetchall()))
        return counts

    def render_overview(self, grades):
        active = sum(bool(row[9]) for row in self.students)
        for name, count in zip(self.metrics, (
            len(self.students), active, len(self.students) - active,
            sum(not row[4] for row in self.accounts),
        )):
            self.metrics[name].configure(text=f"{count:,}")
        cohorts = Counter(row[7] or "Unspecified" for row in self.students)
        levels = Counter(row[4] or "Unspecified" for row in self.students)
        cohort_years = sorted(key for key in cohorts if key != "Unspecified")
        recent = [(key, cohorts[key]) for key in cohort_years[-6:]]
        older = sum(cohorts[key] for key in cohort_years[:-6])
        if older:
            recent.insert(0, ("Earlier years", older))
        if cohorts["Unspecified"]:
            recent.append(("Unspecified", cohorts["Unspecified"]))
        self.cohorts.set_rows(recent)
        self.levels.set_rows(sorted(levels.items()))
        self.grades.set_rows([(key, grades[key]) for key in (
            "Passed", "Failed", "INC", "Dropped", "Withdrawn", "No Grade",
        ) if grades.get(key)])

    @staticmethod
    def fill_tree(tree, rows):
        selected = tree.selection()
        tree.delete(*tree.get_children())
        for index, row in enumerate(rows):
            tree.insert("", "end", iid=str(row[0]), values=row, tags=("alternate",) if index % 2 else ())
        if selected and tree.exists(selected[0]):
            tree.selection_set(selected[0])

    def render_students(self):
        terms = self.search.get().casefold().split()
        state = self.student_filter.get()
        matching = []
        for row in self.students:
            searchable = f"{row[0]} {student_name(row)} {row[6]}".casefold()
            status = "Active" if row[9] else "Inactive"
            if (state == "All statuses" or state == status) and all(term in searchable for term in terms):
                matching.append((row[0], student_name(row), row[4], row[7] or "", row[8], row[6], status))
        self.selected_student = {str(row[0]): row for row in self.students}
        self.fill_tree(self.student_tree, matching)
        self.update_student_actions()
        self.student_count.configure(text=f"{len(matching):,} of {len(self.students):,} students")

    def render_accounts(self):
        self.selected_account = {str(row[0]): row for row in self.accounts}
        self.fill_tree(self.account_tree, [
            (*row[:4], "Active" if row[4] else "Inactive") for row in self.accounts
        ])
        self.update_account_action()

    def update_student_actions(self, event=None):
        selected = self.student_tree.selection()
        row = self.selected_student.get(selected[0]) if selected else None
        self.edit_button.configure(state="normal" if row else "disabled")
        self.student_status_button.configure(
            state="normal" if row else "disabled",
            text=("Inactivate" if row[9] else "Reactivate") if row else "Change status",
        )

    def update_account_action(self, event=None):
        selected = self.account_tree.selection()
        row = self.selected_account.get(selected[0]) if selected else None
        self.account_status_button.configure(
            state="normal" if row else "disabled",
            text=("Deactivate" if row[4] else "Approve / activate") if row else "Change status",
        )

    def edit_student(self):
        selected = self.student_tree.selection()
        if not selected:
            return
        row = self.selected_student[selected[0]]
        dialog = ctk.CTkToplevel(self, fg_color=PAPER)
        dialog.title(f"Edit student · {row[0]}")
        dialog.transient(self.winfo_toplevel())
        dialog.geometry("425x520")
        dialog.minsize(365, 450)
        form = ctk.CTkScrollableFrame(dialog, fg_color=PAPER)
        form.pack(fill="both", expand=True, padx=14, pady=(8, 0))
        text(form, f"Student {row[0]}", 21, "bold").pack(fill="x", pady=(0, 10))
        fields = {}
        for index, title in (
            (1, "Last name"), (2, "First name"), (3, "Middle name"),
            (4, "Year level"), (5, "Sex"), (6, "Email address"), (7, "Entry school year"),
        ):
            text(form, title, 12, "bold").pack(fill="x")
            entry = ctk.CTkEntry(form, height=33, corner_radius=CONTROL_RADIUS, fg_color=BG, border_color=LINE, text_color=INK)
            entry.insert(0, row[index] or "")
            entry.pack(fill="x", pady=(0, 5))
            fields[index] = entry
        feedback = text(form, "", 12, color=ERROR, wraplength=310, justify="left")
        feedback.pack(fill="x")
        buttons = ctk.CTkFrame(dialog, fg_color=PAPER)
        buttons.pack(fill="x", padx=18, pady=12)
        action(buttons, "Cancel", dialog.destroy, width=80).pack(side="right")
        action(buttons, "Save changes", lambda: save(), primary=True, width=106).pack(side="right", padx=(0, 8))

        def save():
            values = [entry.get().strip() for entry in fields.values()]
            try:
                self.save_student_details(row[0], values)
            except ValueError as error:
                feedback.configure(text=str(error))
                return
            except Exception:
                logging.exception("Could not save student details")
                feedback.configure(text="Could not save student details. Please try again.")
                return
            dialog.destroy()
            self.refresh()

        dialog.grab_set()
        dialog.bind("<Escape>", lambda _: dialog.destroy())
        fields[1].focus_set()

    @staticmethod
    def save_student_details(student_id, values):
        last, first, middle, year, sex, email, entry_year = values
        if not last or not first or not year or not sex:
            raise ValueError("First name, last name, year level, and sex are required.")
        if any(len(value) > 100 for value in (last, first, middle, year, email)) or len(sex) > 25:
            raise ValueError("One or more fields exceed their maximum length.")
        if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            raise ValueError("Enter a valid email address.")
        if entry_year and (
            not re.fullmatch(r"\d{4}-\d{4}", entry_year)
            or int(entry_year[5:]) != int(entry_year[:4]) + 1
        ):
            raise ValueError("Enter a school year such as 2025-2026.")
        with DatabaseHandler().conn as connection, connection.cursor() as cursor:
            cursor.execute("SELECT ID_NO FROM student_information WHERE ID_NO = %s FOR UPDATE", (student_id,))
            if not cursor.fetchone():
                raise ValueError("This student record no longer exists.")
            cursor.execute(
                """
                UPDATE student_information SET
                    LAST_NAME=%s, FIRST_NAME=%s, MIDDLE_NAME=%s, YR=%s, SEX=%s,
                    EMAIL_ADDRESS=%s, ENROLLED_YEAR=%s
                WHERE ID_NO=%s
                """, (last, first, middle, year, sex, email, entry_year or None, student_id),
            )
            connection.commit()

    def change_student_status(self):
        selected = self.student_tree.selection()
        if not selected:
            return
        row = self.selected_student[selected[0]]
        active = not row[9]
        name = student_name(row)
        if active:
            if not messagebox.askyesno("Reactivate student", f"Reactivate {name}?", parent=self):
                return
            self.apply_student_status(row[0], True, None)
            return
        dialog = ctk.CTkInputDialog(
            title="Inactivate student", text=f"Enter a reason for inactivating {name}.",
        )
        reason = dialog.get_input()
        if reason is not None:
            reason = reason.strip()
            if not reason or len(reason) > 255:
                messagebox.showerror("Reason required", "Enter a reason of 1–255 characters.", parent=self)
                return
            self.apply_student_status(row[0], False, reason)

    def apply_student_status(self, student_id, active, reason):
        try:
            with DatabaseHandler().conn as connection, connection.cursor() as cursor:
                cursor.callproc("sp_set_student_active", (student_id, int(active), reason, None))
        except Exception:
            logging.exception("Could not change student status")
            messagebox.showerror("Student status", "Could not change the student's status.", parent=self)
            return
        self.refresh()

    def change_account_status(self):
        selected = self.account_tree.selection()
        if not selected:
            return
        row = self.selected_account[selected[0]]
        active = not row[4]
        verb = "Activate" if active else "Deactivate"
        if not messagebox.askyesno("Staff account", f"{verb} {row[1]}'s account?", parent=self):
            return
        try:
            handler = DatabaseHandler()
            try:
                handler.update_user_status(row[0], active)
            finally:
                handler.close_db_connection()
        except Exception:
            logging.exception("Could not change staff account status")
            messagebox.showerror("Staff account", "Could not update this account.", parent=self)
            return
        self.refresh()

