import csv
import logging
import os
import subprocess
import tempfile
import textwrap
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.platypus import Table, TableStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.pdfbase.ttfonts import TTFont
import re
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from backend.data.database import DatabaseHandler
from backend.services.student_monitoring import load_student_appraisal, registration_courses
from rapidfuzz import fuzz
import customtkinter as ctk
from CTkMessagebox import CTkMessagebox
from datetime import datetime
from frontend.pages.loginform import LoginForm
from frontend.pages.print_all import BulkStudentPrinter
BG = "#F0F5F4"
PAPER = "#FFFFFF"
INK = "#163036"
MUTED = "#526970"
LINE = "#D4E1DF"
TEAL = "#087465"
NAVY = "#12353D"
SEMESTERS = ("1.1", "1.2", "2.1", "2.2", "3.1", "3.2", "4.1", "4.2")


class StudentScreen(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color=BG, corner_radius=0)
        self.master = master
        self.columns = ('ID_NO', 'STUDENT_NAME', 'YEAR_LEVEL', 'AGE', 'SEX', 'EMAIL_ADDRESS', 'SHS', 'ADDRESS')
        self.curriculum_data = []
        self.curri_data_irreg = []
        self.id_no = None

        header = ctk.CTkFrame(self, fg_color=NAVY, corner_radius=18)
        header.pack(fill="x", padx=17, pady=(12, 10))
        ctk.CTkLabel(
            header, text="Students", font=("Segoe UI", 27, "bold"), text_color=PAPER,
        ).pack(side="left", padx=20, pady=13)
        self.action(header, "Main menu", self.master.show_main_menu).pack(side="right", padx=16)

        navigation = ctk.CTkFrame(self, fg_color="transparent")
        navigation.pack(fill="x", padx=17, pady=(0, 8))
        self.mode_buttons = {}
        for mode, label, command in (
            ("Regular", "Regular students", lambda: self.show_search("Regular")),
            ("Irregular", "Irregular students", self.show_search_irregular),
            ("Summary", "Enrollment summary", self.show_summary),
        ):
            button = self.action(navigation, label, command)
            button.pack(side="left", padx=(0, 8))
            self.mode_buttons[mode] = button

        self.search_frame = ctk.CTkFrame(self, fg_color=PAPER, corner_radius=18, border_width=1, border_color=LINE)
        self.search_frame.pack(fill="x", padx=17, pady=(0, 10))
        results = ctk.CTkFrame(self, fg_color=PAPER, corner_radius=18, border_width=1, border_color=LINE)
        results.pack(fill="both", expand=True, padx=17, pady=(0, 14))
        self.student_list_frame = ctk.CTkFrame(results, fg_color=PAPER, corner_radius=0)
        self.student_list_frame.pack(fill="both", expand=True, padx=15, pady=12)

        style = ttk.Style(self)
        style.configure(
            "Student.Treeview", font=("Segoe UI", 10), rowheight=32,
            background=PAPER, fieldbackground=PAPER, foreground=INK,
        )
        style.configure("Student.Treeview.Heading", font=("Segoe UI", 10, "bold"), foreground=INK)
        style.map("Student.Treeview", background=[("selected", TEAL)], foreground=[("selected", PAPER)])
        self.show_search("Regular")

    @staticmethod
    def action(parent, label, command, primary=False, **kwargs):
        return ctk.CTkButton(
            parent, text=label, command=command, height=34, corner_radius=11,
            font=("Segoe UI", 13, "bold"), fg_color=TEAL if primary else "#E5F1EE",
            hover_color="#075C52" if primary else "#CEDFDA", text_color=PAPER if primary else NAVY,
            **kwargs,
        )

    def switch_mode(self, mode):
        for button_mode, button in self.mode_buttons.items():
            active = button_mode == mode
            button.configure(
                fg_color=TEAL if active else "#E5F1EE", text_color=PAPER if active else NAVY,
                hover_color="#075C52" if active else "#CEDFDA",
            )
        for parent in (self.search_frame, self.student_list_frame):
            for widget in parent.winfo_children():
                widget.destroy()
        self.selected_id_no = None
        self.student_mode = mode

    def show_empty(self, title, detail):
        ctk.CTkLabel(
            self.student_list_frame, text=title, font=("Segoe UI", 20, "bold"), text_color=INK,
        ).pack(pady=(38, 2))
        ctk.CTkLabel(
            self.student_list_frame, text=detail, font=("Segoe UI", 13), text_color=MUTED,
            wraplength=400, justify="center",
        ).pack(padx=14)

    def result_table(self, parent, title, columns, widths, height, expand=False):
        ctk.CTkLabel(parent, text=title, font=("Segoe UI", 16, "bold"), text_color=INK).pack(anchor="w", pady=(0, 4))
        frame = ctk.CTkFrame(parent, fg_color=PAPER, corner_radius=0)
        frame.pack(fill="both", expand=expand, pady=(0, 9))
        frame.grid_rowconfigure(0, weight=1)
        frame.grid_columnconfigure(0, weight=1)
        tree = ttk.Treeview(frame, columns=columns, show="headings", height=height, style="Student.Treeview")
        tree.grid(row=0, column=0, sticky="nsew")
        x_scroll = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
        x_scroll.grid(row=1, column=0, sticky="ew")
        tree.configure(xscrollcommand=x_scroll.set)
        if expand:
            y_scroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
            y_scroll.grid(row=0, column=1, sticky="ns")
            tree.configure(yscrollcommand=y_scroll.set)
        for column, width in zip(columns, widths):
            tree.heading(column, text=column)
            tree.column(column, width=width, minwidth=min(width, 50), anchor="w")
        return tree

    def show_summary(self):
        self.switch_mode("Summary")
        search_frame = ctk.CTkFrame(self.search_frame, fg_color="transparent")
        search_frame.pack(fill="x", padx=13, pady=11)
        self.search_var = tk.StringVar(master=self)
        search_entry = ctk.CTkEntry(
            search_frame, textvariable=self.search_var, height=34, corner_radius=11,
            fg_color=BG, border_color=LINE, text_color=INK, placeholder_text_color=MUTED,
            placeholder_text="Enter student ID or name",
        )
        search_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.action(search_frame, "Search", self.filter_students, primary=True, width=86).pack(side="left")
        search_entry.bind("<Return>", lambda _: self.filter_students())
        self.notebook = ttk.Notebook(self.student_list_frame)

        # Get current school year
        current_year = datetime.now().year
        current_sy = f"{current_year}-{current_year+1}"  # Example: "2024-2025"

        # Connect to the database
        db_handler = DatabaseHandler()
        try:
            #Fetch unenrolled students dynamically for each year level
            self.student_data = {}
            self.unenrolled_students = []

            for year in range(1, 5):  # Loop through 1st to 4th year
                students = db_handler.get_unenrolled_students(year, current_sy)
                self.student_data[f"{year}st Year" if year == 1 else f"{year}nd Year" if year == 2 else f"{year}rd Year" if year == 3 else f"{year}th Year"] = students
                self.unenrolled_students.extend(students)

            # Compute total unenrolled students
            total_unenrolled = len(self.unenrolled_students)
            if total_unenrolled == 0:
                self.treeviews = {}
                self.notebook.destroy()
                self.show_empty("No enrollment records", "No student records match the current enrollment summary.")
                return
                
            self.notebook.pack(fill="both", expand=True)
            # Generate tabs for each year level
            self.treeviews = {}  # Store treeviews for filtering
            for year, students in self.student_data.items():
                tab = ctk.CTkFrame(self.notebook)
                self.notebook.add(tab, text=year)

                tree = self.result_table(
                    tab, year, ("Student ID", "Student name", "Year", "Semester", "Enrollment status"),
                    (125, 220, 75, 85, 135), 8, expand=True,
                )
                tree.tag_configure("oddrow", background="#F3F8F7")

                # Populate the treeview
                for i, student in enumerate(students):
                    full_name = f"{student['LAST_NAME']}, {student['FIRST_NAME']} {student['MIDDLE_NAME']}".strip()
                    tag = "evenrow" if i % 2 == 0 else "oddrow"
                    semester = student.get("SEMESTER", "")
                    tree.insert("", "end", values=(student["ID_NO"], full_name, student["YEAR_LEVEL"], semester,student["ENROLLMENT_STATUS"]), tags=(tag,))

                self.treeviews[year] = tree  # Store treeview reference for filtering
            not_enrolled_count = sum(1 for student in self.unenrolled_students if student.get("ENROLLMENT_STATUS") == "Not Enrolled")
            self.action(
                search_frame, f"Print all ({not_enrolled_count})", self.print_all_not_enrolled,
                state="normal" if not_enrolled_count else "disabled",
            ).pack(side="left", padx=(8, 0))
        except Exception as error:
            messagebox.showerror("Database Error", f"Failed to fetch student data: {error}")
        finally:
            db_handler.close_db_connection()

    def print_all_not_enrolled(self):
        not_enrolled_ids = [student["ID_NO"] for student in self.unenrolled_students if student.get("ENROLLMENT_STATUS") == "Not Enrolled"]
        if not not_enrolled_ids:
            messagebox.showinfo("No Students", "No not enrolled students to print.")
            return
        year_level = "1.1"  # Or get from user selection
        printer = BulkStudentPrinter(self.master, not_enrolled_ids, year_level)
        printer.print_all()

        # After printing, update all to enrolled
        db_handler = DatabaseHandler()
        current_year = datetime.now().year
        school_year = f"{current_year}-{current_year+1}"
        db_handler.update_enrollment_status_bulk(not_enrolled_ids, year_level, school_year)

        # Optionally, refresh the summary or UI
        self.show_summary()

    def filter_students(self):
        #Filters the student Treeview lists based on the search input.
        search_term = self.search_var.get().strip().lower()

        if not search_term:
            messagebox.showwarning("Search Error", "Please enter an ID, last name, or first name.")
            return

        for year, tree in self.treeviews.items():
            # Clear the existing rows in the treeview
            for item in tree.get_children():
                tree.delete(item)

            # Filter the stored student data
            filtered_students = [
                student for student in self.student_data[year]
                if search_term in student["ID_NO"].lower() or
                search_term in student["LAST_NAME"].lower() or
                search_term in student["FIRST_NAME"].lower()
            ]

            # Repopulate the treeview with filtered results
            for i, student in enumerate(filtered_students):
                full_name = f"{student['LAST_NAME']}, {student['FIRST_NAME']} {student['MIDDLE_NAME']}".strip()
                tag = "evenrow" if i % 2 == 0 else "oddrow"
                tree.insert("", "end", values=(student["ID_NO"], full_name, student["YEAR_LEVEL"], student.get("SEMESTER", ""), student["ENROLLMENT_STATUS"]), tags=(tag,))

    def validate_input(self, new_value):
        if len(new_value) > 50:
            return False
        # Allow letters, numbers, and hyphen
        return bool(re.match(r'^[a-zA-Z0-9-]*$', new_value))
    
    def show_search(self, status):
        self.switch_mode(status)
        regular = status == "Regular"
        print_record = self.print_students if regular else self.print_students_irregular
        check_status = self.check_enrollment_status if regular else self.check_enrollment_irregular

        tools = ctk.CTkFrame(self.search_frame, fg_color="transparent")
        tools.pack(fill="x", padx=13, pady=12)
        tools.grid_columnconfigure(0, weight=1)
        self.search_var = tk.StringVar(master=self)
        ctk.CTkLabel(tools, text="Student ID or name", font=("Segoe UI", 13, "bold"), text_color=INK).grid(row=0, column=0, sticky="w")
        self.search_entry = ctk.CTkEntry(
            tools, textvariable=self.search_var, placeholder_text="Search students",
            height=34, corner_radius=11, fg_color=BG, border_color=LINE, text_color=INK, placeholder_text_color=MUTED,
        )
        self.search_entry.grid(row=1, column=0, sticky="ew", padx=(0, 8))
        self.search_entry.bind("<Return>", lambda _: self.filter_student_directory())
        self.action(tools, "Search", self.filter_student_directory, primary=True, width=76).grid(row=1, column=1, padx=(0, 12))

        ctk.CTkLabel(tools, text="Year / semester", font=("Segoe UI", 13, "bold"), text_color=INK).grid(row=0, column=2, sticky="w")
        self.selected_year_semester = tk.StringVar(master=self, value="Select")
        self.year_semester_combobox = ctk.CTkComboBox(
            tools, values=list(SEMESTERS), variable=self.selected_year_semester,
            width=110, height=34, corner_radius=11, state="disabled", fg_color=BG,
            border_color=LINE, text_color=INK, button_color="#CBE3DD", button_hover_color="#BDD9D2",
            command=lambda _: check_status(),
        )
        self.year_semester_combobox.grid(row=1, column=2, padx=(0, 8))
        self.print_button = self.action(tools, "Print form", print_record, width=90, state="disabled")
        self.print_button.grid(row=1, column=3, padx=(0, 8))

        variable = tk.BooleanVar(master=self)
        checkbox = ctk.CTkCheckBox(
            tools, text="Enroll", variable=variable, state="disabled", width=73,
            checkbox_width=17, checkbox_height=17, border_width=2, corner_radius=5,
            fg_color=TEAL, hover_color="#075C52", text_color=INK,
        )
        checkbox.grid(row=1, column=4, padx=(0, 8))
        if regular:
            self.enroll_var, self.enroll_checkbox = variable, checkbox
            checkbox.configure(command=self.update_enroll_label)
            self.action(tools, "Import CSV", self.import_students, width=94).grid(row=1, column=5)
        else:
            self.enroll_vars, self.enroll_checkboxs = variable, checkbox
            checkbox.configure(command=self.update_enroll_labels)

        self.load_student_directory()

    def load_student_directory(self):
        self.selected_id_no = None
        self.print_button.configure(state="disabled")
        self.year_semester_combobox.configure(state="disabled")
        self.selected_year_semester.set("Select")
        if self.student_mode == "Regular":
            self.enroll_var.set(False)
            self.enroll_checkbox.configure(state="disabled")
            self.update_enroll_label()
        else:
            self.enroll_vars.set(False)
            self.enroll_checkboxs.configure(state="disabled")
            self.update_enroll_labels()
        for widget in self.student_list_frame.winfo_children():
            widget.destroy()
        self.directory_rows = []
        toolbar = ctk.CTkFrame(self.student_list_frame, fg_color="transparent")
        toolbar.pack(fill="x")
        self.directory_count = ctk.CTkLabel(toolbar, text="", text_color=MUTED, font=("Segoe UI", 13))
        self.directory_count.pack(side="left")
        self.directory_open = self.action(toolbar, "Open student", self.open_directory_student, width=98, state="disabled")
        self.directory_open.pack(side="right")
        self.directory_tree = self.result_table(
            self.student_list_frame, f"{self.student_mode} students",
            ("Student ID", "Name", "Year level", "Sex", "Email"),
            (112, 235, 85, 70, 215), 8, expand=True,
        )
        self.directory_tree.tag_configure("alternate", background="#F3F8F7")
        self.directory_tree.bind("<<TreeviewSelect>>", self.update_directory_action)
        self.directory_tree.bind("<Double-1>", self.open_directory_student)
        self.directory_tree.bind("<Return>", self.open_directory_student)
        try:
            database = DatabaseHandler()
            try:
                self.directory_rows = database.list_student_directory(irregular=self.student_mode == "Irregular")
            finally:
                database.close_db_connection()
        except Exception:
            logging.exception("Could not load student directory")
            self.directory_count.configure(text="Could not load students. Select this tab to retry.")
            return
        self.filter_student_directory()

    def filter_student_directory(self):
        if not self.directory_tree.winfo_exists():
            self.load_student_directory()
            return
        terms = self.search_var.get().casefold().split()
        self.directory_tree.delete(*self.directory_tree.get_children())
        shown = 0
        for student_id, last, first, middle, year, sex, email in self.directory_rows:
            name = f"{last}, {' '.join(part for part in (first, middle) if part)}"
            searchable = f"{student_id} {last} {first} {middle or ''} {email or ''}".casefold()
            if all(term in searchable for term in terms):
                self.directory_tree.insert(
                    "", "end", iid=student_id, values=(student_id, name, year or "", sex or "", email or ""),
                    tags=("alternate",) if shown % 2 else (),
                )
                shown += 1
        count = f"{shown:,} of {len(self.directory_rows):,} students" if terms else (
            f"{shown:,} students" if shown != 1 else "1 student"
        )
        self.directory_count.configure(text=count if shown else "No matching students." if terms else "No students in this group.")
        self.update_directory_action()

    def update_directory_action(self, event=None):
        if self.directory_open.winfo_exists():
            state = "normal" if self.directory_tree.selection() else "disabled"
            self.directory_open.configure(state=state)

    def open_directory_student(self, event=None):
        if event is not None and event.type == tk.EventType.ButtonPress and not self.directory_tree.identify_row(event.y):
            return
        selection = self.directory_tree.selection()
        if not selection:
            return
        self.search_var.set(selection[0])
        if self.student_mode == "Regular":
            self.search_student()
        else:
            self.search_student_irregular()

    def return_to_student_list(self):
        self.search_var.set("")
        self.load_student_directory()

    def add_directory_back_button(self):
        tools = ctk.CTkFrame(self.student_list_frame, fg_color="transparent")
        tools.pack(fill="x", pady=(0, 9))
        self.action(tools, "Back to student list", self.return_to_student_list, width=135).pack(side="left")
        self.action(tools, "Appraisal & monitoring", self.open_monitoring, width=152).pack(side="right")

    def open_monitoring(self):
        from frontend.pages.monitoring_screen import MonitoringScreen
        student_id = self.selected_id_no
        self.master.show_screen(lambda master: MonitoringScreen(master, student_id), "Monitoring")

    def update_enroll_label(self):
        self.enroll_checkbox.configure(text="Enrolled" if self.enroll_var.get() else "Enroll")

    def check_enrollment_status(self, event=None): #add a year level parameter 
        id_no = self.search_var.get().strip()
        year_level = self.selected_year_semester.get()

        if id_no:
            db_handler = DatabaseHandler()
            try:
                student_data = db_handler.fetch_student_data(id_no, year_level)
                table_exists = student_data["table_exists"]
                has_grades = student_data["has_grades"]
                if table_exists:
                    if has_grades:
                        # If the table exists and has grades, disable the print button
                        self.print_button.configure(state="disabled")
                        messagebox.showinfo("Enrollment Status", "Student has grades for this semester.")
                    else:
                        # If the table exists but has no grades, enable the print button
                        self.print_button.configure(state="normal")
                        messagebox.showinfo("Enrollment Status", f"No Grades yet for {year_level}")
                else:
                    # If the table doesn't exist, enable the print button
                    self.print_button.configure(state="normal")
                    messagebox.showinfo("Enrollment Status", f"Not yet Enrolled {year_level}")

            except Exception as e:
                messagebox.showerror("Database Error", f"An error occurred while checking enrollment status: {str(e)}")
        else:
            # If no ID is entered, disable the print button
            self.print_button.configure(state="disabled")
            messagebox.showwarning("Input Error", f"Please Enter a student ID_NO")
    #i need to fix this 
    def check_prerequisites(self, student_data, selected_year_semester):
        database = DatabaseHandler()
        try:
            appraisal = load_student_appraisal(database, self.selected_id_no)
        finally:
            database.close_db_connection()
        return {"enrollable": [
            {"COURSE_NO": course.code, "DESCRIPTIVE_TITLE": course.title, "UNITS": course.units}
            for course in registration_courses(appraisal, selected_year_semester)
        ], "prerequisite_subjects": []}

    def search_student(self):
        self.selected_id_no = None
        self.print_button.configure(state="disabled")
        id_no = self.search_var.get().strip()
        if not id_no:
            messagebox.showerror("Input Error", "Please enter a valid ID_NO.")
            return
        if not re.match(r'^[\w-]+$', id_no):
            messagebox.showerror("Input Error", "Invalid ID_NO format.")
            return

        for widget in self.student_list_frame.winfo_children():
            widget.destroy()

        year_level = self.selected_year_semester.get()
        db_handler = DatabaseHandler()
        
        try:
            # Implement caching mechanism for frequently searched IDs
            if not hasattr(self, 'student_cache'):
                self.student_cache = {}  # Initialize cache if not exists
                
            # Check cache first
            if id_no in self.student_cache:
                student_data = self.student_cache[id_no]
                print("Retrieved from cache")
            else:
                # If not in cache, fetch from database
                student_data = db_handler.fetch_student_data(id_no, None)
                
                # Cache the result (with a maximum cache size)
                MAX_CACHE_SIZE = 100
                if len(self.student_cache) >= MAX_CACHE_SIZE:
                    # Remove oldest entry if cache is full
                    self.student_cache.pop(next(iter(self.student_cache)))
                self.student_cache[id_no] = student_data
                print("Retrieved from database")

            # Process the student data
            if student_data["curriculum_data"]:
                current_yr = student_data["curriculum_data"][0].get("YR", "1")
                
                # Use set for O(1) lookup time
                completed_semesters = set(db_handler.check_all_tables_for_grades(id_no).keys())
                
                # Use dictionary for O(1) lookup time
                year_semester_mapping = {'1': ['1.1', '1.2'],'2': ['2.1', '2.2'],'3': ['3.1', '3.2'],'4': ['4.1', '4.2']}
                
                # Use dictionary for O(1) lookup time
                semester_conversion = {'first_year_first_semester': '1.1',
                    'first_year_second_semester': '1.2','second_year_first_semester': '2.1',
                    'second_year_second_semester': '2.2','third_year_first_semester': '3.1',
                    'third_year_second_semester': '3.2','fourth_year_first_semester': '4.1',
                    'fourth_year_second_semester': '4.2'}
                
                # Convert to set for O(1) lookup time
                completed_yr_sem = {semester_conversion[sem] for sem in completed_semesters 
                                if sem in semester_conversion}
                
                # Find next semester efficiently
                current_year_semesters = year_semester_mapping.get(str(current_yr), [])
                next_semester = next((sem for sem in current_year_semesters 
                                    if sem not in completed_yr_sem), None)
                
                # If no next semester in current year, calculate next year's first semester
                if not next_semester and str(current_yr) in ("1", "2", "3"):
                    next_yr = str(int(current_yr) + 1)
                    next_semester = f"{next_yr}.1"
                
                # Update UI
                if next_semester:
                    self.selected_year_semester.set(next_semester)
                    print(f"Setting semester to: {next_semester}")
                else:
                    self.selected_year_semester.set("Select")
                    print("No next semester found")

        except Exception as e:
            CTkMessagebox(title="Database Error", message=f"An error occurred while fetching student data: {str(e)}")
            return
        
        if not student_data["curriculum_data"]:
            self.show_empty("Student not found", "Check the student ID or try the other student group.")
            return

        self.add_directory_back_button()
        self.year_semester_combobox.configure(state="readonly")
        self.tree = self.result_table(
            self.student_list_frame, "Student profile", ("Student ID", "Name", "Year", "Age", "Sex", "Email"),
            (115, 195, 62, 62, 75, 180), 1,
        )

        # Maintain a set of inserted ID_NO to avoid duplicates
        inserted_ids = set()

        for row in student_data["curriculum_data"]:
            student_id = row.get("ID_NO", "")
            if student_id not in inserted_ids:
                self.tree.insert("", "end", values=(student_id,
                    row.get("STUDENT_NAME", ""),row.get("YR", ""),
                    row.get("AGE", ""), row.get("SEX", ""), row.get("EMAIL_ADDRESS", "")))
                self.student_name = row.get("STUDENT_NAME", "")  
                self.year_level = row.get("YR", "")
                self.sex = row.get("SEX","")
                self.age = row.get("AGE","")
                inserted_ids.add(student_id)

        self.curriculum_tree = self.result_table(
            self.student_list_frame, "Curriculum and grades",
            ("Course no.", "Descriptive title", "Year level", "Units", "Lec", "Lab", "Prerequisite", "Grade"),
            (105, 240, 84, 58, 54, 54, 132, 65), 7, expand=True,
        )

        displayed_courses = set()
        # Check if the data is not empty
        if student_data["curriculum_regular_data"]:
            current_year = None
            year_totals = {'units': 0, 'lec': 0, 'lab': 0}
            sorted_curriculum = sorted(student_data["curriculum_regular_data"],
            key=lambda x: ( float(x.get('YEAR_LEVEL', '0')), x.get('COURSE_NO', '')))
            def wrap_text(text, width=30):
                """Function to wrap text to multiple lines"""
                import textwrap
                return '\n'.join(textwrap.wrap(text, width=width))
            
            for i, row in enumerate(sorted_curriculum):
                if row:
                    course_key = (row.get('COURSE_NO', '').strip(), row.get('YEAR_LEVEL', ''))
                    if course_key in displayed_courses:
                        continue
                    displayed_courses.add(course_key)
                    # Convert values to strings
                    course_no = row.get('COURSE_NO', '').strip()
                    descriptive_title = wrap_text(row.get('DESCRIPTIVE_TITLE', '').strip(), width=40)
                    year_level = row.get('YEAR_LEVEL', '')
                    units = row.get('UNITS', '')
                    lec = row.get('LEC', '')
                    lab = row.get('LAB', '')
                    prerequisite = wrap_text(row.get('PREREQUISITE', '').strip(), width=18)

                    # If year level changes, insert total row for previous year
                    if current_year is not None and current_year != year_level:
                        total_values = [ "","Total", "",str(int(year_totals['units'])), str(int(year_totals['lec'])), str(int(year_totals['lab'])),"",""]
                        self.curriculum_tree.insert("", "end", values=total_values, tags=('total',))
                        
                        #empty row after total
                        self.curriculum_tree.insert("", "end", values=[""] * 8, tags=('empty_row',))
                        # Reset totals for new year
                        year_totals = {'units': 0, 'lec': 0, 'lab': 0}

                    current_year = year_level
                    
                    # Add to running totals
                    try:
                        year_totals['units'] += float(units) if units else 0
                        year_totals['lec'] += float(lec) if lec else 0
                        year_totals['lab'] += float(lab) if lab else 0
                    except ValueError:
                        pass  # Handle cases where conversion to float fails

                    grade = " "  # Default grade if not found
                    if student_data["grades_data"]:
                        for table, grades in student_data["grades_data"].items():
                            normalized_grades = {k.strip(): v for k, v in grades.items()}
                            if course_no in normalized_grades:
                                grade = normalized_grades[course_no]
                                break
                            for grade_course, grade_value in normalized_grades.items():
                                if fuzz.partial_ratio(course_no, grade_course) >= 100:
                                    grade = grade_value
                                    break

                    values = [course_no, descriptive_title, year_level, units, lec, lab, prerequisite, grade]

                    if not str(grade).strip():
                        tag = 'no_grade'
                    else:
                        tag = 'evenrow' if i % 2 == 0 else 'oddrow'

                    self.curriculum_tree.insert("", "end", values=values, tags=(tag,))

            # Insert total for the last year
            if current_year is not None:
                total_values = ["","Total", "", str(int(year_totals['units'])), str(int(year_totals['lec'])), str(int(year_totals['lab'])), "", ""]
                self.curriculum_tree.insert("", "end", values=total_values, tags=('total',))
                # Add empty row after final total
                empty_row = ["", "", "", "", "", "", "", ""]
                self.curriculum_tree.insert("", "end", values=empty_row, tags=('empty_row',))
        else:
            print("No data in curriculum_regular_data")

        # Configure tag colors
        self.curriculum_tree.tag_configure('empty_row', background='white', font=('Helvetica', 12))
        self.curriculum_tree.tag_configure('oddrow', background="#F3F8F7")
        self.curriculum_tree.tag_configure('evenrow', background='#FFFFFF')
        self.curriculum_tree.tag_configure('no_grade', foreground='red')
        self.curriculum_tree.tag_configure('total', background="#DCEEE9", font=('Helvetica', 12))  # Grey background for total rows

        # Store the retrieved student ID for later use in printing
        self.selected_id_no = id_no
        self.print_button.configure(state="normal" if self.selected_year_semester.get() in SEMESTERS else "disabled")

    def get_grade_for_course(self, grades_data, course_no):
        # Remove any leading/trailing whitespace from the course number
        course_no = course_no.strip()
        
        # Look for an exact match first
        if course_no in grades_data:
            return grades_data[course_no]
        
        # If not found, look for a match ignoring leading/trailing spaces
        for key, value in grades_data.items():
            if key.strip() == course_no:
                return value
        
        return ""
    
    def enable_enrollment_and_save(self, id_no):
        #Enables the enrollment checkbox and updates the database with the enrolled year.
        # Enable the checkbox
        if hasattr(self, 'enroll_var'):
            self.enroll_var.set(True)
            self.enroll_checkbox.configure(state="normal")
            self.update_enroll_label()

        # Get current year and the next academic year
        enrolled_year = datetime.now().year
        to_be_enrolled_years = f"{enrolled_year}-{enrolled_year + 1}"  # Example: "2025-2026"

        # Fetch student details
        db_handler = DatabaseHandler()
        try:
            student_data = db_handler.fetch_student_data(id_no, self.selected_year_semester.get())

            if student_data and student_data["curriculum_data"]:
                # Save to the database
                self.saving_student(id_no, enrolled_year, to_be_enrolled_years)
                messagebox.showinfo("Success", "Student enrollment status updated.")
            else:
                messagebox.showerror("Error", "No student data found.")

        except Exception as e:
            messagebox.showerror("Database Error", f"Failed to update enrollment status: {str(e)}")
    def saving_student(self, id_no, enrolled_year, school_year):
        """Save the student's enrollment record.
        :param id_no: Student ID number
        :param enrolled_year: Numeric year (e.g., 2025)
        :param school_year: School year string (e.g., '2025-2026')"""
        db_handler = DatabaseHandler()
        try:
            db_handler.create_enrollment_table()
            db_handler.save_enrollment(id_no, school_year)
        except Exception as e:
            messagebox.showerror("Database Error", f"Failed to save enrollment: {str(e)}")
            
    def print_students(self):
        self.enroll_var.set(True)
        self.update_enroll_label()
        if not self.selected_id_no:
            messagebox.showinfo("No Student Selected", "Please search for a student first.")
            return

        id_no = self.selected_id_no
        year_level = self.selected_year_semester.get()

        if not year_level:
            messagebox.showerror("Input Error", "Please select a year and semester.")
            return

        db_handler = DatabaseHandler()
        self.enable_enrollment_and_save(id_no)
        try:
            self.curriculum_data = db_handler.fetch_student_data(id_no, year_level)
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred while fetching curriculum data: {str(e)}")
            return

        if not hasattr(self, 'curriculum_data') or not self.curriculum_data:
            messagebox.showerror("Error", "No curriculum data found")
            return
        
        # Create a new window for printing
        print_window = tk.Toplevel(self)
        print_window.title("Pre-Registration Form")
        print_window.geometry("794x1123")
        print_window.resizable(False, False)

        # Create a frame to hold the canvas and scrollbar together
        scrollable_frame = tk.Frame(print_window)
        scrollable_frame.pack(fill="both", expand=True)

        canvas = tk.Canvas(scrollable_frame, width=794, height=1123)
        canvas.pack(side="left", fill="both", expand=True)

        # Create a CTkScrollbar for the canvas
        scrollbar = ctk.CTkScrollbar(scrollable_frame, orientation="vertical", command=canvas.yview)
        scrollbar.pack(side="right", fill="y")

        # Configure the canvas to work with the scrollbar
        canvas.configure(yscrollcommand=scrollbar.set)

        print_frame = ttk.Frame(canvas)
        canvas.create_window((20, 0), window=print_frame, anchor="center")

        # Heading
        heading_label = ttk.Label(print_frame, text="COMPUTER STUDIES DEPARTMENT", font=("Times New Roman", 18, "bold"))
        heading_label.pack(pady=(20, 10), anchor="center")

        pre_reg_label = ttk.Label(print_frame, text="PRE-REGISTRATION FORM", font=("Times New Roman", 18, "bold"))
        pre_reg_label.pack(pady=(10, 20))

        # Block of content on the left
        left_frame = tk.Frame(print_frame, padx=10)
        left_frame.pack(side=tk.TOP, anchor="w", pady=(0, 10), fill="x")
        name_frame = tk.Frame(left_frame)
        name_frame.pack(fill= "x", pady=(0,10))

        curriculum_data = self.curriculum_data.get("curriculum_data",[])
        if not curriculum_data:
            messagebox.showerror("Error", "No student data found to print.")
            print_window.destroy()
            return
        # Fetch student details for display (assuming only one student is fetched)
        student_details = curriculum_data[0]  # Assuming at least one record exists
        student_name = student_details.get("STUDENT_NAME", "")
        year = student_details.get("YR", "")
        sex = student_details.get("SEX", "")
        age = student_details.get("AGE", "") 
        parent_mo = student_details.get("PARENT_GUARDIAN", "")
        cellphone_number = student_details.get("PHONE_NUMBER", "")
        address = student_details.get("ADDRESS", "")

        # Configure the grid columns
        name_frame.columnconfigure(0, weight=1)
        name_frame.columnconfigure(1, weight=1)
        name_frame.columnconfigure(2, weight=1)

        # Add labels to the grid
        ttk.Label(name_frame, text=f"Name:  {student_name}", font=("Times New Roman", 12)).grid(row=0, column=0, sticky="w")
        ttk.Label(name_frame, text=f"Sex:  {sex}", font=("Times New Roman", 12)).grid(row=0, column=1, sticky="we")
        ttk.Label(name_frame, text=f"Age:  {age}", font=("Times New Roman", 12)).grid(row=0, column=2, sticky="we")
        ttk.Label(left_frame, text=f"Course/Year Level:  {year}", font=("Times New Roman", 12)).pack(anchor="w")
        ttk.Label(left_frame, text=f"Address:  {address}", font=("Times New Roman", 12)).pack(anchor="w")
        ttk.Label(left_frame, text=f"Parent/Guardian:  {parent_mo}", font=("Times New Roman", 12)).pack(anchor="w")
        ttk.Label(left_frame, text=f"Contact No:  +63{cellphone_number}", font=("Times New Roman", 12)).pack(anchor="w")

        # Table to display course information
        table_frame = tk.Frame(print_frame, padx=10, pady=10)
        table_frame.pack(side=tk.TOP, fill="both", expand=True)

        # Create Treeview for course information
        table_columns = ("Course No", "Descriptive Title", "Units", "Faculty")
        self.treeview = ttk.Treeview(table_frame, columns=table_columns, show="headings")

        # Set font
        style = ttk.Style()
        style.configure("Treeview.Heading", font=("Times New Roman", 12), background="#4a7a8c")
        style.configure("Treeview", font=("Times New Roman", 12,))
        for column in table_columns:
            self.treeview.column(column, anchor="center", width=180)
            self.treeview.heading(column, text=column, anchor="center")

        self.treeview.pack(expand=True, fill="both")

        # Get prerequisite analysis
        prerequisite_analysis = self.check_prerequisites(self.curriculum_data, self.selected_year_semester.get())

        total_units = 0
        seen_courses = set()

        # Add current semester courses
        for subject in prerequisite_analysis['enrollable']:
            course_no = subject.get('COURSE_NO', '')
            if course_no not in seen_courses:
                row_tuple = (
                    course_no,
                    subject.get('DESCRIPTIVE_TITLE', ''),
                    subject.get('UNITS', ''),
                    ''  # Faculty
                )
                self.treeview.insert("", "end", values=row_tuple)
                seen_courses.add(course_no)
                try:
                    units = int(subject.get('UNITS', 0))
                except (ValueError, TypeError):
                    units = 0
                total_units += units

        # Add prerequisite subjects with red background
        for subject in prerequisite_analysis['prerequisite_subjects']:
            course_no = subject.get('COURSE_NO', '')
            if course_no not in seen_courses:
                row_tuple = (
                    course_no,
                    subject.get('DESCRIPTIVE_TITLE', ''),
                    subject.get('UNITS', ''),
                    ''  # Faculty
                )
                self.treeview.insert("", "end", values=row_tuple, tags=('prerequisite',))
                seen_courses.add(course_no)
                try:
                    units = int(subject.get('UNITS', 0))
                except (ValueError, TypeError):
                    units = 0
                total_units += units

        # Add total units row
        self.treeview.insert("", "end", values=("Total", "", total_units, ""))

        # Configure tag for prerequisite subjects
        self.treeview.tag_configure('prerequisite', foreground='red')  #red for prerequisite subjects

        # Certification and signature area
        cert_frame = tk.Frame(print_frame, padx=10)
        cert_frame.pack(side=tk.TOP, pady=(0, 10), fill="x")

        cert_label = ttk.Label(cert_frame, text="This is to certify that the student indicated above is qualified to enroll this_______________", font=("Times New Roman", 12))
        cert_label.pack(anchor="w")

        # Create a frame for the signature area
        signature_frame = tk.Frame(cert_frame, padx=20)
        signature_frame.pack(side=tk.RIGHT, pady=(30, 10), anchor="se")

        # Add the underscore label
        underscore_label = ttk.Label(signature_frame, text="_______________________", font=("Times New Roman", 11))
        underscore_label.pack(anchor="e")  # Align to the end (right side)

        ttk.Label(signature_frame, text="Name and Signature of Student", font=("Times New Roman", 11)).pack(anchor="se")

        # Left side (west)
        noted_frame = tk.Frame(print_frame, padx=10)
        noted_frame.pack(side=tk.LEFT, pady=(10, 0), anchor="sw")

        ttk.Label(noted_frame, text="Noted:", font=("Times New Roman", 11)).pack(anchor="w", pady=(10, 0))
        ttk.Label(noted_frame, text="MAREVIC P. NAVA, MSCS", font=("Times New Roman", 11)).pack(anchor="w", pady=(0, 0))
        ttk.Label(noted_frame, text="Program Chair, BSCS", font=("Times New Roman", 11)).pack(anchor="w", pady=(0, 10))

        # Right side (east)
        received_frame = tk.Frame(print_frame, padx=10)
        received_frame.pack(side=tk.RIGHT, pady=(10, 0), anchor="sw")

        ttk.Label(received_frame, text="Received:", font=("Times New Roman", 12)).pack(anchor="sw", pady=(10, 0))
        ttk.Label(received_frame, text="MARIA JONACEL B. SAZON", font=("Times New Roman", 11)).pack(anchor="sw", pady=(0,0))
        ttk.Label(received_frame, text="College Registrar", font=("Times New Roman", 11)).pack(anchor="sw", pady=(0, 10))
        
        print_frame.update_idletasks()  # Update "requested size" from children
        canvas.config(scrollregion=canvas.bbox("all"))
        # Optional: Bind the scrollbar to the canvas for better scrolling experience
        def on_canvas_configure(event):
            canvas.configure(scrollregion=canvas.bbox("all"))

        print_frame.bind("<Configure>", on_canvas_configure)
        print_window.focus_set()
        print_window.bind('<Control-p>', lambda event: self.print_content(print_window))

    def print_content(self, print_window):

        # Create a sanitized filename from student name
        def sanitize_filename(name):
            # Remove invalid filename characters and replace spaces with underscores
            invalid_chars = '<>:"/\\|?*'
            filename = ''.join(c for c in name if c not in invalid_chars)
            filename = filename.replace(' ', '_')
            return filename

        # Create filename with student name and timestamp
        student_filename = sanitize_filename(self.student_name)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        pdf_filename = f"{student_filename}_{timestamp}.pdf"
        
        # Create the PDF in temp directory with custom filename
        temp_dir = tempfile.gettempdir()
        pdf_path = os.path.join(temp_dir, pdf_filename)

        # Year level mapping
        year_mapping = {'1': '1st Year', '2': '2nd Year', '3': '3rd Year', '4': '4th Year'}
        formatted_year = year_mapping.get(str(self.year_level), self.year_level)
        # Get current school year
        db_handler = DatabaseHandler()
        current_school_year = db_handler.get_latest_school_year(self.selected_id_no)

        # Create the PDF
        c = canvas.Canvas(pdf_path, pagesize=A4)
        c.setTitle(pdf_filename)
        width, height = A4

        pdfmetrics.registerFont(TTFont('TimesNewRoman', 'C://Windows//Fonts//times.ttf'))
        pdfmetrics.registerFont(TTFont('TimesNewRoman-Bold', 'timesbd.ttf'))
        c.setFont('TimesNewRoman', 12)
        curriculum_data = self.curriculum_data.get("curriculum_data",[])
        if not curriculum_data:
            messagebox.showerror("Error", "No student data found to print.")
            print_window.destroy()
            return
        student_details = curriculum_data[0]
        student_name = student_details.get("STUDENT_NAME", "")
        year = student_details.get("YR", "")
        sex = student_details.get("SEX", "")
        age = student_details.get("AGE", "") 
        parent_mo = student_details.get("PARENT_GUARDIAN", "")
        cellphone_number = student_details.get("PHONE_NUMBER", "")
        address = student_details.get("ADDRESS", "")
        image_path = LoginForm.resource_path("Image/Header.jpg")  # Update this path to your image
        header_height = 80  
        c.drawImage(image_path, 0, height - header_height, width=width, height=header_height)

        header_space = 150 
        y = height - header_space
        y = height - 100
        # Set the font to bold
        c.setFont("TimesNewRoman-Bold", 14)
        c.drawCentredString(width / 2, y, "COMPUTER STUDIES DEPARTMENT")
        y -= 20
        c.drawCentredString(width / 2, y, "PRE-REGISTRATION FORM")
        y -= 30
        c.drawCentredString(width / 2, y, f"A.Y. {current_school_year or '______'}")
        y -= 20  
        c.drawCentredString(width / 2, y, f"{formatted_year}")
        y -= 30 
        # Reset the font to normal
        c.setFont("TimesNewRoman", 14)

        c.drawString(40, y, f"Name: {student_name}")
        c.drawString(285, y, f"Sex: {sex}")
        c.drawString(450, y,f"Age: {age}")
        y -= 20
        c.drawString(40, y, f"Course/Year Level: {self.year_level}")
        y -= 20
        c.drawString(40, y, f"Address: {address}")
        y -= 20
        c.drawString(40, y, f"Parent/Guardian: {parent_mo}")
        y -= 20
        c.drawString(40, y, f"Contact No: +63{cellphone_number}")
        y -= 20


        table_columns = ["Course Number", "Course Title", "Unit Credit", "Faculty"]
        data = [table_columns]

        total_units = 0
        seen_rows = set()

        # Get prerequisite analysis
        prerequisite_analysis = self.check_prerequisites(self.curriculum_data, self.selected_year_semester.get())

        # Add current semester courses
        for subject in prerequisite_analysis['enrollable']:
            course_no = subject.get('COURSE_NO', '')
            if course_no not in seen_rows:
                descriptive_title = textwrap.fill(subject.get('DESCRIPTIVE_TITLE', ''), 40)
                units = subject.get('UNITS', 0)
                faculty = ""

                data.append([course_no, descriptive_title, units, faculty])
                seen_rows.add(course_no)
                try:
                    unit = int(units)
                except (ValueError, TypeError):
                    unit = 0
                total_units += unit

        # Add prerequisite subjects
        for subject in prerequisite_analysis['prerequisite_subjects']:
            course_no = subject.get('COURSE_NO', '')
            if course_no not in seen_rows:
                descriptive_title = textwrap.fill(subject.get('DESCRIPTIVE_TITLE', ''), 40)
                units = subject.get('UNITS', 0)
                faculty = ""

                data.append([course_no, descriptive_title, units, faculty])
                seen_rows.add(course_no)
                try:
                    unit = int(units)
                except (ValueError, TypeError):
                    unit = 0
                total_units += unit

        data.append(["Total ", "", total_units])

        # Calculate dynamic row heights based on content
        row_heights = []
        for row in data:
            max_lines = max(len(str(cell).split('\n')) for cell in row)
            row_heights.append(max(20, max_lines * 15))  # Minimum 20, or 15 points per line

        # Update Table creation with row heights
        t = Table(data, 
                 colWidths=[1.5*inch, 3.5*inch, 1*inch, 1.5*inch],
                 rowHeights=row_heights)

        # Keep existing table styles
        t.setStyle(TableStyle([
            ('GRID', (0,0), (-1,-1), 0.5, colors.black),  # Grid lines
            ('BOX', (0,0), (-1,-1), 0.5, colors.black),  # Border around the table
            ('FONTNAME', (0,0), (-1,-1), 'TimesNewRoman'),
            ('FONTSIZE', (0,0), (-1,-1), 12),
            ('ALIGN', (0,0), (-1,-1), 'CENTER'),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('FONTNAME', (0,0), (-1,0), 'TimesNewRoman-Bold'),
            ('FONTSIZE', (0,0), (-1,0), 12),
            ('FONTNAME', (0,1), (0,-1), 'TimesNewRoman-Bold'),  # Bold font for Course No
            ('FONTNAME', (2,-1), (2,-1), 'TimesNewRoman-Bold'),
        ]))

        # Draw the table on the canvas
        w, h = t.wrapOn(c, width, height)
        t.drawOn(c, 30, y - h)

        # Move down a bit to avoid overwriting
        y -= h + 40

        # Certification and signature area
        c.drawString(50, y, f"This is to certify that the student indicated above is qualified to enroll this A.Y. {current_school_year or '_______________'}")
        y -= + 50
        c.drawString(390, y, "__________________________")
        y -= 20
        c.drawString(400, y, "Name and Signature of Student")
        
        #initial y position
        y -= 50

        #starting y position for alignment purposes
        start_y = y

        # Draw the "Noted:" section on the left
        c.drawString(40, start_y, "Noted:")
        y = start_y - 30
        c.drawString(40, y, "MAREVIC P. NAVA, MSCS")
        y -= 20
        c.drawString(40, y, "Program Chair, BSCS")

        # Reset y to the starting position for the "Received:" section
        y = start_y

        # Draw the "Received:" section on the right
        c.drawRightString(410, y, "Received:")
        y -= 30
        c.drawRightString(515, y, "MARIA JONACEL B. SAZON")
        y -= 20
        c.drawRightString(462, y, "College Registrar")        
        
        # Draw footer image
        footer_image_path = LoginForm.resource_path("Image/Foota.jpg")  # Update this path to your footer image
        footer_height = 80  # Adjust height as needed
        c.drawImage(footer_image_path, 0, 0, width=width, height=footer_height)
        # Save the PDF
        c.save()

        try:
            if os.name == 'nt':  # Windows
                chrome_path = r'c:/Program Files/Google/Chrome/Application/chrome.exe'
                if os.path.exists(chrome_path):
                    if os.path.exists(pdf_path):
                        subprocess.run([chrome_path, pdf_path], shell=False)
                    else:
                        messagebox.showerror("Printing Error", "PDF file not found.")
                else:
                    chrome_path = r'c:/Program Files/Google/Chrome/Application/chrome.exe'
                    if os.path.exists(chrome_path):
                        if os.path.exists(pdf_path):
                            subprocess.run([chrome_path, pdf_path], shell=False)
                        else:
                            messagebox.showerror("Printing Error", "PDF file not found.")
                    else:
                        messagebox.showerror("Printing Error", "Google Chrome executable not found.")
            else:
                messagebox.showerror("Printing Error", "Printing is only supported on Windows.")
        except Exception as e:
            messagebox.showerror("Printing Error", f"An error occurred while printing: {str(e)}")
        finally:
            print_window.destroy()
        
    def show_search_irregular(self):
        self.show_search("Irregular")

    def update_enroll_labels(self):
        self.enroll_checkboxs.configure(text="Enrolled" if self.enroll_vars.get() else "Enroll")

    def check_enrollment_irregular(self, event=None):
        student_id = self.selected_id_no
        self.print_button.configure(state="disabled")
        if not student_id:
            return
        try:
            database = DatabaseHandler()
            try:
                appraisal = load_student_appraisal(database, student_id)
            finally:
                database.close_db_connection()
            term = self.selected_year_semester.get()
            if term not in SEMESTERS:
                term = next((item for item in SEMESTERS if appraisal.enrollment(item)), "Select")
                self.year_semester_combobox.set(term)
            self.print_button.configure(state="normal" if term in SEMESTERS else "disabled")
        except Exception as error:
            logging.exception("Could not load irregular enrollment eligibility")
            messagebox.showerror("Enrollment status", str(error), parent=self)

    def check_prerequisites_irregular(self, appraised_data, selected_year_semester):
        database = DatabaseHandler()
        try:
            appraisal = load_student_appraisal(database, self.selected_id_no)
        finally:
            database.close_db_connection()
        return {
            "enrollable_subject": [
                {"course_no": course.code, "descriptive_title": course.title, "units": course.units}
                for course in registration_courses(appraisal, selected_year_semester)
            ],
            "prerequisite_subject": [], "corequisite_subject": [], "failed_subject": [], "no_grade_course": [],
        }

    def search_student_irregular(self):
        self.selected_id_no = None
        self.print_button.configure(state="disabled")
        identifier = self.search_var.get().strip()
        if not identifier:
            messagebox.showerror("Input Error", "Please enter a valid id no  or last name")
            return

        # Clear any previous widgets
        for widget in self.student_list_frame.winfo_children():
            widget.destroy() 

        if not self.validate_input(identifier):
            messagebox.showerror("Input Error", "Enter a student ID using letters, numbers, or hyphens.")
            return

        db_handler = DatabaseHandler()
        try:
            self.appraised_data = db_handler.fetch_irregular_students(identifier)
            if self.appraised_data:
                # Get current year from appraised_curriculum
                current_yr = self.appraised_data[0].get('year')  # This gets the 'year' column value
                print(f"Student's current year from appraised curriculum: {current_yr}")
                
            if not self.appraised_data:
                self.show_empty("Student not found", "No appraisal was found for this student ID.")
                return
            self.add_directory_back_button()
            self.year_semester_combobox.configure(state="readonly")
            self.tree = self.result_table(
                self.student_list_frame, "Student profile", ("Student ID", "Name", "Year", "Age", "Sex", "Email"),
                (115, 195, 62, 62, 75, 180), 1,
            )

            self.student_record = {}
            # Insert student data
            if self.appraised_data:
                student_info = self.appraised_data[0] 
                # Concatenate name fields with proper formatting
                last_name = student_info.get("last_name", "").strip()
                first_name = student_info.get("first_name", "").strip()
                middle_name = student_info.get("middle_name", "").strip()
                student_name = f"{last_name} {first_name} {middle_name}".strip()
                self.tree.insert("", "end", values=(student_info.get("id_no", ""),
                    student_name, student_info.get("year", ""),
                    student_info.get("age", ""), student_info.get("sex", ""), student_info.get("email_address", "")))
                self.student_name_irreg = student_name            
                self.year = student_info.get("year", "")
                self.sex_irreg = student_info.get("sex", "")
                self.age_irreg = student_info.get("age", "")

            self.curriculum_tree = self.result_table(
                self.student_list_frame, "Appraised curriculum",
                ("Course no.", "Descriptive title", "Year level", "Units", "Lec", "Lab", "Prerequisite", "Grade"),
                (105, 240, 84, 58, 54, 54, 132, 65), 7, expand=True,
            )
            if  self.appraised_data:
                irreg_current_year = None
                year_total = {'units': 0, 'lec': 0, 'lab': 0}

                # Insert curriculum data
                for i, row in enumerate(self.appraised_data):
                    course_no = row.get('course_no', '').strip()
                    descriptive_title = row.get('descriptive_title', '').strip()
                    year_level = str(row.get('year_level', ''))
                    units = str(row.get('units', ''))
                    lec = str(row.get('lec', ''))
                    lab = str(row.get('lab', ''))
                    prerequisite = row.get('prerequisite', '').strip()
                    grade = str(row.get('grades', ''))
                    grade = '' if grade == '0.00' else grade

                    if irreg_current_year is not None and  irreg_current_year != year_level:
                        total_values = ["", "Total", "",str(int(year_total['units'])), str(int(year_total['lec'])),str(int(year_total['lab'])), "", ""]
                        self.curriculum_tree.insert("", 'end', values=total_values, tags=('total',))

                        #empty rows
                        empty_rows = ["", "", "", "", "", "", "", ""]
                        self.curriculum_tree.insert("", "end", values=empty_rows, tags=('empty_row',))

                        # Reset totals for new year
                        year_total = {'units': 0, 'lec': 0, 'lab': 0}
                    
                    irreg_current_year = year_level
                        # Add to running totals
                    try:
                        year_total['units'] += float(units) if units else 0
                        year_total['lec'] += float(lec) if lec else 0
                        year_total['lab'] += float(lab) if lab else 0
                    except ValueError:
                        pass  # Handle cases where conversion to float fails
                    values = [course_no, descriptive_title, year_level, units, lec, lab, prerequisite, grade]

                    # Determine the tag based on grade and row number
                    if grade is None or grade.strip() == '':
                        tag = '0.00'
                    else:
                        tag = 'evenrow' if i % 2 == 0 else 'oddrow'

                    self.curriculum_tree.insert("", "end", values=values, tags=(tag,))
                        # After the loop, check if the last semester was "4.2" and insert totals
                if irreg_current_year == "4.2":
                    total_values = ["", "Total", "", str(int(year_total['units'])), str(int(year_total['lec'])), str(int(year_total['lab'])), "", ""]
                    self.curriculum_tree.insert("", 'end', values=total_values, tags=('total',))

                    # Empty rows
                    empty_rows = ["", "", "", "", "", "", "", ""]
                    self.curriculum_tree.insert("", "end", values=empty_rows, tags=('empty_row',))          
            # Configure tag colors
            self.curriculum_tree.tag_configure('oddrow', background="#F3F8F7")
            self.curriculum_tree.tag_configure('evenrow', background='#FFFFFF')
            self.curriculum_tree.tag_configure('0.00', foreground= 'red')  # Light red for rows with no grade

            # Store the retrieved student ID for later use in printing
            self.selected_id_no = identifier
            self.check_enrollment_irregular()
        except Exception as e:
            messagebox.showerror("Database Error", str(e))

    def print_students_irregular(self):
        self.enroll_vars.set(True)
        self.update_enroll_labels()
        if not self.selected_id_no:
            messagebox.showinfo("No Student Selected", "Please search for a student first.")
            return

        id_no = self.selected_id_no
        year_level = self.selected_year_semester.get()

        if not year_level:
            messagebox.showerror("Input Error", "Please select a year and semester.")
            return

        db_handler = DatabaseHandler()
        try:
            # Fetch irregular student data
            self.curri_data_irreg = db_handler.fetch_irregular_students(id_no)

        except Exception as e:
            messagebox.showerror("Error", f"An error occurred while fetching curriculum data: {str(e)}")
            return

        if not self.curri_data_irreg:
            messagebox.showinfo("No Curriculum Data", "No curriculum data found for the selected semester.")
            return 

        # Create a new window for printing
        print_window = tk.Toplevel(self)
        print_window.title("Pre-Registration Form")
        print_window.geometry("794x1123")

        canvas = tk.Canvas(print_window, width=794, height=1123)
        canvas.pack()

        print_frame = ttk.Frame(canvas)
        canvas.create_window((0, 0), window=print_frame, anchor="nw")

        # Heading
        heading_label = ttk.Label(print_frame, text="COMPUTER STUDIES DEPARTMENT", font=("Times New Roman", 18, "bold"))
        heading_label.pack(pady=(20, 10), anchor="center")

        pre_reg_label = ttk.Label(print_frame, text="PRE-REGISTRATION FORM", font=("Times New Roman", 18, "bold"))
        pre_reg_label.pack(pady=(10, 20))

        # Block of content on the left
        left_frame = tk.Frame(print_frame, padx=10)
        left_frame.pack(side=tk.TOP, anchor="w", pady=(0, 10), fill="x")
        name_frame = tk.Frame(left_frame)
        name_frame.pack(fill= "x", pady=(0,10))
        # Fetch student details for display (assuming only one student is fetched)
        student_details = self.curri_data_irreg[0]  # Assuming at least one record exists
        student_name = self.student_name_irreg
        self.year = student_details.get("year", "")
        self.sex_irreg = student_details.get("sex", "")
        self.age_irreg = student_details.get("age", "") 

        # Configure the grid columns
        name_frame.columnconfigure(0, weight=1)
        name_frame.columnconfigure(1, weight=1)
        name_frame.columnconfigure(2, weight=1)

        # Add labels to the grid
        ttk.Label(name_frame, text=f"Name: {student_name}", font=("Times New Roman", 12)).grid(row=0, column=0, sticky="w")
        ttk.Label(name_frame, text=f"Sex: {self.sex_irreg}", font=("Times New Roman", 12)).grid(row=0, column=1, sticky="we")
        ttk.Label(name_frame, text=f"Age: {self.age_irreg}", font=("Times New Roman", 12)).grid(row=0, column=2, sticky="we")
        ttk.Label(left_frame, text=f"Course/Year Level: {self.year}", font=("Times New Roman", 12)).pack(anchor="w")
        ttk.Label(left_frame, text="Address:_____________________________", font=("Times New Roman", 12)).pack(anchor="w")
        ttk.Label(left_frame, text="Parent/Guardian:______________________", font=("Times New Roman", 12)).pack(anchor="w")
        ttk.Label(left_frame, text="Contact No:__________________________", font=("Times New Roman", 12)).pack(anchor="w")

        # Button to select fallback subject
        fallback_button = ctk.CTkButton(left_frame, bg_color="transparent", corner_radius= 30, text_color="black" ,text="Select Special Class", command=self.select_fallback_subject)
        fallback_button.pack(anchor="w", pady=(10, 0))
        # Table to display course information
        table_frame = tk.Frame(print_frame, padx=10, pady=10)
        table_frame.pack(side=tk.TOP, fill="both", expand=True)


        # Create Treeview for course information
        table_columns = ("Course No", "Descriptive Title", "Units", "Faculty")
        self.treeview = ttk.Treeview(table_frame, columns=table_columns, show="headings")

        # Set font
        style = ttk.Style()
        style.configure("Treeview.Heading", font=("Times New Roman", 12, 'bold'))
        style.configure("Treeview", font=("Times New Roman", 12,))
        for column in table_columns:
            self.treeview.column(column, anchor="center", width=200)
            self.treeview.heading(column, text=column, anchor="center")

        self.treeview.pack(expand=True, fill="both")

        # Create dictionaries to store subjects by their type
        subject_groups = {'enrollable': [],'no_grade': [],'prerequisite': [],'failed': []}

        # Check prerequisites
        prereq_analysis = self.check_prerequisites_irregular(self.curri_data_irreg, self.selected_year_semester.get())
        total_units = 0
        seen_courses = set()

        # Collect enrollable subjects first
        for subject in prereq_analysis['enrollable_subject']:
            if isinstance(subject, dict):
                course_no = subject.get('course_no', '')
                if course_no not in seen_courses:
                    subject_groups['enrollable'].append({'data': (course_no,
                            subject.get('descriptive_title', ''),
                            subject.get('units', ''),''),'tag': '',
                        'units': subject.get('units', 0)})
                    seen_courses.add(course_no)

        # Define a comprehensive mapping of year levels to allowed no-grade course semesters
        no_grade_semester_mapping = {
            '2.1': ['1.1'],    # For 2.1, only 1.1 no-grade courses are allowed
            '2.2': ['1.2'],    # For 2.2, only 1.2 no-grade courses are allowed
            '3.1': ['2.1'],    # For 3.1, only 2.1 no-grade courses are allowed
            '3.2': ['2.2'],    # For 3.2, only 2.2 no-grade courses are allowed
            '4.1': ['3.1'],    # For 4.1, only 3.1 no-grade courses are allowed
            '4.2': ['3.2']     # For 4.2, only 3.2 no-grade courses are allowed
        }

        # Collect no grade courses with semester-based limitation
        semester_no_grade_courses = {'1.1': [], '1.2': [], '2.1': [], '2.2': [], '3.1': [], '3.2': [], '4.1': [], '4.2': []}

        # Get the selected year semester
        selected_year_semester = str(self.selected_year_semester.get())

        # Collect no grade courses
        for subject in prereq_analysis['no_grade_course']:
            course_no = subject.get('course_no', '')
            subject_year_level = str(subject.get('year_level', ''))
            
            # Check if the current selection has specific no-grade course restrictions
            if selected_year_semester in no_grade_semester_mapping:
                allowed_semesters = no_grade_semester_mapping[selected_year_semester]
                
                # Check if the subject's year level is in the allowed semesters
                if subject_year_level in allowed_semesters:
                    # Ensure only one no-grade course is added for the allowed semester
                    if not semester_no_grade_courses[subject_year_level]:
                        subject_groups['no_grade'].append({
                            'data': (course_no,subject.get('descriptive_title', ''),
                                subject.get('units', 0),
                                ''),'tag': 'no_grade', 'units': subject.get('units', 0)})
                        semester_no_grade_courses[subject_year_level].append(course_no)
                        seen_courses.add(course_no)
            
            # Handle special case for year levels before 2.1 (if needed)
            elif selected_year_semester in ['1.1', '1.2']:
                # For 1.1 and 1.2, allow all no-grade courses
                if subject_year_level in semester_no_grade_courses and not semester_no_grade_courses[subject_year_level]:
                    subject_groups['no_grade'].append({
                        'data': (course_no, subject.get('descriptive_title', ''),
                            subject.get('units', 0),
                            ''),'tag': 'no_grade','units': subject.get('units', 0)})
                    semester_no_grade_courses[subject_year_level].append(course_no)
                    seen_courses.add(course_no)


        # Collect prerequisite subjects
        for subject in prereq_analysis['prerequisite_subject']:
            course_no = subject.get('course_no', '')
            if course_no not in seen_courses:
                subject_groups['prerequisite'].append({'data': (course_no,
                        subject.get('descriptive_title', ''),
                        subject.get('units', ''),''),
                    'tag': 'prerequisite',
                    'units': subject.get('units', 0)})
                seen_courses.add(course_no)

        # Collect failed subjects
        for subject in prereq_analysis['failed_subject']:
            if isinstance(subject, dict):
                course_no = subject.get('course_no', '')
                if course_no not in seen_courses:
                    subject_groups['failed'].append({
                        'data': (
                            course_no,
                            subject.get('descriptive_title', ''),
                            subject.get('units', ''),
                            ''
                        ),
                        'tag': 'failed',
                        'units': subject.get('units', 0)
                    })
                    seen_courses.add(course_no)

        # Now insert subjects in the desired order
        display_order = ['enrollable', 'no_grade', 'prerequisite', 'failed']
        total_units = 0

        for category in display_order:
            for subject in subject_groups[category]:
                self.treeview.insert(
                    "",
                    "end",
                    values=subject['data'],
                    tags=(subject['tag'],) if subject['tag'] else ()
                )
                try:
                    units = int(subject['units'])
                except (ValueError, TypeError):
                    units = 0
                total_units += units

        # Add total units row
        self.treeview.insert("", "end", values=("Total", "", total_units, ""))

        # Configure tags for different types of subjects
        self.treeview.tag_configure('prerequisite', foreground='red')
        self.treeview.tag_configure('failed', foreground='blue')
        self.treeview.tag_configure('no_grade', foreground='gray')

        # Certification and signature area
        cert_frame = tk.Frame(print_frame, padx=10)
        cert_frame.pack(side=tk.TOP, pady=(0, 10), fill="x")

        cert_label = ttk.Label(cert_frame, text="This is to certify that the student indicated above is qualified to enroll this_______________", font=("Times New Roman", 12))
        cert_label.pack(anchor="w")

        # Create a frame for the signature area
        signature_frame = tk.Frame(cert_frame, padx=20)
        signature_frame.pack(side=tk.RIGHT, pady=(30, 10), anchor="se")

        # Add the underscore label
        underscore_label = ttk.Label(signature_frame, text="_______________________", font=("Times New Roman", 11))
        underscore_label.pack(anchor="e")  # Align to the end (right side)

        # Add the name and signature label below the underscore
        name_signature_label = ttk.Label(signature_frame, text="Name and Signature of Student", font=("Times New Roman", 11))
        name_signature_label.pack(anchor="e", pady=(5, 10))  # Add some top padding for spacing

        # Create a frame to contain both noted and received sections
        footer_frame = tk.Frame(print_frame, width=794)
        footer_frame.pack(pady=(10, 10), fill="x")

        # Configure the grid to have two equal columns
        footer_frame.columnconfigure(0, weight=1)
        footer_frame.columnconfigure(1, weight=1)

        # Left side (west) - Noted
        noted_frame = tk.Frame(footer_frame, padx=10)
        noted_frame.grid(row=0, column=0, sticky="w", padx=(10, 5))

        ttk.Label(noted_frame, text="Noted:", font=("Times New Roman", 11)).pack(anchor="w", pady=(10, 0))
        ttk.Label(noted_frame, text="MAREVIC P. NAVA, MSCS", font=("Times New Roman", 11)).pack(anchor="w", pady=(0, 0))
        ttk.Label(noted_frame, text="Program Chair, BSCS", font=("Times New Roman", 11)).pack(anchor="w", pady=(0, 10))

        # Right side (east) - Received
        received_frame = tk.Frame(footer_frame, padx=10)
        received_frame.grid(row=0, column=1, sticky="sw", padx=(5, 10))

        ttk.Label(received_frame, text="Received:", font=("Times New Roman", 11)).pack(anchor="sw", pady=(10, 0), padx=(0, 10))
        ttk.Label(received_frame, text="MARIA JONACEL B. SAZON", font=("Times New Roman", 11)).pack(anchor="sw", pady=(0, 0), padx=(0,10))
        ttk.Label(received_frame, text="College Registrar", font=("Times New Roman", 11)).pack(anchor="sw", pady=(0, 10), padx=(0, 10))
        
        print_window.focus_set()
        print_window.bind('<Control-p>', lambda event: self.print_content_irregular(print_window))
    
    def select_fallback_subject(self):
        # Open a new window to select a fallback subject
        fallback_window = tk.Toplevel(self)
        fallback_window.title("Special Class")
        fallback_window.geometry("500x400")

        # Create a listbox to display available subjects
        subject_listbox = tk.Listbox(fallback_window, selectmode=tk.SINGLE)
        subject_listbox.pack(expand=True, fill="both", padx=10, pady=10)

        # Fetch available subjects from the database
        db_handler = DatabaseHandler()
        available_subjects = db_handler.fetch_available_fallback_subjects(self.selected_id_no)

        # Populate the listbox with available subjects
        for subject in available_subjects:
            subject_listbox.insert(tk.END, f"{subject['course_no']} - {subject['descriptive_title']} ({subject['units']})")

        # Button to confirm selection
        confirm_button = ctk.CTkButton(fallback_window, corner_radius=30 , text_color="black",text="Add Subject", command=lambda: self.add_selected_subject(subject_listbox, fallback_window))
        confirm_button.pack(pady=(10, 0))
        
    def add_selected_subject(self, listbox, window):
        # Get the selected subject
        selected_index = listbox.curselection()
        if selected_index:
            selected_subject = listbox.get(selected_index)
            # Parse the selected subject to extract course number and title
            course_no, title_info = selected_subject.split(" - ")
            title, units_info = title_info.rsplit("(", 1)
            units = units_info.split(")")[0].strip()

            # Insert the selected subject into the Treeview
            self.treeview.insert("", "end", values=(course_no, title.strip(), units, ""))
            self.update_total_units()
            window.destroy()  # Close the selection window
        else:
            messagebox.showwarning("No Selection", "Please select a subject to add.")

    def update_total_units(self):
        total_units = 0
        for item in self.treeview.get_children():
            values = self.treeview.item(item, 'values')
            try:
                # Check if the first value is 'Total', if so, skip it
                if values[0] == "Total":
                    continue
                # Convert units to integer, handling potential string or float inputs
                units = int(float(values[2]))
                total_units += units

            except (ValueError, IndexError):
                continue  # Skip if there's an error converting units

        # Clear the existing total units row if it exists
        for item in self.treeview.get_children():
            values = self.treeview.item(item, 'values')
            if values[0] == "Total":
                self.treeview.delete(item)

        # Add the updated total units row
        self.treeview.insert("", "end", values=("Total", "", total_units, ""))

    def print_content_irregular(self, print_window):
        def sanitize_filename(name):
            # Remove invalid filename characters and replace spaces with underscores
            invalid_chars = '<>:"/\\|?*'
            filename = ''.join(c for c in name if c not in invalid_chars)
            filename = filename.replace(' ', '_')
            return filename

        # Create filename with student name and timestamp
        student_filename = sanitize_filename(self.student_name_irreg)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        pdf_filename = f"{student_filename}_{timestamp}.pdf"
        
        # Create the PDF in temp directory with custom filename
        temp_dir = tempfile.gettempdir()
        pdf_path = os.path.join(temp_dir, pdf_filename)
        year_mapping = {'1': '1st Year','2': '2nd Year','3': '3rd Year','4': '4th Year'}# Convert year level to proper format
        formatted_year = year_mapping.get(str(self.year), self.year)
        # Get current school year
        db_handler = DatabaseHandler()
        current_school_year = db_handler.get_latest_school_year_irregular(self.selected_id_no)

        # Create the PDF
        c = canvas.Canvas(pdf_path, pagesize=A4)
        c.setTitle(pdf_filename)
        width, height = A4

        pdfmetrics.registerFont(TTFont('TimesNewRoman', 'C://Windows//Fonts//times.ttf'))
        pdfmetrics.registerFont(TTFont('TimesNewRoman-Bold', 'timesbd.ttf'))
        c.setFont('TimesNewRoman', 12)

        image_path = LoginForm.resource_path("Image/Header.jpg")  # Update this path to your image
        header_height = 80  
        c.drawImage(image_path, 0, height - header_height, width=width, height=header_height)

        header_space = 150 
        y = height - header_space
        y = height - 100
        # Set the font to bold
        c.setFont("TimesNewRoman-Bold", 14)
        c.drawCentredString(width / 2, y, "COMPUTER STUDIES DEPARTMENT")
        y -= 20
        c.drawCentredString(width / 2, y, "PRE-REGISTRATION FORM")
        y -= 30
        c.drawCentredString(width / 2, y, f"A.Y. {current_school_year or '______'}")
        y -= 20  
        c.drawCentredString(width / 2, y, f"{formatted_year}")
        y -= 30 
        # Reset the font to normal
        c.setFont("TimesNewRoman", 14)

        c.drawString(40, y, f"Name: {self.student_name_irreg}")
        c.drawString(285, y, f"Sex: {self.sex_irreg}")
        c.drawString(450, y,f"Age: {self.age_irreg}")
        y -= 20
        c.drawString(40, y, f"Course/Year Level: {self.year}")
        y -= 20
        c.drawString(40, y, "Address:______________________________")
        y -= 20
        c.drawString(40, y, "Parent/Guardian:______________________")
        y -= 20
        c.drawString(40, y, "Contact No:___________________________")
        y -= 20


        table_columns = ["Course Number", "Course Title", "Unit Credit", "Faculty"]
        data = [table_columns]
        total_units = 0        
        # Retrieve courses from the Treeview
        for item in self.treeview.get_children():
            values = self.treeview.item(item, 'values')
            course_no = textwrap.fill((values[0]),40)
            descriptive_title = textwrap.fill((values[1]),40)
            units = values[2]
            faculty = values[3]

            # Prepare subject data for the table
            data.append([course_no, descriptive_title, units, faculty])
            #descriptive_title = textwrap.fill(subject.get('DESCRIPTIVE_TITLE', ''), 40)
            # Add to total units
            try:
                total_units += int(units)  # Ensure units are summed correctly
            except (ValueError, TypeError):
                continue  # Skip if there's an error in conversion

        # Calculate dynamic row heights based on content
        row_heights = []
        for row in data:
            max_lines = max(len(str(cell).split('\n')) for cell in row)
            row_heights.append(max(20, max_lines * 15))  # Minimum 20, or 15 points per line

        # Update Table creation with row heights
        t = Table(data, 
                 colWidths=[1.5*inch, 3.5*inch, 1*inch, 1.5*inch],
                 rowHeights=row_heights)

        # Keep existing table styles
        t.setStyle(TableStyle([
            ('GRID', (0,0), (-1,-1), 0.5, colors.black),  # Grid lines
            ('BOX', (0,0), (-1,-1), 0.5, colors.black),  # Border around the table
            ('FONTNAME', (0,0), (-1,-1), 'TimesNewRoman'),
            ('FONTSIZE', (0,0), (-1,-1), 12),
            ('ALIGN', (0,0), (-1,-1), 'CENTER'),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('FONTNAME', (0,0), (-1,0), 'TimesNewRoman-Bold'),
            ('FONTSIZE', (0,0), (-1,0), 12),
            ('FONTNAME', (0,1), (0,-1), 'TimesNewRoman-Bold'),  # Bold font for Course No
            ('FONTNAME', (2,-1), (2,-1), 'TimesNewRoman-Bold'),
        ]))

        # Draw the table on the canvas
        w, h = t.wrapOn(c, width, height)
        t.drawOn(c, 30, y - h)

        # this to avoid overwriting
        y -= h + 30

        # Certification and signature area
        c.drawString(50, y, f"This is to certify that the student indicated above is qualified to enroll this A.Y. {current_school_year or '_______________'}")
        y -= + 50
        c.drawString(370, y, "_____________________________")
        y -= 20
        c.drawString(390, y, "Name and Signature of Student")

        # Set the initial y position
        y -= 50

        # Save the starting y position for alignment purposes
        start_y = y

        # Draw the "Noted:" section on the left
        c.drawString(40, start_y, "Noted:")
        y = start_y - 30
        c.drawString(40, y, "MAREVIC P. NAVA, MSCS")
        y -= 20
        c.drawString(40, y, "Program Chair, BSCS")

        # Reset y to the starting position for the "Received:" section
        y = start_y

        # Draw the "Received:" section on the right
        c.drawRightString(410, y, "Received:")
        y -= 30
        c.drawRightString(515, y, "MARIA JONACEL B. SAZON")
        y -= 20
        c.drawRightString(462, y, "College Registrar")        

        # Draw footer image
        footer_image_path = LoginForm.resource_path("Image/Foota.jpg")  # Update this path to your footer image
        footer_height = 80  # Adjust height as needed
        c.drawImage(footer_image_path, 0, 0, width=width, height=footer_height)
        c.save()

        try:
            if os.name == 'nt':  # Windows
                chrome_path = r'c:/Program Files/Google/Chrome/Application/chrome.exe'
                if os.path.exists(chrome_path):
                    if os.path.exists(pdf_path):
                        subprocess.run([chrome_path, pdf_path], shell=False)
                    else:
                        messagebox.showerror("Printing Error", "PDF file not found.")
                else:
                    messagebox.showerror("Printing Error", "Google Chrome executable not found.")
            else:
                messagebox.showerror("Printing Error", "Printing is only supported on Windows.")
        except Exception as e:
            messagebox.showerror("Printing Error", f"An error occurred while printing: {str(e)}")
        finally:
            print_window.destroy()

    def import_students(self):
        self.selected_id_no = None
        self.print_button.configure(state="disabled")
        for widget in self.student_list_frame.winfo_children():
            widget.destroy()

        ctk.CTkLabel(
            self.student_list_frame, text="Import student records", font=("Segoe UI", 19, "bold"), text_color=INK,
        ).pack(anchor="w")
        file_frame = ctk.CTkFrame(self.student_list_frame, fg_color="transparent")
        file_frame.pack(fill="x", pady=(6, 8))
        self.file_entry = ctk.CTkEntry(
            file_frame, height=34, corner_radius=11, placeholder_text="Choose a CSV file",
            fg_color=BG, border_color=LINE,
        )
        self.file_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.action(file_frame, "Browse", self.browse_file, width=77).pack(side="left", padx=(0, 8))
        years = [str(year) for year in range(2020, 2100)]
        self.enrolled_year_var = tk.StringVar(master=self, value="Select Year")
        ctk.CTkComboBox(
            file_frame, values=years, variable=self.enrolled_year_var, width=110, height=34,
            corner_radius=11, state="readonly", fg_color=BG, border_color=LINE, text_color=INK,
        ).pack(side="left", padx=(0, 8))
        self.action(file_frame, "Import", self.import_students_callback, primary=True, width=75).pack(side="left")

        # Treeview frame
        treeview_frame = ctk.CTkFrame(self.student_list_frame)
        treeview_frame.pack(fill="both", expand=True, padx=20, pady=10)

        # Scrollbars
        treeview_scrollbar = ttk.Scrollbar(treeview_frame, orient="vertical")
        treeview_scrollbar.pack(side="right", fill="y")

        treeview_scrollbar_x = ttk.Scrollbar(treeview_frame, orient="horizontal")
        treeview_scrollbar_x.pack(side="bottom", fill="x")

        # Create and configure Treeview
        self.treeview = ttk.Treeview( treeview_frame, yscrollcommand=treeview_scrollbar.set, xscrollcommand=treeview_scrollbar_x.set, style="Student.Treeview")
        self.treeview.pack(fill="both", expand=True)

        # Configure scrollbars
        treeview_scrollbar.config(command=self.treeview.yview)
        treeview_scrollbar_x.config(command=self.treeview.xview)

        # Configure columns (remove ENROLLED_YEAR from display)
        self.columns = ('ID_NO', 'STUDENT_NAME', 'YR', 'AGE', 'BIRTHDAY', 'SEX', 'PARENT_GUARDIAN', 'PHONE_NUMBER','EMAIL_ADDRESS', 'SHS', 'ADDRESS')
        self.treeview['columns'] = self.columns
        self.treeview['show'] = 'headings'  

        # Configure headings and columns (remove ENROLLED_YEAR)
        column_widths = {'ID_NO': (80, tk.NO),'STUDENT_NAME': (200, tk.YES),
            'YR': (50, tk.NO),'AGE': (50, tk.NO),'BIRTHDAY': (100, tk.NO),
            'SEX': (50, tk.NO),'PARENT_GUARDIAN': (150, tk.YES),'PHONE_NUMBER': (120, tk.NO),
            'EMAIL_ADDRESS': (200, tk.YES),'SHS': (100, tk.YES),'ADDRESS': (200, tk.YES)}

        for col in self.columns:
            self.treeview.heading(col, text=col)
            width, stretch = column_widths.get(col, (100, tk.YES))
            self.treeview.column(col, width=width, stretch=stretch)

        # Configure alternating row colors
        self.treeview.tag_configure('oddrow', background='#f0f0f0')
        self.treeview.tag_configure('evenrow', background='#ffffff')

    def browse_file(self):
        file_path = filedialog.askopenfilename(filetypes=[("CSV files", "*.csv")])
        self.file_entry.delete(0, tk.END)
        self.file_entry.insert(0, file_path)

    def import_students_callback(self):
        file_path = self.file_entry.get()
        if file_path:
            # Validate year selection first
            enrolled_year = self.enrolled_year_var.get()
            if enrolled_year == "Select Year":
                messagebox.showerror("Error", "Please select an enrollment year.")
                return
            """Ang kung mag print ka naga change ya font ka akun nga treeview kay uhon ko ni makapuli ko jan 1, 2025
            subong ay dec 31 , 2024 11:57pm 3 minutes bag o ang new year"""
            try:
                with open(file_path, 'r') as csvfile:
                    reader = csv.DictReader(csvfile)
                    data = []
                    display_data = []
                    
                    # Process each row
                    for row in reader:
                        # Create display version with formatted student name
                        display_row = row.copy()
                        display_row['STUDENT_NAME'] = f"{row['LAST_NAME']}, {row['FIRST_NAME']} {row['MIDDLE_NAME']}".strip()
                        
                        # Add enrolled year to original data only (not display)
                        row['ENROLLED_YEAR'] = int(enrolled_year)  # Convert to integer
                        
                        # Fix the AGE key (remove space if it exists)
                        if 'AGE ' in row:
                            row['AGE'] = row['AGE '].strip()
                            display_row['AGE'] = row['AGE '].strip()
                            del row['AGE ']
                        
                        data.append(row)  # Original data for database (includes ENROLLED_YEAR)
                        display_data.append(display_row)  # Modified data for display (excludes ENROLLED_YEAR)
                    
                    # Clear existing data
                    self.treeview.delete(*self.treeview.get_children())

                    for i, row in enumerate(display_data):
                        values = [
                            row.get('ID_NO', ''),
                            row.get('STUDENT_NAME', ''),
                            row.get('YR', ''),
                            row.get('AGE', ''),
                            row.get('BIRTHDAY', ''),
                            row.get('SEX', ''),
                            row.get('PARENT_GUARDIAN', ''),
                            row.get('PHONE_NUMBER', ''),
                            row.get('EMAIL_ADDRESS', ''),
                            row.get('SHS', ''),
                            row.get('ADDRESS', '')
                        ]
                        tag = 'evenrow' if i % 2 == 0 else 'oddrow'
                        self.treeview.insert('', 'end', values=values, tags=(tag,))

                    # Save original data to database (with ENROLLED_YEAR)
                    db_handler = DatabaseHandler()
                    db_handler.insert_students('student_information', data)

                    messagebox.showinfo("Success", "Students imported successfully!")
            except csv.Error as err:
                messagebox.showerror("Error", "Error reading CSV file: " + str(err))
        else:
            messagebox.showerror("Error", "Please select a file to import.")
            messagebox.showerror("Error", "Please select a file to import.")