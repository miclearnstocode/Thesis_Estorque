
import os, subprocess, tempfile
from tkinter import messagebox
import customtkinter as ctk
from backend.data.database import DatabaseHandler
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.platypus import Image as RLImage
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Table, TableStyle, Spacer
from reportlab.platypus import BaseDocTemplate, Frame, PageTemplate, Paragraph
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import ImageReader
from frontend.pages.loginform import LoginForm
from frontend.components import academic_ui as ui

class ArchiveScreen(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color=ui.BACKGROUND, corner_radius=0)
        self.master = master
        self._db_handler = None
        self.archive_rows = {}
        ui.header(self, "Archive", master.show_main_menu)

        tools_card = ui.card(self)
        tools_card.pack(fill="x", padx=17, pady=(0, 9))
        tools = ctk.CTkFrame(tools_card, fg_color="transparent")
        tools.pack(fill="x", padx=13, pady=11)
        self.search_entry = ctk.CTkEntry(
            tools, placeholder_text="Search by student ID, name, or year", height=34,
            corner_radius=10, fg_color=ui.BACKGROUND, border_color=ui.BORDER,
            text_color=ui.INK, placeholder_text_color=ui.MUTED,
        )
        self.search_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.search_entry.bind("<Return>", lambda event=None: self.perform_search())
        ui.button(tools, "Search", self.perform_search, primary=True, width=76).pack(side="left", padx=(0, 8))
        ui.button(tools, "Show all", self.load_students, width=78).pack(side="left", padx=(0, 8))
        ui.button(tools, "Curriculum import", self.open_curriculum_import, width=122).pack(side="right")

        records = ui.card(self)
        records.pack(fill="both", expand=True, padx=17, pady=(0, 13))
        row = ctk.CTkFrame(records, fg_color="transparent")
        row.pack(fill="x", padx=13, pady=(10, 0))
        ui.label(row, "Student records", 18, True).pack(side="left")
        self.open_button = ui.button(row, "Open report", self.open_selected, state="disabled", width=101)
        self.open_button.pack(side="right")
        self.record_status = ui.label(records, "Search the archive or select Show all.", color=ui.MUTED)
        self.record_status.pack(fill="x", padx=13)
        self.records_tree = ui.table(records, (
            ("id", "Student ID", 112), ("name", "Full name", 224), ("year", "Year level", 85),
            ("entry", "Entry year", 100), ("graduation", "Graduation year", 125),
        ))
        self.records_tree.bind("<<TreeviewSelect>>", self.update_record_action)
        self.records_tree.bind("<Double-1>", lambda event: self.open_selected()
                               if self.records_tree.identify_row(event.y) else None)
        self.records_tree.bind("<Return>", lambda event=None: self.open_selected())

    @property
    def db_handler(self):
        if self._db_handler is None or not self._db_handler.conn.is_connected():
            self._db_handler = DatabaseHandler()
        return self._db_handler

    def destroy(self):
        if self._db_handler is not None:
            self._db_handler.close_db_connection()
        super().destroy()

    def load_students(self, students=None):
        try:
            if students is None:
                self.search_entry.delete(0, "end")
                students = self.db_handler.get_students_list()
        except Exception as error:
            messagebox.showerror("Archive", f"Could not load records: {error}", parent=self)
            return

        self.archive_rows = {}
        self.records_tree.delete(*self.records_tree.get_children())
        for index, student in enumerate(students):
            if isinstance(student, tuple):
                record = dict(zip(("ID_NO", "FULL_NAME", "YR", "ENROLLED_YEAR", "SCHOOL_YEAR"), student))
            else:
                record = dict(student)
            student_id = str(record["ID_NO"])
            if student_id in self.archive_rows:
                continue
            record["YEAR_GRADUATED"] = record.get("YEAR_GRADUATED") or record.get("SCHOOL_YEAR") or "N/A"
            self.archive_rows[student_id] = record
            self.records_tree.insert(
                "", "end", iid=student_id, values=(
                    student_id, record.get("FULL_NAME", ""), record.get("YR", ""),
                    record.get("ENROLLED_YEAR") or "—", record["YEAR_GRADUATED"],
                ), tags=("oddrow",) if index % 2 else (),
            )
        count = len(self.archive_rows)
        caption = "1 record" if count == 1 else f"{count:,} records"
        self.record_status.configure(text=caption if count else "No student records found.")
        self.update_record_action()

    def update_record_action(self, event=None):
        self.open_button.configure(state="normal" if self.records_tree.selection() else "disabled")

    def open_selected(self):
        selection = self.records_tree.selection()
        if selection:
            self.on_student_click(self.archive_rows[selection[0]])

    def open_curriculum_import(self):
        from frontend.pages.curriculum_screen import CurriculumScreen
        self.master.show_screen(CurriculumScreen, "Curriculum")

    styles = getSampleStyleSheet()   
    # Register Times New Roman font
    pdfmetrics.registerFont(TTFont('TimesNewRoman', 'C:\\Windows\\Fonts\\times.ttf'))
    pdfmetrics.registerFont(TTFont('TimesNewRomanBold', 'C:\\Windows\\Fonts\\timesbd.ttf'))


    def on_student_click(self, student_data):
        def add_header_footer(canvas, doc):
            canvas.saveState()

            page_number = canvas.getPageNumber()
            page_width = doc.pagesize[0]
            page_height = doc.pagesize[1]

            # Header image on every page
            header_image_path = LoginForm.resource_path("Image/Header.jpg")
            canvas.drawImage(header_image_path, x=0, y=page_height - 70, width=595.27, height=70)

            # Header text only on first page
            if page_number == 1:
                canvas.setFont("TimesNewRomanBold", 16)
                text = "BACHELOR OF SCIENCE IN COMPUTER SCIENCE"
                text_width = canvas.stringWidth(text, "Helvetica-Bold", 14)
                x_centered = (page_width - text_width) / 2
                canvas.drawString(x_centered, page_height - 120, text)

            # Footer image on every page
            footer_image_path = LoginForm.resource_path("Image/Foota.jpg")
            canvas.drawImage(footer_image_path, x=0, y=0, width=595.27, height=70)
            
            # Non-official logo (watermark effect)
            logo_path = LoginForm.resource_path("icons/non_official.jpg")
            
            # Load logo with transparency
            logo = ImageReader(logo_path)
            
            # Get logo dimensions
            logo_width, logo_height = logo.getSize()
            
            # Scale logo (adjust as needed)
            scale_factor = 0.5  # Adjust this to resize logo
            scaled_width = logo_width * scale_factor
            scaled_height = logo_height * scale_factor
            
            # Calculate center position
            x_centered = (page_width - scaled_width) / 2
            y_centered = (page_height - scaled_height) / 2

            # Prepare for tilted, transparent logo
            canvas.saveState()
            
            # Translate to the center of the page
            canvas.translate(page_width/2, page_height/2)
            
            # Rotate the canvas (adjust angle as needed)
            canvas.rotate(30)  # 30-degree tilt
            
            # Translate back
            canvas.translate(-page_width/2, -page_height/2)

            # Set low opacity for watermark effect
            canvas.setFillColorRGB(0, 0, 0, 0.2)  # Very light, almost transparent
            
            # Draw logo behind text (send backward)
            canvas.drawImage(
                logo_path, 
                x=x_centered, 
                y=y_centered, 
                width=scaled_width, 
                height=scaled_height, 
                mask='auto',  # Preserves transparency
                preserveAspectRatio=True)
            canvas.restoreState()

        try:
            temp_pdf =tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
            pdf_filename = temp_pdf.name
            temp_pdf.close()
            # Adjust page layout to account for header and footer
            def page_layout(canvas, doc):
                add_header_footer(canvas, doc)

            # Create document with adjusted margins
            doc = BaseDocTemplate(pdf_filename, pagesize=A4)

            # Create frames that account for header and footer
            frame = Frame(
                doc.leftMargin, 
                doc.bottomMargin + 100,  # Add space for footer
                doc.width, 
                doc.height - 200,  # Reduce height for header and footer
                id='normal'
            )

            # Create page template
            template = PageTemplate(id='TestTemplate', frames=frame, onPage=page_layout)
            doc.addPageTemplates([template])

            # Define styles
            styles = getSampleStyleSheet()
            # Create a custom style with Times New Roman
            times_normal_style = ParagraphStyle(
                'TimesNormalStyle',
                parent=styles['Normal'],
                fontName='TimesNewRoman',
                fontSize=12
            )
            # Create a bold Times New Roman style
            times_bold_style = ParagraphStyle(
                'TimesBoldStyle',
                parent=styles['Normal'],
                fontName='TimesNewRomanBold',
                fontSize=12
            )

            # Create a list to hold the PDF content
            content = []

            # Add student information as paragraphs
            student_info = [
                ("ID Number", student_data.get('ID_NO', 'N/A')),
                ("Full Name", student_data.get('FULL_NAME', 'N/A')),
                ("Year", student_data.get('YR', 'N/A')),
                ("Enrolled Year", student_data.get('ENROLLED_YEAR', '')),
                ("Year Graduated", student_data.get('YEAR_GRADUATED', 'N/A'))
            ]

            for label, value in student_info:
                content.append(Paragraph(f"<b>{label}:</b> {value}", times_normal_style))
                content.append(Spacer(1, 12))
            # Add an extra space after "Year Graduated"
            content.append(Spacer(1, 36))
            # Fetch curriculum data
            student_id = student_data.get('ID_NO', '')
            curriculum_columns, curriculum_data = self.db_handler.get_curriculum_regular(student_id)

            # Fetch student's grades
            # Add comprehensive debugging
            print("Student Data:", student_data)
            print("Student ID:", student_id)
            course_data = self.db_handler.get_course_data(student_id) or {}
            # Debugging course data
            """print("Retrieved Course Data:")
            for table, courses in course_data.items():
                print(f"{table}: {courses}")"""


            # Define the custom style for year semester
            year_level_style = ParagraphStyle(
                'YearLevelStyle',
                parent=styles['Normal'],  # Use Normal as the base style
                fontSize=12,              # Set font size to 12
                fontName='TimesNewRomanBold',
                spaceAfter=5
            )
            # Prepare combined course data for table
            combined_course_data = {}

            # Normalize curriculum data to dictionaries
            if curriculum_data and isinstance(curriculum_data[0], (tuple, list)):
                curriculum_data = [
                    dict(zip(curriculum_columns, course)) 
                    for course in curriculum_data
                ]
                
                # Group courses by year and semester
                for curriculum_course in curriculum_data:
                    def safe_get(course, key, default=''):
                        return course.get(key, default) if isinstance(course, dict) else default

                    year_level = safe_get(curriculum_course, 'YEAR_LEVEL')
                    #print(f"Processing year level: {year_level}")  # Debugging output
                    course_no = safe_get(curriculum_course, 'COURSE_NO')
                    descriptive_title = safe_get(curriculum_course, 'DESCRIPTIVE_TITLE')
                    units = safe_get(curriculum_course, 'UNITS')
                    lec = safe_get(curriculum_course, 'LEC')
                    lab = safe_get(curriculum_course, 'LAB')
                    prerequisite = safe_get(curriculum_course, 'PREREQUISITE')

                    grade = 'N/A'

                    for table_name, courses in course_data.items():
                        for course_item in courses:
                            if isinstance(course_item, list) and len(course_item) >= 2 and course_item[0] == course_no:
                                grade = course_item[1]
                                break
                            elif isinstance(course_item, dict) and course_item.get('course_code') == course_no:
                                grade = course_item.get('grade', 'N/A')
                                break

                        if grade != 'N/A':
                            break

                    # Use the updated year level titles
                    year_semester = self.get_year_level_title(year_level)

                    if year_semester not in combined_course_data:
                        combined_course_data[year_semester] = []

                    combined_course_data[year_semester].append([
                        Paragraph(course_no, times_normal_style),
                        Paragraph(descriptive_title, times_normal_style),
                        units,
                        lec,
                        lab,
                        Paragraph(prerequisite, times_normal_style),
                        grade
                    ])

            for year_semester, course_data in combined_course_data.items():
                if course_data:
                    course_table = Table(
                        [["Course No.", "Descriptive Title", "Units", "Lec", "Lab", "Prerequisite", "Grade"]] + course_data,
                        colWidths=[60, 200, 40, 40, 40, 80, 40]
                    )
                    course_table.setStyle(TableStyle([
                        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                        ('FONTNAME', (0, 0), (-1, 0), 'TimesNewRomanBold'),
                        ('BACKGROUND', (0, 1), (-1, -1), colors.transparent),
                        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                        ('GRID', (0, 0), (-1, -1), 1, colors.black),
                        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                        ('FONTNAME', (0, 1), (-1, -1), 'TimesNewRoman')
                    ]))
                    content.append(Paragraph("&nbsp;&nbsp;" + year_semester, year_level_style))
                    content.append(course_table)
                    content.append(Spacer(1, 42))

            doc.build(content)

            if os.name == 'nt':
                chrome_path = r'C:/Program Files/Google/Chrome/Application/chrome.exe'
                if os.path.exists(chrome_path):
                    subprocess.run([chrome_path, pdf_filename], shell=False)
                else:
                    messagebox.showerror("Printing Error", "Google Chrome executable not found.")
            else:
                messagebox.showerror("Printing Error", "Printing is only supported on Windows.")

        except Exception as e:
            import traceback
            traceback.print_exc()
            messagebox.showerror("Printing Error", f"An error occurred while printing: {str(e)}")


    def get_year_level_title(self, year_level):
        """Simple mapping of year levels to descriptive titles"""
        return {
            "1.1": "First Year First Semester",
            "1.2": "First Year Second Semester",
            "2.1": "Second Year First Semester",
            "2.2": "Second Year Second Semester",
            "3.1": "Third Year First Semester",
            "3.2": "Third Year Second Semester",
            "4.1": "Fourth Year First Semester",
            "4.2": "Fourth Year Second Semester"}.get(str(year_level), year_level)

    def perform_search(self):
        search_term = self.search_entry.get().strip()
        if not search_term:
            self.load_students()
            return
        try:
            self.load_students(self.db_handler.search_students(search_term))
        except Exception as error:
            messagebox.showerror("Archive search", f"Could not search records: {error}", parent=self)
