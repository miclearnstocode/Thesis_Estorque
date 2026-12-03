from configparser import ConfigParser
from pathlib import Path
import sys
import re
import logging
import pandas as pd
import mysql.connector
from mysql.connector.errorcode import ER_BAD_DB_ERROR
from datetime import datetime
import time, os, logging
import traceback
from backend.feedback import notify


from backend.data.database_schema import SCHEMA_OBJECTS, SCHEMA_STATEMENTS


from backend.services.student_monitoring import decode_grade


SEMESTER_TABLES = {
    "1.1": "first_year_first_semester",
    "1.2": "first_year_second_semester",
    "2.1": "second_year_first_semester",
    "2.2": "second_year_second_semester",
    "3.1": "third_year_first_semester",
    "3.2": "third_year_second_semester",
    "4.1": "fourth_year_first_semester",
    "4.2": "fourth_year_second_semester",
}


def semester_grades_sql(year_level):
    # Both sources exist in deparment.sql. Prefer the normalized row on overlap.
    year_level = str(year_level)
    table = SEMESTER_TABLES[year_level]
    semester = "1st" if year_level.endswith(".1") else "2nd"
    normalized = f'''
        SELECT sg.ID_NO, sg.school_year AS SCHOOL_YEAR, sg.COURSE_NO,
               sg.grade AS GRADES
        FROM student_grades sg
        JOIN curriculum_regular cr
            ON cr.curriculum_id = sg.curriculum_id AND cr.COURSE_NO = sg.COURSE_NO
        WHERE cr.YEAR_LEVEL = {year_level} AND sg.semester = '{semester}'
    '''
    return f'''
        SELECT current_grade.* FROM ({normalized}) current_grade
        UNION ALL
        SELECT legacy.ID_NO, legacy.SCHOOL_YEAR, legacy.COURSE_NO, legacy.GRADES
        FROM {table} legacy
        WHERE NOT EXISTS (
            SELECT 1 FROM ({normalized}) current_grade
            WHERE current_grade.ID_NO = legacy.ID_NO
              AND current_grade.SCHOOL_YEAR = legacy.SCHOOL_YEAR
              AND current_grade.COURSE_NO = legacy.COURSE_NO
        )
    '''


def read_database_config():
    config_dir = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[2]
    config_path = config_dir / "config.ini"

    config = ConfigParser(interpolation=None)
    with config_path.open(encoding="utf-8-sig") as config_file:
        config.read_file(config_file)
    return config


def load_database_settings():
    database = read_database_config()["database"]
    return {
        "host": database["host"],
        "port": database.getint("port"),
        "user": database["user"],
        "password": database["password"],
        "database": database["database"],
    }


class DatabaseHandler:
    def __init__(self):
        self.connection_settings = load_database_settings()
        try:
            self.conn, self.cursor = self.get_db_connection()
        except mysql.connector.Error as error:
            if error.errno != ER_BAD_DB_ERROR:
                raise
            DatabaseInitializer(self.connection_settings).create_database_and_tables()
            self.conn, self.cursor = self.get_db_connection()

    def get_db_connection(self):
        conn = mysql.connector.connect(**self.connection_settings, connection_timeout=5, use_pure=True)
        try:
            return conn, conn.cursor()
        except Exception:
            conn.close()
            raise

    def close_db_connection(self):
        self.conn.close()
    
    def get_curriculum_revision(self, school_year):
        self.cursor.execute(
            """
            SELECT c.curriculum_id, c.COURSE_NO, c.DESCRIPTIVE_TITLE, c.YEAR_LEVEL,
                   c.UNITS, c.LEC, c.LAB, c.PREREQUISITE, c.GRADES, c.SY_REVISION
            FROM curriculum_regular c
            WHERE c.curriculum_id = (
                SELECT v.curriculum_id FROM curriculum_version v
                WHERE v.effective_sy = %s
                ORDER BY v.is_active DESC, v.curriculum_id DESC
                LIMIT 1
            )
            ORDER BY c.YEAR_LEVEL, c.COURSE_NO
            """, (school_year,),
        )
        rows = self.cursor.fetchall()
        columns = (
            "Course_No", "Descriptive_Title", "Year_Level", "Units", "Lec", "Lab",
            "Prerequisite", "Grades", "SY_Revision",
        )
        return (rows[0][0] if rows else None, pd.DataFrame([row[1:] for row in rows], columns=columns))

    def saving_curriculum_data(self, processed_data):
        import mysql.connector

        if processed_data.empty:
            notify("error", "Error", "No data to save!")
            return False

        cursor = None
        try:
            effective_sy = processed_data['SY_Revision'].iloc[0]
            curriculum_name = f"Curriculum {effective_sy}"  # Optional: replace with GUI input if needed

            if not self.conn.is_connected():
                raise mysql.connector.Error("Database connection lost.")

            cursor = self.conn.cursor()

            # Step 1: Check if curriculum_version exists by effective_sy
            cursor.execute("SELECT curriculum_id FROM curriculum_version WHERE effective_sy = %s ORDER BY curriculum_id DESC LIMIT 1", (effective_sy,))
            result = cursor.fetchone()

            if result:
                curriculum_id = result[0]
            else:
                cursor.execute("INSERT INTO curriculum_version (effective_sy, name) VALUES (%s, %s)", (effective_sy, curriculum_name))
                curriculum_id = cursor.lastrowid

            # Step 2: Insert into curriculum_regular
            query = """INSERT INTO curriculum_regular 
                (Course_No, Descriptive_Title, Year_Level, Units, Lab, Lec, Prerequisite, Grades, sy_revision, curriculum_id)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"""

            values = [(row.Course_No, row.Descriptive_Title, row.Year_Level,
                    0 if pd.isna(row.Units) else row.Units,
                    0 if pd.isna(row.Lab) else row.Lab,
                    0 if pd.isna(row.Lec) else row.Lec,
                    '' if pd.isna(row.Prerequisite) else row.Prerequisite,
                    0 if pd.isna(row.Grades) else row.Grades,
                    effective_sy, curriculum_id) for _, row in processed_data.iterrows()]

            cursor.executemany(query, values)
            self.conn.commit()
            notify("info", "Success", "Curriculum data saved successfully!")
            return True

        except mysql.connector.Error as err:
            print("Error encountered:", err)
            if self.conn.is_connected():
                self.conn.rollback()
            notify("error", "Error", f"Database error: {err}")
            return False

        finally:
            if self.conn.is_connected():
                if cursor is not None:
                    cursor.close()
                self.conn.close()

    # ini sa pag add student           
    def saving_student_data(self, data):
        import mysql.connector

        if not data:
            notify("error", "Error", "No student data provided.")
            return

        try:
            if not self.conn.is_connected():
                raise mysql.connector.Error("Database connection lost.")
            
            self.cursor = self.conn.cursor()

            # Helper to get curriculum_id based on ENROLLED_YEAR
            def get_curriculum_id_for_year(enrolled_year):
                self.cursor.execute("""SELECT curriculum_id FROM curriculum_version WHERE effective_sy <= %s ORDER BY effective_sy DESC, curriculum_id DESC
                    LIMIT 1
                """, (enrolled_year,))
                result = self.cursor.fetchone()
                return result[0] if result else None

            processed_data = []
            for row in data:
                # Split full name into LAST, FIRST, MIDDLE (adjust if you're already handling this)
                full_name = row[1]
                parts = full_name.strip().split(",")
                last_name = parts[0].strip()
                first_middle = parts[1].strip().split(" ")
                first_name = first_middle[0]
                middle_name = " ".join(first_middle[1:]) if len(first_middle) > 1 else ""

                # Date conversion for BIRTHDAY
                try:
                    date_value = pd.to_datetime(row[6], errors='coerce')
                    bday = None if pd.isna(date_value) else date_value.date()
                except:
                    bday = None

                # Determine enrolled year (convert to format like '2025-2026')
                enrolled_year = row[12]
                to_be_enrolled_years = row[13] if len(row) > 13 else None

                curriculum_id = get_curriculum_id_for_year(enrolled_year)

                processed_row = (
                    row[0],         # ID_NO
                    last_name,      # LAST_NAME
                    first_name,     # FIRST_NAME
                    middle_name,    # MIDDLE_NAME
                    row[2],         # YR
                    row[3],         # AGE
                    bday,           # BIRTHDAY
                    row[4],         # SEX
                    row[5],         # PARENT_GUARDIAN
                    row[7],         # PHONE_NUMBER
                    row[8],         # EMAIL_ADDRESS
                    row[9],         # SHS
                    row[10],        # ADDRESS
                    enrolled_year,  # ENROLLED_YEAR
                    to_be_enrolled_years,
                    curriculum_id )
                processed_data.append(processed_row)

            # INSERT or UPDATE each student
            for row in processed_data:
                self.cursor.execute("SELECT COUNT(*) FROM student_information WHERE ID_NO = %s", (row[0],))
                if self.cursor.fetchone()[0] > 0:
                    update_query = """UPDATE student_information
                        SET LAST_NAME=%s, FIRST_NAME=%s, MIDDLE_NAME=%s, YR=%s, AGE=%s, BIRTHDAY=%s, 
                            SEX=%s, PARENT_GUARDIAN=%s, PHONE_NUMBER=%s, EMAIL_ADDRESS=%s, SHS=%s,
                            ADDRESS=%s, ENROLLED_YEAR=%s, TO_BE_ENROLLED_YEAR=%s, curriculum_id=%s
                        WHERE ID_NO=%s
                    """
                    self.cursor.execute(update_query, (*row[1:], row[0]))
                else:
                    insert_query = """INSERT INTO student_information (
                            ID_NO, LAST_NAME, FIRST_NAME, MIDDLE_NAME, YR, AGE, BIRTHDAY, SEX,
                            PARENT_GUARDIAN, PHONE_NUMBER, EMAIL_ADDRESS, SHS, ADDRESS,
                            ENROLLED_YEAR, TO_BE_ENROLLED_YEAR, curriculum_id) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """
                    self.cursor.execute(insert_query, row)

            self.conn.commit()
            notify("info", "Success", "Student data saved successfully!")

        except mysql.connector.Error as err:
            if self.conn.is_connected():
                self.conn.rollback()
            notify("error", "Database Error", f"{err}")
        finally:
            if self.conn.is_connected():
                self.cursor.close()
                self.conn.close()

    # ni hu sa appraised curriculum
    def save_appraised_data(self, appraised_id, id_no, last_name, first_name, middle_name,
                            year, sex, age, birthday, contact_number, email_address,
                            address, parent_guardian, matched_subjects, school_year, to_curriculum_id=None):
        if not school_year or matched_subjects.empty:
            raise ValueError("School year and matched subjects are required")

        birth_date = pd.to_datetime(birthday, errors="coerce")
        if pd.isna(birth_date):
            raise ValueError("Enter a valid birthday")
        phone = "".join(char for char in str(contact_number) if char.isdigit())
        if len(phone) > 10:
            raise ValueError("Contact number must fit the 10-digit phone field")

        try:
            self.cursor.execute(
                '''
                INSERT INTO student_information
                    (ID_NO, LAST_NAME, FIRST_NAME, MIDDLE_NAME, YR, AGE, SEX, BIRTHDAY,
                     PHONE_NUMBER, EMAIL_ADDRESS, ADDRESS, PARENT_GUARDIAN, SHS, student_type)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, '', 'Transferee')
                ON DUPLICATE KEY UPDATE BIRTHDAY = VALUES(BIRTHDAY),
                    PHONE_NUMBER = VALUES(PHONE_NUMBER), ADDRESS = VALUES(ADDRESS),
                    PARENT_GUARDIAN = VALUES(PARENT_GUARDIAN)
                ''',
                (id_no, last_name, first_name, middle_name, year, age, sex, birth_date.date(),
                 phone, email_address, address, parent_guardian),
            )

            subjects = []
            for row in matched_subjects.to_dict("records"):
                raw_grade = row["Grades"]
                grade = None if pd.isna(raw_grade) or raw_grade in ("", 0, "0", "0.00") else raw_grade
                subjects.append((
                    appraised_id, id_no, last_name, first_name, middle_name, year, sex, age,
                    email_address, row["Course_No"], row["Descriptive_Title"],
                    None if pd.isna(row["Year_Level"]) else row["Year_Level"],
                    *(0 if pd.isna(row[key]) else row[key] for key in ("Units", "Lec", "Lab")),
                    "" if pd.isna(row["Prerequisite"]) else row["Prerequisite"],
                    grade, school_year, "Credited" if grade is not None else "Not Yet Taken", to_curriculum_id,
                ))
            self.cursor.executemany(
                '''
                INSERT INTO appraised_curriculum
                    (appraised_id, id_no, last_name, first_name, middle_name, year, sex,
                     age, email_address, course_no, descriptive_title, year_level, units,
                     lec, lab, prerequisite, grades, school_year, grade_status, to_curriculum_id)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s)
                ''', subjects,
            )
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise

    def fetch_available_fallback_subjects(self, id_no):
        logging.debug(f"Fetching available fallback subjects for ID_NO: {id_no}")
        query = """
            SELECT 
                ac.course_no,
                ac.descriptive_title,
                ac.units
            FROM
                appraised_curriculum ac
            WHERE
                ac.id_no = %s AND
                (ac.grades IS NULL OR ac.grades = '0.00')  -- Assuming '0.00' indicates no grade
        """
        params = (id_no,)

        try:
            results = self.execute_query(query, params)

            if not results:
                logging.warning(f"No available fallback subjects found for ID_NO: {id_no}")
                return []

            logging.info(f"Found {len(results)} available fallback subjects for ID_NO: {id_no}")
            return results

        except mysql.connector.Error as err:
            logging.error(f"An error occurred while fetching fallback subjects: {err.msg}")
            return []

    # pag display sa irregular studnt baga
    def list_student_directory(self, irregular=False):
        if irregular:
            query = """
                SELECT id_no, last_name, first_name, middle_name, year, sex, email_address
                FROM (
                    SELECT ac.id_no, ac.last_name, ac.first_name, ac.middle_name,
                           ac.year, ac.sex, ac.email_address,
                           ROW_NUMBER() OVER (
                               PARTITION BY ac.id_no
                               ORDER BY ac.appraised_at DESC, ac.school_year DESC,
                                        ac.appraised_id DESC, ac.course_no
                           ) AS revision_rank
                    FROM appraised_curriculum ac
                ) latest
                WHERE revision_rank = 1
                ORDER BY last_name, first_name, id_no
            """
        else:
            query = """
                SELECT s.ID_NO, s.LAST_NAME, s.FIRST_NAME, s.MIDDLE_NAME,
                       s.YR, s.SEX, s.EMAIL_ADDRESS
                FROM student_information s
                WHERE NOT EXISTS (
                    SELECT 1 FROM appraised_curriculum ac WHERE ac.id_no = s.ID_NO
                )
                ORDER BY s.LAST_NAME, s.FIRST_NAME, s.ID_NO
            """
        self.cursor.execute(query)
        return self.cursor.fetchall()

    def fetch_irregular_students(self, id_no): 
        logging.debug(f"Fetching irregular student data for ID_NO: {id_no}")
        appraised_query = """
            SELECT 
                ac.appraised_id,
                ac.id_no, 
                ac.last_name,
                ac.first_name,
                ac.middle_name,
                ac.year, 
                ac.age, 
                ac.sex, 
                si.birthday AS birthday,
                si.PHONE_NUMBER AS contact_number,
                ac.email_address,
                si.address AS address,
                si.parent_guardian AS parent_guardian,
                ac.course_no, 
                ac.descriptive_title, 
                ac.year_level, 
                ac.units, 
                ac.lec, 
                ac.lab, 
                ac.prerequisite,
                ac.grades
            FROM
                appraised_curriculum ac
            LEFT JOIN student_information si ON si.ID_NO = ac.id_no
            WHERE
                ac.id_no = %s
        """

        appraised_params = (id_no,)

        try:
            appraised_results = self.execute_query(appraised_query, appraised_params)

            if not appraised_results:
                logging.warning(f"No appraised curriculum data found for ID_NO: {id_no}")
                return []

            # Semester progression mapping
            semester_progression = {
                '1.1': '1.2', '1.2': '2.1', 
                '2.1': '2.2', '2.2': '3.1', 
                '3.1': '3.2', '3.2': '4.1', 
                '4.1': '4.2', '4.2': 'Graduate'
            }

            # Group courses by year level
            year_level_courses = {}
            for record in appraised_results:
                year_level = str(record['year_level'])
                if year_level not in year_level_courses:
                    year_level_courses[year_level] = []
                year_level_courses[year_level].append(record)

            # Determine the current and next semester
            current_semester = None
            next_semester = None

            # Sort year levels to ensure progression
            sorted_year_levels = sorted(year_level_courses.keys(), 
                                        key=lambda x: (int(x.split('.')[0]), int(x.split('.')[1])))

            for year_level in sorted_year_levels:
                courses = year_level_courses[year_level]
                
                # Check if all courses in this year level have passing grades
                all_passed = all(
                    course['grades'] is not None and
                    1.0 <= float(course['grades']) <= 3.0  # Assuming passing grade is 1.0 or above
                    for course in courses
                )

                if all_passed:
                    # If all courses are passed, move to the next semester
                    current_semester = year_level
                    next_semester = semester_progression.get(year_level)
                    
                    logging.info(f"All courses in {year_level} are passed")
                    logging.info(f"Current Semester: {current_semester}")
                    logging.info(f"Next Semester: {next_semester}")
                    
                    break

            # If no progression found, use the lowest semester
            if not current_semester:
                current_semester = sorted_year_levels[0]
                next_semester = semester_progression.get(current_semester, '1.2')

            # Prepare results with semester information
            for record in appraised_results:
                record['current_sem'] = current_semester
                record['next_sem'] = next_semester

            return appraised_results

        except Exception as err:
            logging.error(f"An error occurred while fetching irregular student data: {err}")
            return []
                                    
    def update_student_yr(self, id_no): # para kat update ng year level ng student
        try:
            # Get all grades for the student
            all_grades = self.check_all_tables_for_grades(id_no)
            completed_semesters = set(all_grades.keys())
            print(f"\nChecking year level update for student ID: {id_no}")
            print(f"Completed semesters: {completed_semesters}")

            # Check for empty grades in each semester
            for semester, grades in all_grades.items():
                for course, grade in grades.items():
                    # Skip non-grade columns
                    if course in ['ID_NO', 'LAST_NAME', 'FIRST_NAME', 'MIDDLE_NAME', 'SCHOOL_YEAR']:
                        continue
                    
                    # Check for empty, None, or INC grades
                    if grade is None or str(grade).strip() == '' or str(grade).upper() == 'INC':
                        print(f"Found incomplete grade in {semester} for course {course}")
                        return None  # Don't update year if any empty grades found

            # Define semester requirements for each year
            year_requirements = {
                '2': {'first_year_first_semester', 'first_year_second_semester'},
                '3': {'second_year_first_semester', 'second_year_second_semester'},
                '4': {'third_year_first_semester', 'third_year_second_semester'},
                'Graduate': {'fourth_year_first_semester', 'fourth_year_second_semester'}
            }

            # Get current year level
            query = "SELECT YR FROM student_information WHERE ID_NO = %s"
            self.cursor.execute(query, (id_no,))
            result = self.cursor.fetchone()
            
            if not result:
                print(f"WARNING: No student found with ID: {id_no}")
                return None

            current_yr = result[0]
            print(f"Current year level: {current_yr}")

            # Determine new year level based on completed semesters
            new_yr = None
            for year, required_semesters in year_requirements.items():
                if required_semesters.issubset(completed_semesters):
                    if current_yr != 'Graduate':  # Don't update if already graduated
                        new_yr = year
                        print(f"Requirements met for year {year}")

            # Update if new year level is determined and all grades are complete
            if new_yr and new_yr != current_yr:
                print(f"Updating year level from {current_yr} to {new_yr}")
                update_query = "UPDATE student_information SET YR = %s WHERE ID_NO = %s"
                self.cursor.execute(update_query, (new_yr, id_no))
                self.conn.commit()
                print(f"Successfully updated student {id_no} year level to {new_yr}")
                return new_yr
            else:
                print("No year level update needed")
                return None

        except mysql.connector.Error as err:
            print(f"DATABASE ERROR: {err}")
            self.conn.rollback()
            return None
        except Exception as e:
            print(f"UNEXPECTED ERROR: {e}")
            return None
        
    def insert_students(self, table_name, data):
        try:
            # --- Add phone number validation here ---
            for row in data:
                phone = str(row.get('PHONE_NUMBER', '')).strip()
                phone_digits = ''.join(filter(str.isdigit, phone))
                if len(phone_digits) > 10:
                    notify("error", "Validation Error", f"Phone number '{phone}' exceeds 10 digits.")
                    return  # Stop the insert if any phone number is invalid
                row['PHONE_NUMBER'] = phone_digits  # Save only digits

            insert_query = """
                INSERT INTO student_information (
                    ID_NO, LAST_NAME, FIRST_NAME, MIDDLE_NAME,
                    YR, AGE, BIRTHDAY, SEX, PARENT_GUARDIAN, PHONE_NUMBER,
                    EMAIL_ADDRESS, SHS, ADDRESS, ENROLLED_YEAR
                ) VALUES (
                    %(ID_NO)s, %(LAST_NAME)s, %(FIRST_NAME)s, %(MIDDLE_NAME)s,
                    %(YR)s, %(AGE)s, %(BIRTHDAY)s, %(SEX)s, %(PARENT_GUARDIAN)s, %(PHONE_NUMBER)s,
                    %(EMAIL_ADDRESS)s, %(SHS)s, %(ADDRESS)s, %(ENROLLED_YEAR)s
                )
            """
            self.cursor.executemany(insert_query, data)
            self.conn.commit()
        except mysql.connector.Error as err:
            notify("error", "Database Error", f"Failed to insert data: {err}")
            self.conn.rollback()

    # ini ya hu sa regular student na display 
    def fetch_student_data(self, id_no, year_level):
        logging.debug(f"Fetching data for ID_NO: {id_no}, Year Level: {year_level}")        
        curriculum_query = """
            SELECT 
                si.ID_NO, 
                si.LAST_NAME,
                si.FIRST_NAME,
                si.MIDDLE_NAME,
                si.YR, 
                si.AGE,
                si.BIRTHDAY, 
                si.SEX, 
                si.PARENT_GUARDIAN,
                si.PHONE_NUMBER,
                si.EMAIL_ADDRESS,
                si.ADDRESS,
                cr.Course_No, 
                cr.Descriptive_Title, 
                cr.Year_Level, 
                cr.Units, 
                cr.Lec, 
                cr.Lab, 
                cr.Prerequisite
            FROM
                student_information si
            LEFT JOIN
                curriculum_regular cr ON (cr.curriculum_id = si.curriculum_id OR si.curriculum_id IS NULL)
                AND cr.YEAR_LEVEL = %s
            WHERE si.ID_NO = %s
        """
        curriculum_params = (year_level, id_no)

        try:
            curriculum_results = self.execute_query(curriculum_query, curriculum_params)
            if not curriculum_results:
                logging.warning(f"No curriculum data found for ID_NO: {id_no}, Year Level: {year_level}")
            else:
                # Update student name format in results
                for result in curriculum_results:
                    middle = result['MIDDLE_NAME']
                    middle_initial = f"{middle[0]}." if middle and len(middle) > 0 else ""
                    result['STUDENT_NAME'] = f"{result['LAST_NAME']}, {result['FIRST_NAME']} {middle_initial}".strip()
                    # Remove individual name fields if not needed
                    del result['LAST_NAME']
                    del result['FIRST_NAME']
                    del result['MIDDLE_NAME']

        except mysql.connector.Error as err:
            logging.error(f"An error occurred while fetching student data: {err.msg}")
            raise RuntimeError(f"An error occurred while fetching student data: {err.msg}")

        # Rest of the method remains the same
        table_mapping = {
            '1.1': 'first_year_first_semester',
            '1.2': 'first_year_second_semester',
            '2.1': 'second_year_first_semester',
            '2.2': 'second_year_second_semester',
            '3.1': 'third_year_first_semester',
            '3.2': 'third_year_second_semester',
            '4.1': 'fourth_year_first_semester',
            '4.2': 'fourth_year_second_semester'}

        all_grades_data = self.check_all_tables_for_grades(id_no)
        
        current_table = table_mapping.get(year_level)
        if current_table:
            if current_table in all_grades_data:
                enrollment_status = f"Student has grades for {year_level}"
            else:
                enrollment_status = f"No grades yet for {year_level}"
        else:
            enrollment_status = f"Invalid year level: {year_level}"

        # Update curriculum results with grades from all tables
        for curriculum in curriculum_results:
            course_no = curriculum['Course_No']
            for table, grades in all_grades_data.items():
                if course_no in grades:
                    curriculum[f'Grade_{table}'] = grades[course_no]

        logging.debug(f"All grades data: {all_grades_data}")
        logging.debug(f"Curriculum data with grades: {curriculum_results}")

        return {
            "curriculum_data": curriculum_results,
            "curriculum_regular_data": self.execute_query("SELECT * FROM curriculum_regular"),
            "enrollment_status": enrollment_status,
            "table_exists": current_table in all_grades_data,
            "has_grades": bool(all_grades_data.get(current_table)),
            "grades_data": all_grades_data}
    
        # pag check ng grade sa regular student
    def check_all_tables_for_grades(self, id_no):
        result = {}
        for year_level, table in SEMESTER_TABLES.items():
            grades = semester_grades_sql(year_level)
            self.cursor.execute(
                f'''
                SELECT COURSE_NO, GRADES FROM ({grades}) g
                WHERE ID_NO = %s AND GRADES IS NOT NULL AND GRADES <> 0
                ORDER BY SCHOOL_YEAR, COURSE_NO
                ''', (id_no,),
            )
            by_course = dict(self.cursor.fetchall())
            if by_course:
                result[table] = by_course
        return result

    def get_latest_school_year(self, id_no):
        """Get the latest school year from student information and then from student's grades"""
        try:
            # First, check the school year in student information table
            student_info_query = """
                SELECT ENROLLED_YEAR, YR 
                FROM student_information 
                WHERE ID_NO = %s 
            """
            
            student_info_result = self.execute_query(student_info_query, (id_no,))
            
            # If school year found in student information, process and return it
            if student_info_result and student_info_result[0]['YR']== '1':
                latest_school_year = student_info_result[0]['ENROLLED_YEAR']
                try:
                    # Ensure latest_school_year is treated as a string for formatting
                    if isinstance(latest_school_year, int): 
                        start_year = str(latest_school_year)
                        current_year = f"{start_year}-{int(start_year) + 1}"
                        return current_year
                    elif isinstance(latest_school_year, str):
                        return latest_school_year
                except (ValueError, IndexError):
                    return None
            
            # Determine which tables to check based on student's year
            table_mapping = {
                '1': [
                    'first_year_first_semester',
                    'first_year_second_semester'
                ],
                '2': [
                    'second_year_first_semester',
                    'second_year_second_semester'
                ],
                '3': [
                    'third_year_first_semester',
                    'third_year_second_semester'
                ],
                '4': [
                    'fourth_year_first_semester',
                    'fourth_year_second_semester'
                ]
            }
            
            # Determine the year level to check (use from student info if available)
            year_level = student_info_result[0]['YR'] if student_info_result else None
            
            # If year level is not found in student info, use a comprehensive search
            tables_to_check = table_mapping.get(year_level, [
                'first_year_first_semester',
                'first_year_second_semester',
                'second_year_first_semester',
                'second_year_second_semester',
                'third_year_first_semester',
                'third_year_second_semester',
                'fourth_year_first_semester',
                'fourth_year_second_semester'])
            
            latest_school_year = None
            
            levels_by_table = {table: level for level, table in SEMESTER_TABLES.items()}
            for table in tables_to_check:
                grades = semester_grades_sql(levels_by_table[table])
                query = f"""
                    SELECT SCHOOL_YEAR 
                    FROM ({grades}) g
                    WHERE ID_NO = %s 
                    AND SCHOOL_YEAR IS NOT NULL 
                    AND SCHOOL_YEAR != ''
                    ORDER BY SCHOOL_YEAR DESC 
                    LIMIT 1
                """
                
                result = self.execute_query(query, (id_no,))
                if result and result[0]['SCHOOL_YEAR']:
                    latest_school_year = result[0]['SCHOOL_YEAR']
                    break  # Stop after finding the first valid school year
            
            if latest_school_year:
                try:
                    # Reuse the parsing logic
                    def parse_school_year(year_str):
                        if '-' in year_str:
                            return year_str
                        
                        elif '/' in year_str:
                            return year_str
                        
                        else:
                            # If it's a single year, generate year range
                            try:
                                start_year = int(year_str)
                                return f"{start_year}-{start_year + 1}"
                            except ValueError:
                                return year_str
                    
                    return parse_school_year(latest_school_year)
                
                except (ValueError, IndexError):
                    return None
            
            return None
        
        except Exception as e:
            print(f"Error getting latest school year: {e}")
            return None
                    
    def get_latest_school_year_irregular(self, id_no):
        """Get the latest school year from appraised curriculum for irregular students"""
        try:
            query = """
                SELECT school_year
                FROM appraised_curriculum
                WHERE id_no = %s 
                AND school_year IS NOT NULL 
                AND school_year != ''
                ORDER BY school_year DESC 
                LIMIT 1
            """
            
            result = self.execute_query(query, (id_no,))
            
            if result and result[0]['school_year']:
                latest_school_year = result[0]['school_year']
                
                # Parse the last school year and increment for current
                try:
                    # Handle different possible formats
                    if '-' in latest_school_year:
                        # If already in format 2023-2024, return as is
                        if len(latest_school_year.split('-')) == 2:
                            return latest_school_year
                        
                        start_year = int(latest_school_year.split('-')[0])
                        current_school_year = f"{start_year}-{start_year + 1}"
                    
                    elif '/' in latest_school_year:
                        # If already in format 2023/2024, return as is
                        if len(latest_school_year.split('/')) == 2:
                            return latest_school_year
                        
                        start_year = int(latest_school_year.split('/')[0])
                        current_school_year = f"{start_year}/{start_year + 1}"
                    
                    else:
                        # If it's a single year
                        start_year = int(latest_school_year)
                        current_school_year = f"{start_year}-{start_year + 1}"
                    
                    return current_school_year
                
                except (ValueError, IndexError):
                    return None
            
            return None
            
        except Exception as e:
            print(f"Error getting latest school year for irregular student: {e}")
            return None
        
    # pag display sa curriculum data hatag also copy sa each ka student 
    def fetch_curriculum(self, year_level, id_no):
        logging.debug(f"Fetching curriculum data for Year Level: {year_level}, ID_NO: {id_no}")

        curriculum_query = """
            SELECT
                si.ID_NO, 
                si.LAST_NAME,
                si.FIRST_NAME,
                si.MIDDLE_NAME,
                si.YR, 
                si.AGE, 
                si.SEX, 
                si.EMAIL_ADDRESS,
                si.SHS,
                si.ADDRESS,
                cr.COURSE_NO, 
                cr.DESCRIPTIVE_TITLE, 
                cr.YEAR_LEVEL, 
                cr.UNITS, 
                cr.LEC, 
                cr.LAB, 
                cr.PREREQUISITE
            FROM
                student_information si
            LEFT JOIN
                curriculum_regular cr ON cr.YEAR_LEVEL = %s
                AND (cr.curriculum_id = si.curriculum_id OR si.curriculum_id IS NULL)
            WHERE
                si.ID_NO = %s
        """
        curriculum_params = (year_level, id_no)

        try:
            curriculum_results = self.execute_query(curriculum_query, curriculum_params)
            if not curriculum_results:
                logging.warning(f"No curriculum data found for Year Level: {year_level}, ID_NO: {id_no}")
            else:
                # Format student name and update results
                for result in curriculum_results:
                    result['STUDENT_NAME'] = f"{result['LAST_NAME']}, {result['FIRST_NAME']} {result['MIDDLE_NAME']}".strip()
                    # Remove individual name fields if not needed
                    del result['LAST_NAME']
                    del result['FIRST_NAME']
                    del result['MIDDLE_NAME']

        except mysql.connector.Error as err:
            logging.error(f"An error occurred while fetching curriculum data: {err.msg}")
            raise RuntimeError(f"An error occurred while fetching curriculum data: {err.msg}")

        return curriculum_results
    
    #old execute query method
    """def execute_query(self, query, params=None):
        logging.debug(f"Executing query: {query} with params: {params}")
        try:
            with self.conn.cursor(dictionary=True) as cursor:
                cursor.execute(query, params)
                if query.strip().lower().startswith("select"):
                    results = cursor.fetchall()
                    logging.debug(f"Fetched {len(results)} records.")
                    return results
                else:
                    self.conn.commit()
                    logging.debug("Query executed and changes committed.")
        except mysql.connector.Error as e:
            logging.error(f"Error executing query: {e}")
            self.conn.rollback()
            raise"""
       #new execute query method jan 8 2025 
    def execute_query(self, query, params=None):
        logging.debug(f"Executing query: {query} with params: {params}")
        cursor = None
        try:
            cursor = self.conn.cursor(dictionary=True)
            cursor.execute(query, params or ())
            if query.strip().lower().startswith("select"):
                results = cursor.fetchall()
                logging.debug(f"Fetched {len(results)} records.")
                return results
            else:
                self.conn.commit()
                logging.debug("Query executed and changes committed.")
        except mysql.connector.Error as e:
            logging.error(f"Error executing query: {e}")
            self.conn.rollback()
            raise
        finally:
            if cursor:
                cursor.close()

    def execute_query_with_retry(self, query, params=None, retries=3, delay=5):
        for attempt in range(retries):
            try:
                if not self.conn.is_connected():
                    self.conn.reconnect()
                cursor = self.conn.cursor(dictionary=True)
                cursor.execute(query, params or ())
                if query.strip().lower().startswith("select"):
                    results = cursor.fetchall()
                    return results
                else:
                    self.conn.commit()
                    return None
            except mysql.connector.Error as e:
                if attempt == retries - 1:
                    self.conn.rollback()
                    raise
                time.sleep(delay)
            finally:
                if cursor:
                    cursor.close()

    def get_existing_courses(self):
        self.cursor.execute("SELECT DISTINCT COURSE_NO FROM curriculum_regular")
        return set(row[0].strip().upper() for row in self.cursor.fetchall())

    def save_curriculum_grade(self, year_level, student_id, course_no, school_year, grade, status=None, overwrite=True):
        """Write the normalized grade when a curriculum course can be resolved."""
        semester = "1st" if year_level.endswith(".1") else "2nd"
        self.cursor.execute(
            """
            SELECT cr.curriculum_id
            FROM student_information si
            JOIN curriculum_regular cr ON cr.curriculum_id = si.curriculum_id
            WHERE si.ID_NO = %s AND cr.COURSE_NO = %s AND cr.YEAR_LEVEL = %s
            """,
            (student_id, course_no, year_level),
        )
        curriculum = self.cursor.fetchone()
        if curriculum is None:
            return False

        self.cursor.execute(
            """
            INSERT INTO academic_terms (school_year, semester) VALUES (%s, %s)
            ON DUPLICATE KEY UPDATE term_id = term_id
            """, (school_year, semester),
        )
        if status is None:
            grade, status = decode_grade(grade)
        on_duplicate = (
            "curriculum_id = VALUES(curriculum_id), grade = VALUES(grade), grade_status = VALUES(grade_status)"
            if overwrite else "grade_id = grade_id"
        )
        self.cursor.execute(
            f"""
            INSERT INTO student_grades
                (ID_NO, curriculum_id, COURSE_NO, school_year, semester, grade, grade_status)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE {on_duplicate}
            """,
            (student_id, curriculum[0], course_no, school_year, semester, grade, status),
        )
        return True

    def save_grading_data(self, grading_data, year, semester, school_year):
        try:
            # Clean DataFrame column names
            grading_data = grading_data.copy()
            grading_data.columns = grading_data.columns.str.strip()

            # Mappings for table name
            year_mapping = {
                "1st Year": "first_year",
                "2nd Year": "second_year",
                "3rd Year": "third_year",
                "4th Year": "fourth_year"
            }

            semester_mapping = {
                "1st Semester": "first_semester",
                "2nd Semester": "second_semester"
            }
            
            table_name = f"{year_mapping[year]}_{semester_mapping[semester]}"

            # Identify student info columns and course columns
            student_info_columns = ['ID_NO', 'LAST_NAME', 'FIRST_NAME', 'MIDDLE_NAME']
            course_columns = [col for col in grading_data.columns if col not in student_info_columns]

            # Insert query
            insert_query = f"""
            INSERT INTO `{table_name}` 
                (`ID_NO`, `LAST_NAME`, `FIRST_NAME`, `MIDDLE_NAME`, `SCHOOL_YEAR`, `COURSE_NO`, `GRADES`)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE `GRADES` = VALUES(`GRADES`)
            """

            level = f"{year[0]}.{semester[0]}"
            legacy_rows = []
            saved = False
            for row in grading_data.to_dict("records"):
                student = str(row["ID_NO"]).strip()
                names = tuple(str(row.get(column, "")).strip() for column in student_info_columns[1:])
                for course in course_columns:
                    raw = row[course]
                    if pd.isna(raw):
                        continue
                    grade, status = decode_grade(raw)
                    blank = not str(raw).strip() or (grade is None and status == "No Grade" and str(raw).strip().startswith("0"))
                    if self.save_curriculum_grade(
                        level, student, course, school_year, grade, status, overwrite=not blank,
                    ):
                        saved = True
                    elif grade is not None:
                        legacy_rows.append((student, *names, school_year, course, grade))
                    elif not blank:
                        raise ValueError(f"{student} · {course}: assign the course in the student's curriculum before importing {status}.")
            if legacy_rows:
                self.cursor.executemany(insert_query, legacy_rows)
                saved = True
            self.conn.commit()
            return saved

        except mysql.connector.Error as err:
            notify("error", "Database", f"Database Error: {err}")
            self.conn.rollback()
            return False
        except Exception as e:
            notify("error", "Database", f"Error saving grades: {e}")
            self.conn.rollback()
            return False
            
    def save_irregular_grading_data(self, grading_data, year, semester):
        level = f"{str(year).strip()[:1]}.{str(semester).strip()[:1]}"
        if level not in SEMESTER_TABLES:
            raise ValueError("Select a valid year and semester.")
        assignments = grading_data.to_dict("records") if isinstance(grading_data, pd.DataFrame) else grading_data
        saved = False
        try:
            for row in assignments:
                if pd.isna(row["grades"]) or not str(row["grades"]).strip():
                    continue
                grade, status = decode_grade(row["grades"])
                self.cursor.execute(
                    """
                    SELECT appraised_id, remarks FROM appraised_curriculum
                    WHERE id_no = %s AND course_no = %s
                    ORDER BY appraised_at DESC, ABS(year_level - %s), appraised_id DESC LIMIT 1
                    FOR UPDATE
                    """, (row["id_no"], row["course_no"], level),
                )
                record = self.cursor.fetchone()
                if record is None:
                    raise ValueError(f"{row['id_no']} · {row['course_no']}: course is not on the student's appraisal.")
                remarks = re.sub(r"(?:^|\n)Imported grade status: [^\n]*$", "", record[1] or "")
                if grade is None:
                    remarks = "\n".join(filter(None, (remarks, f"Imported grade status: {status}")))
                if len(remarks) > 255:
                    raise ValueError("The existing appraisal remarks leave no room for the imported grade status.")
                self.cursor.execute(
                    """
                    UPDATE appraised_curriculum
                    SET grades = %s, taken_school_year = %s, taken_semester = %s,
                        grade_status = %s, remarks = %s
                    WHERE appraised_id = %s AND id_no = %s AND course_no = %s
                    """,
                    (grade, row["school_year"], "1st" if level.endswith(".1") else "2nd",
                     "Credited" if status == "Passed" else "Not Yet Taken", remarks or None,
                     record[0], row["id_no"], row["course_no"]),
                )
                saved = True
            self.conn.commit()
            return saved
        except Exception:
            self.conn.rollback()
            raise

    def get_student_id(self, search_term=None):
        try:
            # Ensure we have a valid connection
            if not hasattr(self, 'conn') or not self.conn.is_connected():
                print("Reconnecting to database...")
                self.conn, self.cursor = self.get_db_connection()
            
            # Create a dictionary cursor
            dict_cursor = self.conn.cursor(dictionary=True)
            
            try:
                if search_term:
                    query = """
                        SELECT DISTINCT 
                            ID_NO, 
                            LAST_NAME,
                            FIRST_NAME,
                            MIDDLE_NAME
                        FROM student_information 
                        WHERE (LAST_NAME LIKE %s 
                            OR FIRST_NAME LIKE %s 
                            OR MIDDLE_NAME LIKE %s)
                        ORDER BY LAST_NAME, FIRST_NAME, MIDDLE_NAME
                    """
                    dict_cursor.execute(query, (f"%{search_term}%", f"%{search_term}%", f"%{search_term}%"))
                else:
                    query = """
                        SELECT DISTINCT 
                            ID_NO, 
                            LAST_NAME,
                            FIRST_NAME,
                            MIDDLE_NAME
                        FROM student_information 
                        ORDER BY LAST_NAME, FIRST_NAME, MIDDLE_NAME
                    """
                    dict_cursor.execute(query)
                
                results = dict_cursor.fetchall()
                print(f"Query results: {results}")  # Debug print
                
                # Format names for display
                formatted_names = []
                for row in results:
                    name = f"{row['LAST_NAME']} {row['FIRST_NAME']}"
                    if row['MIDDLE_NAME']:
                        name += f" {row['MIDDLE_NAME']}"
                    formatted_names.append(name)
                
                return {
                    'full_data': results if results else [],
                    'names': formatted_names if results else []
                }
                
            finally:
                dict_cursor.close()
                
        except mysql.connector.Error as err:
            print(f"Database Error: {err}")
            return {'full_data': [], 'names': []}
        except Exception as e:
            print(f"Error getting student data: {e}")
            return {'full_data': [], 'names': []}
        
    def get_student_by_id(self, id_no):
        """Fetch a single student's details by ID number"""
        try:
            query = """
                SELECT 
                    ID_NO,
                    LAST_NAME,
                    FIRST_NAME,
                    MIDDLE_NAME
                FROM student_information
                WHERE ID_NO = %s
            """
            self.cursor.execute(query, (id_no,))
            result = self.cursor.fetchone()
            
            if result:
                return {
                    'ID_NO': result[0],
                    'LAST_NAME': result[1],
                    'FIRST_NAME': result[2],
                    'MIDDLE_NAME': result[3]
                }
            return None
            
        except mysql.connector.Error as e:
            print(f"Database error fetching student: {e}")
            return None
        except Exception as e:
            print(f"Error fetching student: {e}")
            return None
        
    def check_student_existence(self, id_no):
        """
        Check if student exists in multiple tables
        
        Args:
            id_no (str): Student ID number to check
        
        Returns:
            bool: True if student exists in any table, False otherwise
        """
        try:
            # Check in student_information table
            query_student_info = """
            SELECT COUNT(*) FROM student_information 
            WHERE ID_NO = %s
            """
            self.cursor.execute(query_student_info, (id_no,))
            student_info_count = self.cursor.fetchone()[0]
            
            if student_info_count > 0:
                return True
            
            # Check in students table
            query_students = """
            SELECT COUNT(*) FROM students 
            WHERE ID_NO = %s
            """
            self.cursor.execute(query_students, (id_no,))
            students_count = self.cursor.fetchone()[0]
            
            if students_count > 0:
                return True
            
            # Check in appraised_curriculum table
            query_appraised = """
            SELECT COUNT(*) FROM appraised_curriculum 
            WHERE ID_NO = %s
            """
            self.cursor.execute(query_appraised, (id_no,))
            appraised_count = self.cursor.fetchone()[0]
            
            return appraised_count > 0
        
        except Exception as e:
            print(f"Error checking student existence: {e}")
            return False
        
    def verify_record_exists(self, id_no, course_no):
        """Verify if a record exists in appraised_curriculum
        Args:
            id_no (str): Student ID number
            course_no (str): Course number
        Returns:
            bool: True if record exists, False otherwise
        """
        try:
            query = """
            SELECT COUNT(*) 
            FROM appraised_curriculum 
            WHERE id_no = %s AND course_no = %s
            """
            self.cursor.execute(query, (id_no, course_no))
            count = self.cursor.fetchone()[0]
            
            return count > 0
        
        except Exception as e:
            print(f"Error verifying record existence: {e}")
            return False
            
    def update_appraised_grades(self, grades_df):
        """Update only grades column in appraised_curriculum table for existing records"""
        try:
            for _, row in grades_df.iterrows():
                # Only update the grades column, using other columns to identify the correct row
                update_query = """
                    UPDATE appraised_curriculum 
                    SET grades = %s, grade_status = 'Credited'
                    WHERE id_no = %s 
                    AND course_no = %s
                    AND (grades IS NULL OR grades = 0)
                """
                values = [row["grade"], row["id_no"], row["course_no"]]
                for column in ("year_level", "school_year"):
                    if column in row and pd.notna(row[column]):
                        update_query += f" AND {column} = %s"
                        values.append(row[column])
                self.cursor.execute(update_query, values)
                
                if self.cursor.rowcount == 0:
                    print(f"No update performed for student {row['id_no']}, course {row['course_no']} - record might not exist or already has a grade")
                else:
                    print(f"Successfully updated grade for student {row['id_no']}, course {row['course_no']}")
                    
            self.conn.commit()
            return True
        except Exception as e:
            self.conn.rollback()
            print(f"Error updating appraised grades: {e}")
            raise
                
    def save_manual_grades(self, grading_data, year_level, school_year):
        try:
            # Map year levels to table names (now each table should have columns: ID_NO, LAST_NAME, FIRST_NAME, MIDDLE_NAME, SCHOOL_YEAR, COURSE_NO, GRADES)
            year_mapping = {
                "1.1": "first_year_first_semester",
                "1.2": "first_year_second_semester",
                "2.1": "second_year_first_semester",
                "2.2": "second_year_second_semester",
                "3.1": "third_year_first_semester",
                "3.2": "third_year_second_semester",
                "4.1": "fourth_year_first_semester",
                "4.2": "fourth_year_second_semester"}

            table_name = year_mapping.get(year_level)
            if not table_name:
                raise ValueError(f"Invalid year level: {year_level}")

            grades = semester_grades_sql(year_level)

            # Define valid grades
            valid_grades = {1.0, 1.25, 1.5, 1.75, 2.0, 2.25, 2.5, 2.75, 3.0, 5.0}

            # Process each row in the grading data
            for _, row in grading_data.iterrows():
                try:
                    course_no = row['Course No.'].strip()
                    # Convert grade to decimal and validate
                    try:
                        grade = float(row['Grade'])
                        if grade not in valid_grades:
                            raise ValueError(
                                f"Invalid grade {grade} for course {course_no}. "
                                f"Valid grades are: {', '.join(map(str, valid_grades))}"
                            )
                    except ValueError as ve:
                        if "could not convert string to float" in str(ve):
                            raise ValueError(f"Invalid grade format for course {course_no}: {row['Grade']}")
                        raise ve

                    # Check if the record already exists
                    check_query = f"""
                        SELECT COUNT(*) FROM ({grades}) g
                        WHERE ID_NO = %s AND COURSE_NO = %s AND SCHOOL_YEAR = %s
                    """
                    self.cursor.execute(check_query, (
                        row['ID_NO'].strip(),
                        course_no,
                        school_year.strip()
                    ))
                    exists = self.cursor.fetchone()[0]

                    if exists:
                        # Do not update, just show message and skip
                        notify("warning", 
                            "Duplicate Entry",
                            f"Grade for student {row['ID_NO']} in course {course_no} for {school_year} already exists. Double entry detected."
                        )
                        continue

                    # Insert the grade for this student, course, and school year
                    insert_query = f"""
                    INSERT INTO `{table_name}` 
                        (`ID_NO`, `LAST_NAME`, `FIRST_NAME`, `MIDDLE_NAME`, `SCHOOL_YEAR`, `COURSE_NO`, `GRADES`)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """
                    values = (
                        row['ID_NO'].strip(),
                        row['Last Name'].strip(),
                        row['First Name'].strip(),
                        row['Middle Name'].strip(),
                        school_year.strip(),
                        course_no,
                        grade
                    )
                    if not self.save_curriculum_grade(year_level, values[0], course_no, values[4], grade):
                        self.cursor.execute(insert_query, values)

                except ValueError as ve:
                    notify("error", "Validation Error", str(ve))
                    self.conn.rollback()
                    return False

            self.conn.commit()
            return True

        except mysql.connector.Error as err:
            self.conn.rollback()
            notify("error", "Database Error", f"Error saving grades: {err}")
            return False
        except Exception as e:
            self.conn.rollback()
            notify("error", "Error", f"An unexpected error occurred: {e}")
            return False

            
    def check_student_source(self, id_no):
        """Check if a student exists in student_information or appraised curriculum.
        Args:
            id_no (str): Student ID number to check.
        Returns:
            str: 'appraised' if found in appraised curriculum, 
                'regular' if found in student_information,
                'not_found' otherwise."""
        try:
            # First check appraised curriculum
            query_appraised = """
                SELECT COUNT(*) FROM appraised_curriculum 
                WHERE id_no = %s
            """
            self.cursor.execute(query_appraised, (id_no,))
            appraised_count = self.cursor.fetchone()[0]

            if appraised_count > 0:
                return 'appraised'  # Found in appraised curriculum

            # Check student_information table
            query_student_info = """
                SELECT COUNT(*) FROM student_information 
                WHERE ID_NO = %s
            """
            self.cursor.execute(query_student_info, (id_no,))
            student_info_count = self.cursor.fetchone()[0]

            if student_info_count > 0:
                return 'regular'  # Found in student_information

            return 'not_found'  # Not found in any table

        except Exception as e:
            print(f"Error checking student source: {e}")
            return 'not_found'  # Return not found on error

    def get_student_info(self):
        try:
            query = """
                SELECT 
                    ID_NO,
                    LAST_NAME,
                    FIRST_NAME,
                    MIDDLE_NAME,
                    YR,
                    AGE,
                    SEX,
                    EMAIL_ADDRESS,
                    SHS,
                    ADDRESS
                FROM student_information
                ORDER BY LAST_NAME, FIRST_NAME, MIDDLE_NAME
            """
            self.cursor.execute(query)
            result = self.cursor.fetchall()
            columns = ['ID_NO', 'LAST_NAME', 'FIRST_NAME', 'MIDDLE_NAME', 'YR', 'AGE', 
                      'SEX', 'EMAIL_ADDRESS', 'SHS', 'ADDRESS']
            return pd.DataFrame(result, columns=columns)
        except mysql.connector.Error as e:
            notify("error", "Student information", f"Could not get student information: {e}")
            return pd.DataFrame()

    def get_missing_grades(self, year_level):
        grades = semester_grades_sql(year_level)
        self.cursor.execute(
            f'''
            SELECT DISTINCT si.ID_NO,
                   CONCAT_WS(' ', CONCAT(si.LAST_NAME, ','), si.FIRST_NAME,
                             NULLIF(si.MIDDLE_NAME, '')) AS STUDENT_NAME,
                   cr.COURSE_NO
            FROM student_information si
            JOIN curriculum_regular cr
              ON cr.curriculum_id = si.curriculum_id OR si.curriculum_id IS NULL
            WHERE cr.YEAR_LEVEL = %s AND NOT EXISTS (
                SELECT 1 FROM ({grades}) g
                WHERE g.ID_NO = si.ID_NO AND g.COURSE_NO = cr.COURSE_NO AND g.GRADES IS NOT NULL
            )
            ORDER BY STUDENT_NAME, cr.COURSE_NO
            ''', (year_level,),
        )
        return pd.DataFrame(self.cursor.fetchall(), columns=["ID_NO", "STUDENT_NAME", "COURSE_NO"])

    def existing_grade_pairs(self, year_level, school_year, irregular=False):
        if irregular:
            self.cursor.execute(
                """
                SELECT DISTINCT id_no, course_no FROM appraised_curriculum
                WHERE grades > 0 OR remarks LIKE '%Imported grade status:%'
                """
            )
            return {(student.casefold(), course.casefold()) for student, course in self.cursor.fetchall()}

        grades = semester_grades_sql(year_level)
        self.cursor.execute(
            f"SELECT ID_NO, COURSE_NO FROM ({grades}) g WHERE SCHOOL_YEAR = %s AND GRADES IS NOT NULL",
            (school_year,),
        )
        return {(student.casefold(), course.casefold()) for student, course in self.cursor.fetchall()}

    def check_existing_grade(self, student_id, course_no, year, semester, school_year):
        grades = semester_grades_sql(f"{year[0]}.{semester[0]}")
        self.cursor.execute(
            f'''
            SELECT EXISTS (
                SELECT 1 FROM ({grades}) g WHERE ID_NO = %s AND COURSE_NO = %s
                    AND SCHOOL_YEAR = %s AND GRADES IS NOT NULL
            )
            ''', (student_id, course_no, school_year),
        )
        return bool(self.cursor.fetchone()[0])

    def create_users_table(self):
        self.cursor.execute("SELECT 1 FROM admin_management LIMIT 0")
        self.cursor.fetchall()

    def save_user(self, id, email, hashed_password, salt, username):
        try:
            # Validate input
            if not all([email, hashed_password, salt, username]):
                raise ValueError("All fields are required")

            # Email validation
            import re
            if not re.match(r"[^@]+@[^@]+\.[^@]+", email):
                raise ValueError("Invalid email format")

            # Username validation
            if len(username) < 3:
                raise ValueError("Username must be at least 3 characters long")

            # Check for existing email
            check_query = "SELECT * FROM admin_management WHERE email = %s"
            self.cursor.execute(check_query, (email,))
            existing_user = self.cursor.fetchone()
            
            if existing_user:
                raise ValueError("Email already registered")

            # Check for existing username
            check_username_query = "SELECT * FROM admin_management WHERE username = %s"
            self.cursor.execute(check_username_query, (username,))
            existing_username = self.cursor.fetchone()
            
            if existing_username:
                raise ValueError("Username already taken")

            # Prepare insert query
            insert_query = """
                INSERT INTO admin_management 
                    (id, username, email, password, salt, role, is_active, registration_date, last_login) 
                VALUES 
                    (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """
            
            # Get current timestamp
            current_time = datetime.now()
            
            # Execute insert
            self.cursor.execute(insert_query, (
                id,               # New id field
                username, 
                email, 
                hashed_password, 
                salt,
                'user',           # Default role
                False,            # Default is_active status
                current_time,     # Registration date
                current_time      # Set last_login to current time
            ))
            
            id = self.cursor.lastrowid
            self.conn.commit()
            
            # Log successful registration
            logging.info(f"New user registered: {username} ({email}) with ID: {id}")
            
            return True
        
        except mysql.connector.Error as db_error:
            # Specific database-related error handling
            print(f"Database Error: {db_error}")
            self.conn.rollback()
            
            # Check for specific MySQL error codes
            if db_error.errno == mysql.connector.errorcode.ER_DUP_ENTRY:
                raise ValueError("A user with this ID, email, or username already exists")
            
            raise RuntimeError(f"Database error occurred: {db_error}")
        
        except ValueError as ve:
            # Validation error handling
            print(f"Validation Error: {ve}")
            self.conn.rollback()
            raise
        
        except Exception as e:
            # Catch-all for any other unexpected errors
            print(f"Unexpected Error in save_user: {e}")
            self.conn.rollback()
            raise RuntimeError(f"An unexpected error occurred: {e}")
                
    def record_user_login(self, user_id):
        self.cursor.execute(
            "UPDATE admin_management SET last_login = CURRENT_TIMESTAMP WHERE id = %s",
            (user_id,),
        )
        self.conn.commit()

    def get_next_user_id(self):
        self.cursor.execute("SELECT MAX(id) FROM admin_management")  # Adjust the table name as necessary
        result = self.cursor.fetchone()
        return (result[0] + 1) if result[0] is not None else 0  # Start from 0 if no users exist

    def get_user_by_email(self, email):
        try:
            if not email:
                return None
            
            query = """
                SELECT id, username, email, password, salt, role, is_active, last_login 
                FROM admin_management 
                WHERE email = %s
            """
            self.cursor.execute(query, (email,))
            user = self.cursor.fetchone()
            
            if user:
                return {
                    'id': user[0],
                    'username': user[1],
                    'email': user[2],
                    'password': user[3],
                    'salt': user[4],
                    'role': user[5],
                    'is_active': user[6],
                    'last_login': user[7]
                }
            return None
        
        except Error as e:
            print(f"Error retrieving user: {e}")
            return None

    def __del__(self):
        """Cleanup method for database connection"""
        try:
            # Only close if explicitly requested or program is truly ending
            if hasattr(self, '_closing') and self._closing:
                if self.conn.is_connected():
                    self.cursor.close()
                    self.conn.close()
                    print("MySQL connection explicitly closed")
        except:
            pass
    def close(self):
        """Method to explicitly close the connection when needed"""
        self._closing = True
        try:
            if self.conn.is_connected():
                self.cursor.close()
                self.conn.close()
                print("MySQL connection explicitly closed")
        except Exception as e:
            print(f"Error closing connection: {e}")
            
    def create_templates_table(self):
        self.cursor.execute("SELECT 1 FROM templates LIMIT 0")
        self.cursor.fetchall()

    def save_templates_to_database(self, file_paths):
        """
        Saves multiple CSV files to the 'templates' table in the database.
        """
        try:
            for file_path in file_paths:
                # Extract file name
                file_name = os.path.basename(file_path)

                # Read the CSV file
                with open(file_path, 'r') as file:
                    csv_data = file.read()

                # Insert the file into the database
                query = "INSERT INTO templates (file_name, file_data) VALUES (%s, %s)"
                self.cursor.execute(query, (file_name, csv_data))

            # Commit the transaction
            self.conn.commit()
            print(f"{len(file_paths)} files saved to the database.")

        except Exception as e:
            print(f"Error saving files to the database: {e}")
            self.conn.rollback()

        finally:
            # Close the cursor and connection
            self.cursor.close()
            self.conn.close()

    def preload_grade_data(self):
        """Preload grade data for all semesters"""
        try:
            grade_data = {}
            semesters = [
                "1.1", "1.2", "2.1", "2.2",
                "3.1", "3.2", "4.1", "4.2"
            ]
            
            for semester in semesters:
                grade_data[semester] = self.get_grades_by_semester(semester, "2023-2024", "All")
            
            return grade_data
            
        except Exception as e:
            print(f"Error preloading grade data: {e}")
            return {}
        
    def get_grades_by_semester(self, year_level, school_year, sex_filter):
        grades = semester_grades_sql(year_level)
        query = f'''
            SELECT si.ID_NO, si.SEX,
                   CONCAT_WS(' ', CONCAT(si.LAST_NAME, ','), si.FIRST_NAME,
                             NULLIF(si.MIDDLE_NAME, '')) AS Student_Name,
                   g.COURSE_NO, g.GRADES
            FROM ({grades}) g
            JOIN student_information si ON si.ID_NO = g.ID_NO
            WHERE g.SCHOOL_YEAR = %s AND (
                %s = 'All' OR si.SEX = %s
                OR (%s IN ('Male', 'Female') AND si.SEX = LEFT(%s, 1))
            )
            ORDER BY si.LAST_NAME, si.FIRST_NAME, si.MIDDLE_NAME, si.ID_NO, g.COURSE_NO
        '''
        self.cursor.execute(query, (school_year, sex_filter, sex_filter, sex_filter, sex_filter))
        students = {}
        courses = set()
        for student_id, sex, name, course, grade in self.cursor.fetchall():
            courses.add(course)
            row = students.setdefault(student_id, {
                "ID_NO": student_id, "SEX": sex, "Student_Name": name,
            })
            row[course] = grade
        columns = ["ID_NO", "SEX", "Student_Name", *sorted(courses)]
        return {
            "columns": columns,
            "data": [{column: row.get(column) for column in columns} for row in students.values()],
        }

    def deans_list_years(self):
        self.cursor.execute(
            """
            SELECT school_year FROM academic_terms
            UNION SELECT school_year FROM deans_list
            ORDER BY school_year DESC
            """
        )
        return [row[0] for row in self.cursor.fetchall()]

    def get_deans_list(self, school_year=None, semester=None):
        self.cursor.execute(
            """
            SELECT ID_NO, TRIM(student_name), school_year, semester, year_level, gwa,
                   units_counted, worst_grade
            FROM v_deans_list
            WHERE (%s IS NULL OR school_year = %s) AND (%s IS NULL OR semester = %s)
            ORDER BY school_year DESC, FIELD(semester, '1st', '2nd', 'Summer', 'Annual'),
                     gwa, student_name, ID_NO
            """, (school_year, school_year, semester, semester),
        )
        return self.cursor.fetchall()

    def deans_list_eligibility(self, school_year, semester):
        if semester not in {"1st", "2nd", "Summer", "Annual"}:
            raise ValueError("Select a valid Dean’s List period.")
        self.cursor.execute(
            """
            SELECT max_gwa, max_single_grade,
                   IF(%s = 'Annual', min_units_annual, min_units_semester)
            FROM deans_list_criteria
            WHERE school_year IN (%s, 'DEFAULT')
            ORDER BY (school_year = 'DEFAULT'), criteria_id
            LIMIT 1
            """, (semester, school_year),
        )
        criteria = self.cursor.fetchone()
        if criteria is None:
            raise ValueError("Dean’s List criteria have not been configured for this year.")

        # Apply the same limits as sp_generate_deans_list without replacing saved honors.
        self.cursor.execute(
            """
            SELECT g.ID_NO, TRIM(g.student_name), g.school_year, %s,
                   MAX(g.curriculum_year) AS year_level,
                   ROUND(SUM(IF(g.counts_in_gwa = 1, g.grade * g.UNITS, 0))
                         / NULLIF(SUM(IF(g.counts_in_gwa = 1, g.UNITS, 0)), 0), 2) AS gwa,
                   SUM(IF(g.counts_in_gwa = 1, g.UNITS, 0)) AS units_counted,
                   MAX(g.grade) AS worst_grade
            FROM v_student_grades g
            JOIN student_information si ON si.ID_NO = g.ID_NO AND si.is_active = 1
            WHERE g.school_year = %s AND (%s = 'Annual' OR g.semester = %s)
            GROUP BY g.ID_NO, g.student_name, g.school_year
            HAVING SUM(g.grade_status <> 'Passed') = 0
               AND gwa <= %s AND worst_grade <= %s AND units_counted >= %s
            ORDER BY gwa, g.student_name, g.ID_NO
            """, (semester, school_year, semester, semester, *criteria),
        )
        return self.cursor.fetchall()

    def get_available_school_years(self, year_level):
        grades = semester_grades_sql(year_level)
        self.cursor.execute(f"SELECT DISTINCT SCHOOL_YEAR FROM ({grades}) g ORDER BY SCHOOL_YEAR DESC")
        return [row[0] for row in self.cursor.fetchall()] or ["No data available"]

    def update_grade(self, student_id, course_no, new_grade, year_level, school_year):
        table = SEMESTER_TABLES[year_level]
        semester = "1st" if year_level.endswith(".1") else "2nd"
        try:
            self.cursor.execute(
                '''
                UPDATE student_grades sg
                JOIN curriculum_regular cr
                    ON cr.curriculum_id = sg.curriculum_id AND cr.COURSE_NO = sg.COURSE_NO
                SET sg.grade = %s, sg.grade_status = CASE
                    WHEN %s IS NULL THEN 'No Grade' WHEN %s <= 3 THEN 'Passed' ELSE 'Failed' END
                WHERE sg.ID_NO = %s AND sg.COURSE_NO = %s AND sg.school_year = %s
                    AND sg.semester = %s AND cr.YEAR_LEVEL = %s
                ''', (new_grade, new_grade, new_grade, student_id, course_no, school_year, semester, year_level),
            )
            self.cursor.execute(
                f"UPDATE {table} SET GRADES = %s WHERE ID_NO = %s AND COURSE_NO = %s AND SCHOOL_YEAR = %s",
                (new_grade, student_id, course_no, school_year),
            )
            self.conn.commit()
            return True
        except mysql.connector.Error as err:
            self.conn.rollback()
            notify("error", "Error", f"Failed to update grade: {err}")
            return False

    def get_all_users(self):
        """Fetch all users with their status and last login"""
        try:
            query = """
                SELECT id, username, role, last_login, is_active 
                FROM Admin_management 
                ORDER BY username
            """
            self.cursor.execute(query)
            return self.cursor.fetchall()
        except Exception as e:
            print(f"Error fetching users: {e}")
            return []

    def update_user_status(self, user_id, new_status):
        try:
            self.cursor.execute(
                "UPDATE admin_management SET is_active = %s WHERE id = %s",
                (new_status, user_id),
            )
            changed = self.cursor.rowcount > 0
            self.conn.commit()
            return changed
        except mysql.connector.Error:
            self.conn.rollback()
            raise

    def register_student(self, student_id, last_name, middle_name, first_name, password):
        self.cursor.execute("""
            INSERT INTO studgrade_pass (ID_NO, LAST_NAME, MIDDLE_NAME, FIRST_NAME, PASSWORD)
            VALUES (%s, %s, %s, %s, %s)
        """, (student_id, last_name, middle_name, first_name, password))
        self.conn.commit()

    def get_student(self, student_id):
        self.cursor.execute(
            """
            SELECT ID_NO, LAST_NAME, MIDDLE_NAME, FIRST_NAME, PASSWORD
            FROM studgrade_pass WHERE ID_NO = %s AND is_active = 1
            """, (student_id,),
        )
        return self.cursor.fetchone()

    def get_grades(self, student_id):
        by_semester = self.check_all_tables_for_grades(student_id)
        return [
            (level, course, grade)
            for level, table in SEMESTER_TABLES.items()
            for course, grade in sorted(by_semester.get(table, {}).items())
        ]

    def school_year(self, student_id, semester):
        if semester not in SEMESTER_TABLES:
            return "N/A"
        grades = semester_grades_sql(semester)
        self.cursor.execute(
            f"SELECT MAX(SCHOOL_YEAR) FROM ({grades}) g WHERE ID_NO = %s", (student_id,),
        )
        return self.cursor.fetchone()[0] or "N/A"

    def get_descriptive_title(self, course_no):
        cursor = self.conn.cursor()
        try:
            query = "SELECT DESCRIPTIVE_TITLE FROM curriculum_regular WHERE COURSE_NO = %s ORDER BY is_active DESC, curriculum_id DESC LIMIT 1"
            cursor.execute(query, (course_no,))
            result = cursor.fetchone()
            cursor.fetchall()  # Consume any remaining results to avoid "Unread result found" error
            return result[0] if result else "Unknown"
        finally:
            cursor.close()

    def get_students_list(self):
        """Retrieve list of students for display purposes"""
        try:
            # Ensure connection is active
            if not self.conn or not self.conn.is_connected():
                self.conn, self.cursor = self.get_db_connection()

            # Query to get basic student information
            query = """
            SELECT 
                ID_NO, 
                CONCAT(LAST_NAME, ', ', FIRST_NAME, ' ', COALESCE(MIDDLE_NAME, '')) AS FULL_NAME,
                YR,
                ENROLLED_YEAR
            FROM student_information
            ORDER BY LAST_NAME, FIRST_NAME
            """
            
            self.cursor.execute(query)
            students = self.cursor.fetchall()

            return students

        except mysql.connector.Error as e:
            notify("error", "Retrieval Error", f"Failed to retrieve students: {e}")
            return []

    def search_students(self, search_term):
        """Search students by ID, Name, or Year"""
        try:
            # Ensure connection is active
            if not self.conn or not self.conn.is_connected():
                self.conn, self.cursor = self.get_db_connection()

            # Comprehensive search query
            search_query = """
            SELECT 
                ID_NO, 
                CONCAT(LAST_NAME, ', ', FIRST_NAME, ' ', COALESCE(MIDDLE_NAME, '')) AS FULL_NAME,
                YR,
                ENROLLED_YEAR
            FROM student_information 
            WHERE ID_NO LIKE %s OR 
                  CONCAT(LAST_NAME, ' ', FIRST_NAME, ' ', COALESCE(MIDDLE_NAME, '')) LIKE %s OR
                  YR = %s
            ORDER BY LAST_NAME, FIRST_NAME
            """
            
            # Prepare search parameters
            search_param = f"%{search_term}%"
            
            # Try to convert search term to year if possible
            try:
                year_param = int(search_term)
            except ValueError:
                year_param = 0
            
            # Execute search
            self.cursor.execute(search_query, (search_param, search_param, year_param))
            students = self.cursor.fetchall()

            return students

        except mysql.connector.Error as e:
            notify("error", "Search Error", f"Failed to search students: {e}")
            return []
        
    def get_students_list(self):
        """Retrieve list of students for display purposes, filtered by year value of 4, and include SCHOOL_YEAR."""
        try:
            # Ensure connection is active
            if not self.conn or not self.conn.is_connected():
                self.conn, self.cursor = self.get_db_connection()

            # Query to get basic student information, filtered by YR = 4
            query = """
            SELECT 
                ID_NO, 
                CONCAT(LAST_NAME, ', ', FIRST_NAME, ' ', COALESCE(MIDDLE_NAME, '')) AS FULL_NAME,
                YR,
                ENROLLED_YEAR
            FROM student_information
            WHERE YR = 4
            ORDER BY LAST_NAME, FIRST_NAME
            """
            
            self.cursor.execute(query)
            students = self.cursor.fetchall()

            # Convert to list of dictionaries if not already
            if students and isinstance(students[0], dict):
                students_list = students
            elif students:
                # Convert tuple results to dictionary
                column_names = ['ID_NO', 'FULL_NAME', 'YR', 'ENROLLED_YEAR']
                students_list = [dict(zip(column_names, student)) for student in students]
            else:
                return []

            # Add SCHOOL_YEAR to each student's data
            for student in students_list:
                id_no = student['ID_NO']
                school_year = self.get_school_year(id_no)  # Retrieve SCHOOL_YEAR
                student['SCHOOL_YEAR'] = school_year

            return students_list

        except mysql.connector.Error as e:
            notify("error", "Retrieval Error", f"Failed to retrieve students: {e}")
            return []
        
    def get_school_year(self, id_no):
        if not self.conn.is_connected():
            self.conn, self.cursor = self.get_db_connection()
        return self.school_year(id_no, "4.2")

    def search_students(self, search_term):
        """
        Search students by ID, Name, or Year
        """
        try:
            # Ensure connection is active
            if not self.conn or not self.conn.is_connected():
                self.conn, self.cursor = self.get_db_connection()

            # Comprehensive search query
            search_query = """
            SELECT 
                ID_NO, 
                CONCAT(LAST_NAME, ', ', FIRST_NAME, ' ', COALESCE(MIDDLE_NAME, '')) AS FULL_NAME,
                YR,
                ENROLLED_YEAR
            FROM student_information 
            WHERE ID_NO LIKE %s OR 
                  CONCAT(LAST_NAME, ' ', FIRST_NAME, ' ', COALESCE(MIDDLE_NAME, '')) LIKE %s OR
                  YR = %s
            ORDER BY LAST_NAME, FIRST_NAME
            """
            
            # Prepare search parameters
            search_param = f"%{search_term}%"
            
            # Try to convert search term to year if possible
            try:
                year_param = int(search_term)
            except ValueError:
                year_param = 0
            
            # Execute search
            self.cursor.execute(search_query, (search_param, search_param, year_param))
            students = self.cursor.fetchall()

            # Convert to list of dictionaries if not already
            if students and isinstance(students[0], dict):
                return students
            elif students:
                # Convert tuple results to dictionary
                column_names = ['ID_NO', 'FULL_NAME', 'YR', 'ENROLLED_YEAR']
                return [dict(zip(column_names, student)) for student in students]
            
            return []

        except mysql.connector.Error as e:
            notify("error", "Search Error", f"Failed to search students: {e}")
            return []
        
    def get_course_data(self, student_id):
        return {
            table: [[course, grade] for course, grade in sorted(grades.items())]
            for table, grades in self.check_all_tables_for_grades(student_id).items()
        }

    def get_course_columns(self, table_name):
        level = next(level for level, table in SEMESTER_TABLES.items() if table == table_name)
        grades = semester_grades_sql(level)
        self.cursor.execute(f"SELECT DISTINCT COURSE_NO FROM ({grades}) g ORDER BY COURSE_NO")
        return [row[0] for row in self.cursor.fetchall()]

    def get_curriculum_regular(self, student_id=None):
        try:
            # Ensure connection is active
            if not self.conn.is_connected():
                self.conn, self.cursor = self.get_db_connection()

            query = """
                SELECT 
                    COURSE_NO, 
                    DESCRIPTIVE_TITLE, 
                    YEAR_LEVEL, 
                    UNITS, 
                    LEC, 
                    LAB, 
                    PREREQUISITE, 
                    GRADES
                FROM 
                    curriculum_regular
                WHERE curriculum_id = COALESCE(
                    (SELECT curriculum_id FROM student_information WHERE ID_NO = %s),
                    (SELECT curriculum_id FROM curriculum_version
                     ORDER BY is_active DESC, effective_sy DESC, curriculum_id DESC LIMIT 1)
                )
                ORDER BY YEAR_LEVEL, COURSE_NO
            """
            
            # Execute the query
            self.cursor.execute(query, (student_id,))
            
            # Fetch results
            results = self.cursor.fetchall()
            
            # Check if results are empty
            if not results:
                logging.warning("No curriculum data found")
                return [], []

            # Extract column names
            column_names = [desc[0] for desc in self.cursor.description]
            
            # Log successful retrieval
            logging.info(f"Retrieved {len(results)} curriculum records")
            
            return column_names, results

        except mysql.connector.Error as err:
            # Detailed MySQL error logging
            logging.error(f"MySQL Database error: {err}")
            print(f"MySQL Database error: {err}")
            
            # Additional detailed error tracking
            traceback.print_exc()
            return [], []

    def get_unenrolled_students(self, year_level, current_sy):
        """Fetch students of a given year level who are not yet enrolled in both first and second semester.
        :param year_level: The year level of students (1, 2, 3, or 4).
        :param current_sy: The current school year (e.g., "2024-2025").
        :return: List of dictionaries containing student details.
        """
        if str(year_level) not in {"1", "2", "3", "4"}:
            return []

        first_grades = semester_grades_sql(f"{year_level}.1")
        second_grades = semester_grades_sql(f"{year_level}.2")
        try:
            query = f"""
                SELECT s.ID_NO, s.LAST_NAME, s.FIRST_NAME, s.MIDDLE_NAME, s.YR, s.ENROLLED_YEAR
                FROM student_information s
                LEFT JOIN ({first_grades}) fyfs ON s.ID_NO = fyfs.ID_NO AND fyfs.SCHOOL_YEAR = %s
                LEFT JOIN ({second_grades}) fyss ON s.ID_NO = fyss.ID_NO AND fyss.SCHOOL_YEAR = %s
                WHERE s.YR = %s  
                AND fyfs.ID_NO IS NULL AND fyss.ID_NO IS NULL;
            """

            # Debugging: Print query before executing
            print(f"Executing query for {year_level}-year students: {query} with {current_sy}")

            self.cursor.execute(query, (current_sy, current_sy, year_level))
            students = self.cursor.fetchall()

            # Debugging: Print fetched students
            print(f"Fetched {year_level}-year students: {students}")

            if not students:
                print(f"No {year_level}-year students found.")
                return []

            #Now using the format_students function to structure the data
            return self.format_students(students)

        except mysql.connector.Error as err:
            print(f"{year_level} year Database error: {err}")
            return []
    def get_next_semester(self, id_no):
        """
        Returns the next semester key (e.g., '1.2', '2.1', etc.) for a student based on their completed grades.
        """
        semester_order = ['1.1', '1.2', '2.1', '2.2', '3.1', '3.2', '4.1', '4.2']
        completed = set()
        all_grades = self.check_all_tables_for_grades(id_no)
        for sem in semester_order:
            if sem in all_grades and all_grades[sem]:
                completed.add(sem)
        # Find the last completed semester
        last_completed = None
        for sem in semester_order:
            if sem in completed:
                last_completed = sem
        # Return the next semester in order
        if last_completed:
            idx = semester_order.index(last_completed)
            if idx + 1 < len(semester_order):
                return semester_order[idx + 1]
            else:
                return "Graduate"
        else:
            return semester_order[0]  # If none completed, start at 1.1
    def format_students(self, students):
        """
        Helper function to format student data into a list of dictionaries,
        fetching the latest enrollment STATUS from the enrollment table.
        """
        def semester_number_to_word(semester_key):
            """
            Convert semester part of a key like '1.1' or '2.2' to '1st' or '2nd'.
            """
            if '.' in semester_key:
                sem_part = semester_key.split('.')[1]
                if sem_part == '1':
                    return "1st"
                elif sem_part == '2':
                    return "2nd"
            return semester_key  # fallback
        student_list = []
        for row in students:
            id_no = row[0]
            # Fetch the latest enrollment status for this student
            self.cursor.execute("""
                SELECT STATUS 
                FROM enrollment 
                WHERE ID_NO = %s 
                ORDER BY ENROLLMENT_DATE DESC, enrollment_id DESC 
                LIMIT 1
            """, (id_no,))
            status_result = self.cursor.fetchone()
            status = status_result[0] if status_result else "Not Enrolled"
            # Get the next semester to be enrolled
            next_semester = self.get_next_semester(id_no)

            student_list.append({
                "ID_NO": id_no,
                "LAST_NAME": row[1],
                "FIRST_NAME": row[2],
                "MIDDLE_NAME": row[3] if row[3] else "",
                "YEAR_LEVEL": row[4],
                "ENROLLMENT_STATUS": status,
                "SEMESTER": semester_number_to_word(next_semester)
            })
        return student_list
    
    def create_enrollment_table(self):
        self.cursor.execute("SELECT 1 FROM enrollment LIMIT 0")
        self.cursor.fetchall()

    def save_enrollment(self, id_no, school_year, status="Enrolled"):
        """Save one enrollment per student and school year through the app."""
        try:
            # The supplied enrollment table has no unique key on student and year.
            self.cursor.execute(
                "SELECT ID_NO FROM student_information WHERE ID_NO = %s FOR UPDATE",
                (id_no,),
            )
            if self.cursor.fetchone() is None:
                raise ValueError(f"Student {id_no} does not exist")
            self.cursor.execute(
                """
                SELECT enrollment_id FROM enrollment
                WHERE ID_NO = %s AND SCHOOL_YEAR = %s
                ORDER BY ENROLLMENT_DATE DESC, enrollment_id DESC LIMIT 1
                """, (id_no, school_year),
            )
            existing = self.cursor.fetchone()
            if existing:
                self.cursor.execute(
                    "UPDATE enrollment SET STATUS = %s, ENROLLMENT_DATE = NOW() WHERE enrollment_id = %s",
                    (status, existing[0]),
                )
            else:
                self.cursor.execute(
                    """
                    INSERT INTO enrollment (ID_NO, SCHOOL_YEAR, STATUS)
                    VALUES (%s, %s, %s)
                    """, (id_no, school_year, status),
                )
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise

    def update_enrollment_status_bulk(self, id_list, year_level, school_year, batch_size=100):
        """
        Set ENROLLMENT_STATUS to 'Enrolled' for all students in id_list for the given year_level and school_year.
        """
        if not id_list:
            return
        if not self.conn.is_connected():
            self.conn.reconnect()
        for i in range(0, len(id_list), batch_size):
            batch = id_list[i:i+batch_size]
            placeholders = ','.join(['%s'] * len(batch))
            query = f"""
                UPDATE enrollment
                SET STATUS = 'Enrolled'
                WHERE SCHOOL_YEAR = %s AND ID_NO IN ({placeholders})
            """
            self.cursor.execute(query, (school_year, *batch))
        self.conn.commit()

class DatabaseInitializer:
    """Class responsible for initializing database and tables"""

    def __init__(self, connection_settings):
        self.connection_settings = dict(connection_settings)

    def create_database_and_tables(self, refresh_objects=False):
        """Create the configured schema after MySQL reports that it is missing."""
        server_settings = self.connection_settings.copy()
        database = server_settings.pop("database")
        quoted_database = "`" + database.replace("`", "``") + "`"
        with mysql.connector.connect(**server_settings, use_pure=True) as conn, conn.cursor() as cursor:
            cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS {quoted_database} "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci"
            )
            conn.database = database

            for statement in SCHEMA_STATEMENTS:
                cursor.execute(statement)
            for statement in SCHEMA_OBJECTS:
                if not refresh_objects:
                    statement = re.sub(
                        r"^CREATE OR REPLACE (VIEW|PROCEDURE|TRIGGER) ",
                        r"CREATE \1 IF NOT EXISTS ",
                        statement,
                        count=1,
                    )
                cursor.execute(statement)
            conn.commit()


def main():
    from argparse import ArgumentParser

    parser = ArgumentParser(description="Refresh the views, procedures and triggers for the configured MariaDB schema.")
    parser.add_argument("--refresh-schema", action="store_true", required=True)
    parser.parse_args()
    DatabaseInitializer(load_database_settings()).create_database_and_tables(refresh_objects=True)
    print("Database schema objects refreshed.")


if __name__ == "__main__":
    main()
