import pandas as pd 
from tkinter import filedialog, messagebox
from backend.data.database import DatabaseHandler
import customtkinter as ctk
from frontend.components import academic_ui as ui

class CurriculumScreen(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color=ui.BACKGROUND, corner_radius=0)
        self.raw_data = pd.DataFrame()
        ui.header(self, "Curriculum", master.show_main_menu)

        filters = ui.card(self)
        filters.pack(fill="x", padx=17, pady=(0, 9))
        tools = ctk.CTkFrame(filters, fg_color="transparent")
        tools.pack(fill="x", padx=13, pady=11)
        ui.label(tools, "Revision school year", bold=True).grid(row=0, column=0, sticky="w")
        years = [f"{year}-{year + 1}" for year in range(2020, 2100)]
        self.school_year_combo = ctk.CTkOptionMenu(
            tools, values=years, width=132, height=34, corner_radius=10,
            fg_color=ui.BACKGROUND, text_color=ui.INK, button_color="#CBE3DD",
            button_hover_color="#BDD9D2", dropdown_fg_color=ui.SURFACE,
            dropdown_text_color=ui.INK,
        )
        self.school_year_combo.set("Select year")
        self.school_year_combo.grid(row=1, column=0, padx=(0, 13))
        for column, caption in enumerate(("Existing curriculum", "New curriculum"), start=1):
            ui.button(
                tools, caption, lambda title=caption: self.load_and_process_file(title + " (CSV)"), width=136,
            ).grid(row=1, column=column, padx=(0, 8))
        ui.button(tools, "View saved", self.load_saved_revision, width=98).grid(row=1, column=3, padx=(0, 8))
        tools.grid_columnconfigure(4, weight=1)
        self.save_button = ui.button(
            tools, "Save curriculum", self.save_data_to_database, primary=True, state="disabled", width=125,
        )
        self.save_button.grid(row=1, column=5, sticky="e")
        preview = ui.card(self)
        preview.pack(fill="both", expand=True, padx=17, pady=(0, 13))
        ui.label(preview, "Curriculum preview", 18, True).pack(fill="x", padx=13, pady=(10, 0))
        self.preview_status = ui.label(preview, "Select a revision year to view saved courses or preview a CSV.", color=ui.MUTED)
        self.preview_status.pack(fill="x", padx=13)
        self.tree = ui.table(preview, (
            ("Course_No", "Course no.", 96), ("Descriptive_Title", "Descriptive title", 220),
            ("Year_Level", "Year level", 76), ("Units", "Units", 49), ("Lec", "Lec", 43),
            ("Lab", "Lab", 43), ("Prerequisite", "Prerequisite", 112),
            ("Grades", "Grade", 55), ("SY_Revision", "Revision year", 96),
        ))

    def load_saved_revision(self):
        school_year = self.school_year_combo.get()
        if school_year == "Select year":
            self.preview_status.configure(text="Select a revision year first.")
            return
        try:
            handler = DatabaseHandler()
            try:
                _, courses = handler.get_curriculum_revision(school_year)
            finally:
                handler.close_db_connection()
        except Exception as error:
            messagebox.showerror("Curriculum", f"Could not load the saved revision: {error}", parent=self)
            return

        self.raw_data = pd.DataFrame()
        self.save_button.configure(state="disabled")
        self.tree.delete(*self.tree.get_children())
        if courses.empty:
            self.preview_status.configure(text=f"No curriculum has been saved for {school_year}.")
            return
        for index, course in enumerate(courses.itertuples(index=False, name=None)):
            self.tree.insert("", "end", values=course, tags=("oddrow",) if index % 2 else ())
        self.preview_status.configure(text=f"{len(courses):,} saved courses · Revision {school_year}")

    def load_and_process_file(self, title):
        # Check if a school year is selected
        if self.school_year_combo.get() == "Select year":
            messagebox.showerror("Error", "Please select a School Year first")
            return

        file_path = filedialog.askopenfilename(title=title, filetypes=[("CSV Files", "*.csv")])
        if file_path:
            try:
                # Read the CSV file
                self.raw_data = pd.DataFrame()
                self.save_button.configure(state="disabled")
                self.tree.delete(*self.tree.get_children())
                self.preview_status.configure(text="Reading curriculum…")
                self.raw_data = pd.read_csv(file_path, na_values=["nan"], dtype={"Course_No": str})
                self.raw_data.columns = self.raw_data.columns.str.strip()
                if "Grades" not in self.raw_data:
                    self.raw_data["Grades"] = 0
                if self.raw_data.empty:
                    raise ValueError("The selected CSV has no course rows.")
                self.raw_data['Prerequisite'] = self.raw_data['Prerequisite'].fillna('')
                self.raw_data['SY_Revision'] = self.school_year_combo.get()

                # Convert columns to numeric, handling any potential errors
                self.raw_data['Year_Level'] = pd.to_numeric(self.raw_data['Year_Level'], errors='coerce')
                self.raw_data['Units'] = pd.to_numeric(self.raw_data['Units'], errors='coerce')
                self.raw_data['Lec'] = pd.to_numeric(self.raw_data['Lec'], errors='coerce')
                self.raw_data['Lab'] = pd.to_numeric(self.raw_data['Lab'], errors='coerce')

                # Predefined order of year levels
                year_level_order = [1.1, 1.2,  2.1, 2.2,  3.1, 3.2, 4.1, 4.2]

                if not self.raw_data["Year_Level"].isin(year_level_order).all():
                    raise ValueError("Year levels must be between 1.1 and 4.2.")
                if self.raw_data["Course_No"].isna().any() or self.raw_data["Descriptive_Title"].isna().any():
                    raise ValueError("Each course must have a course number and a descriptive title.")

                # Create a categorical column with the predefined order
                self.raw_data['Year_Level_Ordered'] = pd.Categorical(self.raw_data['Year_Level'],  categories=year_level_order, ordered=True)

                # Sort the data using the new categorical column
                grouped_data = self.raw_data.sort_values('Year_Level_Ordered')

                # Clear existing data in the Treeview
                self.tree.delete(*self.tree.get_children())

                # Keep track of the last year level to add spacing and totals
                current_year_level = None

                # Function to get semester description
                def get_semester_description(year_level):
                    year = int(year_level)
                    semester = 2 if str(year_level).endswith('.2') else 1
                    year_suffix = 'st' if year == 1 else 'nd' if year == 2 else 'rd' if year == 3 else 'th'
                    semester_suffix = 'st' if semester == 1 else 'nd'
                    return f"{year}{year_suffix} Year, {semester}{semester_suffix} Semester"

                # Insert data into the Treeview with spacing, totals, and section titles
                for index, row in grouped_data.iterrows():
                    # Check if we're starting a new year level group
                    if current_year_level != row['Year_Level']:
                        # If not the first iteration, add total row for previous year level
                        if current_year_level is not None:
                            # Calculate totals for the previous year level
                            year_level_data = grouped_data[grouped_data['Year_Level'] == current_year_level]
                            total_units = year_level_data['Units'].sum()
                            total_lec = year_level_data['Lec'].sum()
                            total_lab = year_level_data['Lab'].sum()

                            # Insert total row
                            self.tree.insert("", "end", values=("","Total", "", total_units, total_lec, total_lab, "", "", ""), tags=('total_row',))

                            # Add spacing rows
                            for _ in range(2):
                                self.tree.insert("", "end", values=("",)*9, tags=('spacer',))

                        # Insert section title for the new year level
                        semester_description = get_semester_description(row['Year_Level'])
                        self.tree.insert("", "end", values=("",semester_description, "", "", "", "", "", "", ""), tags=('section_title',))

                        # Update current year level
                        current_year_level = row['Year_Level']

                    # Determine row tag
                    tag = 'oddrow' if index % 2 == 0 else 'evenrow'

                    # Insert the actual data row
                    self.tree.insert("", "end", values=(row['Course_No'],row['Descriptive_Title'], row['Year_Level'],
                        row['Units'],row['Lec'],row['Lab'],
                        row['Prerequisite'],row.get('Grades', ''),row['SY_Revision']), tags=(tag,))

                # Add total row for the last year level
                if current_year_level is not None:
                    year_level_data = grouped_data[grouped_data['Year_Level'] == current_year_level]
                    total_units = year_level_data['Units'].sum()
                    total_lec = year_level_data['Lec'].sum()
                    total_lab = year_level_data['Lab'].sum()

                    # Insert final total row
                    self.tree.insert("", "end", values=("", "Total", "", total_units, total_lec, total_lab, "", "", ""), tags=("total_row",))

                # Enable the Save button now that the data is loaded
                self.preview_status.configure(text=f"{len(self.raw_data):,} courses · Revision {self.raw_data['SY_Revision'].iloc[0]}")
                self.save_button.configure(state="normal")

            except Exception as error:
                self.raw_data = pd.DataFrame()
                self.preview_status.configure(text="No curriculum is ready to save.")
                messagebox.showerror("Curriculum import", str(error), parent=self)

    def save_data_to_database(self):
        if self.raw_data.empty:
            return
        try:
            if DatabaseHandler().saving_curriculum_data(self.raw_data):
                self.save_button.configure(state="disabled")
                self.preview_status.configure(text=f"Saved {len(self.raw_data):,} courses.")
        except Exception as error:
            messagebox.showerror("Curriculum", f"Could not save curriculum: {error}", parent=self)
