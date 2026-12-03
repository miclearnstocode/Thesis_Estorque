"""Read-only Dean's List results and eligibility checks."""

import tkinter as tk
from tkinter import messagebox

import customtkinter as ctk

from frontend.components import academic_ui as ui
from backend.data.database import DatabaseHandler


PERIODS = {
    "All periods": None,
    "Semester 1": "1st",
    "Semester 2": "2nd",
    "Summer": "Summer",
    "Annual": "Annual",
}
PERIOD_LABELS = {code: label for label, code in PERIODS.items()}
ALL_YEARS = "All years"


class DeansListScreen(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color=ui.BACKGROUND, corner_radius=0)
        ui.header(self, "Dean’s List", master.show_main_menu)

        filters = ui.card(self)
        filters.pack(fill="x", padx=17, pady=(0, 9))
        controls = ctk.CTkFrame(filters, fg_color="transparent")
        controls.pack(fill="x", padx=13, pady=11)
        controls.grid_columnconfigure(2, weight=1)
        self.year = tk.StringVar(master=self, value=ALL_YEARS)
        self.period = tk.StringVar(master=self, value="All periods")
        self.search = tk.StringVar(master=self)
        self.year_menu = self.add_filter(controls, "School year", self.year, [ALL_YEARS], 0)
        self.add_filter(controls, "Period", self.period, list(PERIODS), 1)
        ui.label(controls, "Student", bold=True).grid(row=0, column=2, sticky="w")
        entry = ctk.CTkEntry(
            controls, textvariable=self.search, height=34, corner_radius=10,
            fg_color=ui.BACKGROUND, border_color=ui.BORDER, text_color=ui.INK,
        )
        entry.grid(row=1, column=2, sticky="ew", padx=(0, 8))
        ui.button(controls, "Refresh", self.refresh, width=76).grid(row=1, column=3, padx=(0, 7))
        ui.button(controls, "Check eligibility", self.preview, primary=True, width=119).grid(row=1, column=4)

        results = ui.card(self)
        results.pack(fill="both", expand=True, padx=17, pady=(0, 13))
        self.heading = ui.label(results, "Saved Dean’s Lists", 18, True)
        self.heading.pack(fill="x", padx=13, pady=(10, 0))
        self.status = ui.label(results, "", color=ui.MUTED)
        self.status.pack(fill="x", padx=13)
        self.tree = ui.table(results, (
            ("id", "Student ID", 109), ("name", "Student name", 192),
            ("year", "School year", 100), ("period", "Period", 120),
            ("level", "Year level", 74), ("gwa", "GWA", 62),
            ("units", "Units", 53), ("worst", "Worst grade", 89),
        ))
        self.rows = []
        self.empty_message = "No saved Dean’s List results for these filters."
        self.search.trace_add("write", lambda *_: self.render_rows())
        self.refresh()

    def add_filter(self, parent, caption, variable, values, column):
        ui.label(parent, caption, bold=True).grid(row=0, column=column, sticky="w")
        dropdown = ctk.CTkOptionMenu(
            parent, values=values, variable=variable, command=lambda _: self.refresh(),
            height=34, width=128, corner_radius=10, dynamic_resizing=False,
            fg_color=ui.BACKGROUND, button_color="#CBE3DD", button_hover_color="#BDD9D2",
            text_color=ui.INK, dropdown_fg_color=ui.SURFACE, dropdown_text_color=ui.INK,
        )
        dropdown.grid(row=1, column=column, padx=(0, 8))
        return dropdown

    def refresh(self):
        self.heading.configure(text="Saved Dean’s Lists")
        self.empty_message = "No saved Dean’s List results for these filters."
        self.rows = []
        try:
            database = DatabaseHandler()
            try:
                years = [ALL_YEARS, *database.deans_list_years()]
                self.year_menu.configure(values=years)
                if self.year.get() not in years:
                    self.year.set(ALL_YEARS)
                school_year = None if self.year.get() == ALL_YEARS else self.year.get()
                self.rows = database.get_deans_list(school_year, PERIODS[self.period.get()])
            finally:
                database.close_db_connection()
        except Exception as error:
            self.empty_message = "Could not load the Dean’s List. Click Refresh to retry."
            messagebox.showerror("Dean’s List", str(error), parent=self)
        self.render_rows()

    def preview(self):
        school_year = self.year.get()
        semester = PERIODS[self.period.get()]
        if school_year == ALL_YEARS or semester is None:
            messagebox.showinfo("Check eligibility", "Select a school year and period first.", parent=self)
            return
        try:
            database = DatabaseHandler()
            try:
                rows = database.deans_list_eligibility(school_year, semester)
            finally:
                database.close_db_connection()
        except Exception as error:
            messagebox.showerror("Check eligibility", str(error), parent=self)
            return
        self.heading.configure(text="Eligible students · Preview")
        self.rows = rows
        self.empty_message = "No students qualify under the saved criteria for this period."
        self.render_rows()

    def render_rows(self):
        terms = self.search.get().casefold().split()
        self.tree.delete(*self.tree.get_children())
        shown = 0
        for student_id, name, year, period, level, gwa, units, worst in self.rows:
            if not all(term in f"{student_id} {name}".casefold() for term in terms):
                continue
            self.tree.insert("", "end", values=(
                student_id, name, year, PERIOD_LABELS.get(period, period), level or "—",
                f"{gwa:.2f}", units, f"{worst:.2f}" if worst is not None else "—",
            ), tags=("oddrow",) if shown % 2 else ())
            shown += 1
        if shown:
            noun = "student" if shown == 1 else "students"
            self.status.configure(text=f"{shown:,} {noun}")
        else:
            self.status.configure(text="No students match this search." if self.rows else self.empty_message)

