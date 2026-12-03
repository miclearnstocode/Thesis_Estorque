import tkinter as tk
from tkinter import messagebox, filedialog
import customtkinter as ctk
import pandas as pd
from rapidfuzz import fuzz, process, utils
from backend.services.student_monitoring import decode_grade
from backend.data.database import DatabaseHandler
import re 
from frontend.components import academic_ui as ui

class AppraisalScreen(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color=ui.BACKGROUND, corner_radius=0)
        self.data_appraised = False
        self.matched_subjects = None
        self.basic_info_entered = False
        self.target_curriculum_id = None
        ui.header(self, "Appraisal", master.show_main_menu)

        tools = ctk.CTkFrame(self, fg_color="transparent")
        tools.pack(fill="x", padx=17, pady=(0, 4))
        self.save_button = ui.button(
            tools, "Save appraisal", self.save_to_database, primary=True, width=120, state="disabled",
        )
        self.save_button.pack(side="right")
        self.appraise_button = ui.button(tools, "Compare curricula", self.start_appraisal, width=138)
        self.appraise_button.pack(side="right", padx=(0, 8))
        ui.button(
            tools, "Compare saved revision", lambda: self.start_appraisal(use_saved=True), width=149,
        ).pack(side="right", padx=(0, 8))
        self.note_label = ui.label(tools, "Compare a student CSV with a target curriculum.", color=ui.MUTED)
        self.note_label.pack(side="left", padx=(0, 9))

        self.notebook = ctk.CTkTabview(
            self, fg_color=ui.SURFACE, border_color=ui.BORDER, border_width=1, corner_radius=16,
            anchor="nw", segmented_button_fg_color="#E2EEEA",
            segmented_button_selected_color=ui.TEAL, segmented_button_selected_hover_color="#07564B",
            segmented_button_unselected_color="#597A75", segmented_button_unselected_hover_color="#43635E",
            text_color=ui.SURFACE,
        )
        self.notebook.pack(fill="both", expand=True, padx=17, pady=(0, 13))
        self.notebook.add("Student details")
        self.notebook.add("Matched courses")
        self.notebook.add("Courses to take")
        self.frame1 = self.notebook.tab("Student details")
        self.frame2 = self.notebook.tab("Matched courses")
        self.frame3 = self.notebook.tab("Courses to take")

        self.basic_info_frame = ctk.CTkScrollableFrame(
            self.frame1, fg_color=ui.SURFACE, scrollbar_button_color=ui.BORDER,
        )
        self.basic_info_frame.pack(fill="both", expand=True)
        self.basic_info_frame.grid_columnconfigure((0, 1), weight=1, uniform="appraisal_fields")
        self.year_var = tk.StringVar(master=self, value="Select")
        self.semester_var = tk.StringVar(master=self, value="Select")
        for column, (caption, variable, values) in enumerate((
            ("School year", self.year_var, [f"{year}-{year+1}" for year in range(2023, 2100)]),
            ("Semester", self.semester_var, ["1st Semester", "2nd Semester"]),
        )):
            group = ctk.CTkFrame(self.basic_info_frame, fg_color="transparent")
            group.grid(row=0, column=column, sticky="ew", padx=7, pady=(3, 7))
            ui.label(group, caption, bold=True).pack(fill="x")
            ctk.CTkComboBox(
                group, values=values, variable=variable, state="readonly", height=34, corner_radius=10,
                fg_color=ui.BACKGROUND, border_color=ui.BORDER, text_color=ui.INK,
                button_color="#CBE3DD", button_hover_color="#BDD9D2",
                command=lambda _: self.generate_appraised_id(),
            ).pack(fill="x")
        self.appraised_id_label = ui.label(self.basic_info_frame, "", color=ui.MUTED)
        self.appraised_id_label.grid(row=1, column=0, columnspan=2, sticky="ew", padx=7)
        self.create_entries()
        self.next_button = ui.button(
            self.basic_info_frame, "Review course matches", self.check_basic_info, primary=True, width=158,
        )
        self.next_button.grid(row=8, column=1, sticky="e", padx=7, pady=(6, 12))

        columns = (
            ("Course_No", "Course no.", 96), ("Descriptive_Title", "Descriptive title", 221),
            ("Year_Level", "Year level", 75), ("Units", "Units", 47), ("Lec", "Lec", 43),
            ("Lab", "Lab", 43), ("Prerequisite", "Prerequisite", 115), ("Grades", "Grade", 58),
        )
        self.tree1 = ui.table(self.frame2, columns)
        self.tree2 = ui.table(self.frame3, columns)

    def select_file(self, title):
        file_path = filedialog.askopenfilename(parent=self, title=title, filetypes=[("CSV Files", "*.csv")])
        return file_path

    def process_data(self, old_file_path, new_file_path=None, saved_courses=None):
        try:
            df_old = pd.read_csv(old_file_path)
            df_new = saved_courses.copy() if saved_courses is not None else pd.read_csv(new_file_path)

            df_old.columns = df_old.columns.str.strip()
            df_new.columns = df_new.columns.str.strip()
            required = {'Course_No', 'Descriptive_Title', 'Year_Level', 'Units', 'Lec', 'Lab', 'Prerequisite'}
            if not required.issubset(df_new.columns) or not {'Descriptive_Title', 'Grades'}.issubset(df_old.columns):
                raise ValueError('The student or target curriculum CSV is missing required columns.')

            df_old = df_old.dropna(subset=["Descriptive_Title"])
            matched_subjects = df_new.dropna(subset=["Descriptive_Title"]).reset_index(drop=True)
            matched_subjects["Descriptive_Title"] = matched_subjects["Descriptive_Title"].str.strip()
            choices = matched_subjects["Descriptive_Title"].tolist()
            by_code = {
                str(code).strip().casefold(): index
                for index, code in enumerate(matched_subjects["Course_No"])
            }
            matched_grades = {}
            for row in df_old.to_dict("records"):
                grade, status = decode_grade(row["Grades"])
                if status != "Passed":
                    continue
                target = by_code.get(str(row.get("Course_No", "")).strip().casefold())
                if target is None:
                    matches = process.extract(
                        row["Descriptive_Title"], choices, scorer=fuzz.token_sort_ratio,
                        processor=utils.default_process, score_cutoff=80, limit=2,
                    )
                    if not matches or (len(matches) == 2 and matches[0][1] == matches[1][1]):
                        continue
                    target = matches[0][2]
                matched_grades[target] = min(grade, matched_grades.get(target, grade))

            matched_subjects["Grades"] = pd.Series(matched_grades, dtype="object")

            # Sort the data by year (assuming you have a 'Year_Level' or equivalent column)
            if 'Year_Level' in matched_subjects.columns:
                matched_subjects = matched_subjects.sort_values(by=['Year_Level', 'Descriptive_Title'])

            return matched_subjects
        except Exception as e:
            messagebox.showerror("Error", f"Failed to process data: {e}")
            return None

    def display_data(self, matched_subjects):
        # Clear existing data in the Treeview
        for child in self.tree1.get_children():
            self.tree1.delete(child)

        # Ensure required columns exist
        required_columns = ['Course_No', 'Descriptive_Title', 'Year_Level', 'Units', 'Lec', 'Lab', 'Prerequisite', 'Grades']
        for col in required_columns:
            if col not in matched_subjects.columns:
                print(f"Warning: Column {col} is missing")
                matched_subjects[col] = ''

        # Predefined order of year levels and semesters
        year_levels = ['1.1', '1.2', '2.1', '2.2', '3.1', '3.2', '4.1', '4.2']

        # Track overall total units, lec, and lab
        overall_total_units = 0
        overall_total_lec = 0
        overall_total_lab = 0

        # Iterate through predefined year levels and semesters
        for year_sem in year_levels:
            # Filter subjects for this specific year and semester
            group = matched_subjects[matched_subjects['Year_Level'].astype(str) == year_sem]
            
            # Skip if no subjects for this year and semester
            if group.empty:
                continue

            # Extract year and semester for title
            year, semester = map(int, year_sem.split('.'))

            # Insert title row for the year and semester
            title = f"{self.get_semester_title(year, semester)}"
            self.tree1.insert("", "end", values=["",title, "", "", "", "", "", "", ""], tags=('title_row',))
            
            # Track totals for this year level
            year_total_units = 0
            year_total_lec = 0
            year_total_lab = 0

            # Insert subjects for this year and semester
            row_index = 0
            for index, row in group.iterrows():
                # Prepare values for the treeview
                values = [
                    row.get('Course_No', ''),
                    row.get('Descriptive_Title', ''),
                    row.get('Year_Level', ''),
                    row.get('Units', ''),
                    row.get('Lec', ''),
                    row.get('Lab', ''),
                    row.get('Prerequisite', ''),
                    row.get('Grades', '')
                ]
                
                    # Determine the tag for the row based on the explicit counter
                tag = 'oddrow' if row_index % 2 == 0 else 'evenrow'
                row_index += 1
                # Insert row into treeview with the appropriate tag
                self.tree1.insert("", "end", values=values, tags=(tag,))

                # Update totals
                year_total_units += float(row.get('Units', 0))
                year_total_lec += float(row.get('Lec', 0))
                year_total_lab += float(row.get('Lab', 0))

            # Insert year level total row
            year_total_values = ["","Total", "", 
                f"{int(round(year_total_units))}", 
                f"{int(round(year_total_lec))}", 
                f"{int(round(year_total_lab))}",  "",  ""]
            self.tree1.insert("", "end", values=year_total_values, tags=('year_total_row',), )

            # Update overall totals
            overall_total_units += year_total_units
            overall_total_lec += year_total_lec
            overall_total_lab += year_total_lab

            # Insert a blank row for spacing
            self.tree1.insert("", "end", values=["", "", "", "", "", "", "", ""])

        # Add overall total row
        overall_total_values = ["",
            "Overall Total", 
            "",
            f"{int(round(overall_total_units))}", 
            f"{int(round(overall_total_lec))}", 
            f"{int(round(overall_total_lab))}", 
            "", 
            ""
        ]
        self.tree1.insert("", "end", values=overall_total_values, tags=('overall_total_row',))

        # If no data was inserted, show a message
        if len(self.tree1.get_children()) <= 1:  # 1 for overall total row
            messagebox.showinfo("No Data", "No subjects found for the selected curriculum.")
        # Configure row styles with corrected colors
        self.tree1.tag_configure('oddrow', background='#E5E5E5', font=('Helvetica', 12))  # Light gray for odd rows
        self.tree1.tag_configure('evenrow', background='#FFFFFF', font=('Helvetica', 12))  # White for even rows
        self.tree1.tag_configure('year_total_row', background='#E6FFE6', font=('Helvetica', 12, 'bold'))  # Light green for totals
        self.tree1.tag_configure('title_row', background='#E6E6FF', font=('Helvetica', 12, 'bold'))  # Light blue for titles


    def get_semester_title(self, year, semester):
        year_titles = {
            1: 'First Year',
            2: 'Second Year',
            3: 'Third Year',
            4: 'Fourth Year'}
        
        semester_titles = {
            1: 'First Semester',
            2: 'Second Semester'}
        
        return f"{year_titles.get(year, 'Unknown Year')} - {semester_titles.get(semester, 'Unknown Semester')}"
        
    def display_rows_grades(self, matched_subjects):
        # Clear existing data in the Treeview
        for child in self.tree2.get_children():
            self.tree2.delete(child)

        # Filter rows with no grades
        rows_needing_grades = matched_subjects[matched_subjects['Grades'].isna()]

        # Initialize totals for different levels
        overall_totals = {'Units': 0, 'Lec': 0, 'Lab': 0}

        # Configure row tags
        self.tree2.tag_configure('oddrow', background="#F2F8F6")
        self.tree2.tag_configure('evenrow', background=ui.SURFACE)
        self.tree2.tag_configure('title_row', background="#EAF3F0", font=("Segoe UI", 10, "bold"))
        self.tree2.tag_configure('total_row', background="#DCEEE9", font=("Segoe UI", 10, "bold"))

        # Initialize storage for year-level totals
        year_level_totals = {str(i): {'Units': 0, 'Lec': 0, 'Lab': 0} for i in range(1, 5)}

        # Group data by year levels
        grouped_by_year = rows_needing_grades.groupby(rows_needing_grades['Year_Level'].astype(str).str.split('.').str[0])

        for year, year_group in grouped_by_year:

            # Iterate through each semester of this year
            for semester in ['1', '2']:
                year_sem = f"{year}.{semester}"
                semester_group = year_group[year_group['Year_Level'].astype(str) == year_sem]

                # Skip if no subjects for this semester
                if semester_group.empty:
                    continue

                # Insert Semester Title Row
                semester_title = f"{self.get_semester_title(int(year), int(semester))}"
                self.tree2.insert("", "end", values=["", semester_title, "", "", "", "", "", "", ""], tags=('title_row',))

                # Initialize semester totals
                semester_totals = {'Units': 0, 'Lec': 0, 'Lab': 0}

                # Insert rows for this semester
                for idx, (_, row) in enumerate(semester_group.iterrows()):
                    # Determine row tag
                    tag = 'oddrow' if idx % 2 == 0 else 'evenrow'

                    # Prepare values for insertion
                    values = [row.get(col, "") if pd.notna(row.get(col, "")) else "" for col in self.tree2["columns"]]

                    # Insert row
                    self.tree2.insert("", "end", values=values, tags=(tag,))
                    def safe_convert(value, default=0):
                        """
                        Safely converts a value to a float or int. If the conversion fails,
                        the default value is returned.
                        """
                        try:
                            return float(value)
                        except (ValueError, TypeError):
                            return default

                    # Update totals
                    units = safe_convert(row.get('Units', 0))
                    lec = safe_convert(row.get('Lec', 0))
                    lab = safe_convert(row.get('Lab', 0))

                    semester_totals['Units'] += units
                    semester_totals['Lec'] += lec
                    semester_totals['Lab'] += lab

                    year_level_totals[year]['Units'] += units
                    year_level_totals[year]['Lec'] += lec
                    year_level_totals[year]['Lab'] += lab

                    overall_totals['Units'] += units
                    overall_totals['Lec'] += lec
                    overall_totals['Lab'] += lab

                # Insert Semester Total Row
                semester_total_values = ["", "Total", "",f"{int(semester_totals['Units'])}",f"{int(semester_totals['Lec'])}",
                    f"{int(semester_totals['Lab'])}"] + [""] * (len(self.tree2["columns"]) - 4)
                self.tree2.insert("", "end", values=semester_total_values, tags=('total_row',))

                self.tree2.insert("", "end", values=[""] * len(self.tree2["columns"]))


        # Insert Overall Totals
        overall_total_values = ["", "Overall Totals",
            f"{int(overall_totals['Units'])}",
            f"{int(overall_totals['Lec'])}",
            f"{int(overall_totals['Lab'])}"] + [""] * (len(self.tree2["columns"]) - 4)
        self.tree2.insert("", "end", values=overall_total_values, tags=('total_row',))

        # Handle empty data scenario
        if len(self.tree2.get_children()) <= 1:
            messagebox.showinfo("No Data", "No subjects found for the selected curriculum.")

    def generate_appraised_id(self):
        self.selected_year = self.year_var.get()
        selected_semester = self.semester_var.get()

        if self.selected_year != "Select" and selected_semester != "Select":
            appraised_id = f"{self.selected_year}-{selected_semester.split()[0]}"
            self.appraised_id = appraised_id
            self.appraised_id_label.configure(text=f"Appraisal ID  {appraised_id}")
            return True
        return False

    def check_basic_info(self):
            if (self.entries["ID No:"].get() and self.entries["Last Name:"].get() and
                self.entries["First Name:"].get() and
                self.entries["Year Level:"].get() and self.entries["Sex:"].get() and 
                self.entries["Age:"].get() and self.entries["Birthday: "].get() and self.entries["Contact Number: "].get()
                 and self.entries["Email Address:"].get() and self.entries["Address: "].get() and self.entries["Parent/Guardian: "].get()):
                if self.generate_appraised_id():
                    self.basic_info_entered = True
                    self.notebook.set("Matched courses")
                    return (self.appraised_id,
                        self.entries["ID No:"].get(), self.entries["Last Name:"].get(),
                        self.entries["First Name:"].get(), self.entries["Middle Name:"].get(),
                        self.entries["Year Level:"].get(), self.entries["Sex:"].get(),
                        self.entries["Age:"].get(), self.entries["Birthday: "].get(),
                        self.entries["Contact Number: "].get(), self.entries["Email Address:"].get(),
                        self.entries["Address: "].get(),self.entries["Parent/Guardian: "].get())
                else:
                    messagebox.showwarning("Warning", "Please complete the Appraised ID first.")
            else:
                messagebox.showwarning("Warning", "Please enter all basic information.")
    
    def start_appraisal(self, use_saved=False):
        if not self.check_basic_info():
            return
        target_id = None
        saved_courses = None
        if use_saved:
            try:
                handler = DatabaseHandler()
                try:
                    target_id, saved_courses = handler.get_curriculum_revision(self.year_var.get())
                finally:
                    handler.close_db_connection()
            except Exception as error:
                messagebox.showerror("Appraisal", f"Could not load the saved revision: {error}", parent=self)
                return
            if saved_courses.empty:
                messagebox.showinfo("Appraisal", "There are no saved courses for the selected school year.", parent=self)
                return

        old_file_path = self.select_file("Select the student's curriculum CSV")
        if not old_file_path:
            return
        new_file_path = None if use_saved else self.select_file("Select the target curriculum CSV")
        if not use_saved and not new_file_path:
            return
        matched_subjects = self.process_data(old_file_path, new_file_path, saved_courses)
        if matched_subjects is not None and not matched_subjects.empty:
            self.matched_subjects = matched_subjects
            self.target_curriculum_id = target_id
            self.display_data(matched_subjects)
            self.display_rows_grades(matched_subjects)
            self.save_button.configure(state="normal")
            self.data_appraised = True
            self.note_label.configure(text=f"{len(matched_subjects):,} target courses reviewed.")

    def save_to_database(self):
        if self.matched_subjects is not None:
            db_handler = DatabaseHandler()
            try:
                if self.basic_info_entered:
                    school_year = self.year_var.get()
                    if not school_year:
                        messagebox.showwarning("Warning", "Please select a school year.")
                        return
                    basic_info = self.check_basic_info()
                    if basic_info is None:
                        return
                    appraised_id, id_no, last_name, first_name, middle_name, year, sex, age, birthday, contact_number,email_address, address, parent_guardian = basic_info
                    db_handler.save_appraised_data(appraised_id, id_no, last_name, first_name, middle_name, year, sex, age, birthday, contact_number, email_address, address, parent_guardian, self.matched_subjects, school_year, to_curriculum_id=self.target_curriculum_id)

                    self.save_button.configure(state="disabled")
                    self.note_label.configure(text="Appraisal saved.")
                    messagebox.showinfo("Appraisal", "Appraisal saved successfully.", parent=self)
                else:
                    messagebox.showwarning("Warning", "Please enter all basic information.")
            except Exception as e:
                # Print full traceback for debugging
                import traceback
                traceback.print_exc()
                messagebox.showerror("Error", f"Failed to save appraised data to database: {e}")
            finally:
                db_handler.close_db_connection()
        else:
            messagebox.showwarning("Warning", "No appraised data to save.")

    def create_entries(self):
        labels_entries = [
            ("ID No:", 4, self.validate_id_no), 
            ("Last Name:", 5, self.validate_last_name), 
            ("First Name:", 6, self.validate_first_name), 
            ("Middle Name:", 7, self.validate_middle_name), 
            ("Year Level:", 8, self.validate_year_level), 
            ("Sex:", 9, self.validate_sex), 
            ("Age:", 10, self.validate_age), 
            ("Birthday: ", 11, self.validate_birthday),
            ("Contact Number: ", 12, self.validate_contact),
            ("Email Address:", 13, self.validate_email),
            ("Address: ", 14,self.validate_address),
            ("Parent/Guardian: ", 15,self.validate_parent_guardian)]
        
        
        self.entries = {}
        for index, (label_text, _, validator) in enumerate(labels_entries):
            group = ctk.CTkFrame(self.basic_info_frame, fg_color="transparent")
            group.grid(row=2 + index // 2, column=index % 2, sticky="ew", padx=7, pady=2)
            ui.label(group, label_text.strip().rstrip(":"), bold=True).pack(fill="x")
            hint = {"Birthday: ": "YYYY-MM-DD", "Sex:": "M or F", "Contact Number: ": "10 digits"}.get(label_text)
            entry = ctk.CTkEntry(
                group, height=34, corner_radius=10, fg_color=ui.BACKGROUND, border_color=ui.BORDER,
                text_color=ui.INK, placeholder_text=hint, placeholder_text_color=ui.MUTED,
                validate="key", validatecommand=(self.register(validator), "%P"),
            )
            entry.pack(fill="x")
            self.entries[label_text] = entry
            entry.bind("<Return>", lambda event, current=index: self.move_to_next_entry(event, current, len(labels_entries)))

    def validate_id_no(self, new_value):
        # Allow only numbers and hyphens
        return re.match(r'^[0-9-]*$', new_value) is not None

    def validate_last_name(self, new_value):
        return self.validate_name(new_value, "Last Name:")

    def validate_first_name(self, new_value):
        return self.validate_name(new_value, "First Name:")

    def validate_middle_name(self, new_value):
        return self.validate_name(new_value, "Middle Name:")

    def validate_name(self, new_value, entry_label=None):
        return all(character.isalpha() or character in " -'" for character in new_value)

    def validate_year_level(self, new_value):
        # Allow empty string for backspace/delete
        if new_value == "":
            return True
        # Allow only numbers 1-4
        return re.match(r'^[1-4]$', new_value) is not None

    def validate_sex(self, new_value):
        # Allow only M or F (case-insensitive)
        return re.match(r'^[mMfF]?$', new_value) is not None

    def validate_age(self, new_value):
        # Allow only numbers, max 3 digits
        return re.match(r'^[0-9]{0,2}$', new_value) is not None

    def validate_birthday(self, new_value):
        return len(new_value) <= 10 and re.fullmatch(r"[0-9-]*", new_value) is not None

    def validate_contact(self, new_value):
        return new_value == "" or (len(new_value) <= 10 and new_value.isdigit())

    def validate_email(self, new_value):
        # Basic email validation
        return re.match(r'^[a-zA-Z0-9._%+-]*@?[a-zA-Z0-9.-]*\.?[a-zA-Z]*$', new_value) is not None
    def validate_address(self, new_value):
        return len(new_value) <= 100

    def validate_parent_guardian(self, new_value):
        return len(new_value) <= 150 and self.validate_name(new_value)

    def move_to_next_entry(self, event, current_index, total_entries):
        labels_order = ["ID No:", "Last Name:", "First Name:", "Middle Name:", "Year Level:", "Sex:", "Age:","Birthday: ","Contact Number: ", "Email Address:"
                        , "Address: ", "Parent/Guardian: "]
        
        # If not at the last entry, move to next
        if current_index < total_entries - 1:
            next_label = labels_order[current_index + 1]
            self.entries[next_label].focus_set()
        else:
            # If at last entry, move focus to the next button
            self.next_button.focus_set()
        
        # Prevent default Enter behavior
        return "break"