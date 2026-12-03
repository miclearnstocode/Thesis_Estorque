"""Grade-sheet parsing and student appraisal from the stored academic records."""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
import re

import pandas as pd


SEMESTERS = tuple(f"{year}.{term}" for year in range(1, 5) for term in (1, 2))
GRADE_CODES = {
    "INC": "INC", "INCOMPLETE": "INC",
    "DRP": "Dropped", "DROPPED": "Dropped",
    "W": "Withdrawn", "WITHDRAWN": "Withdrawn",
    "NO GRADE": "No Grade", "NG": "No Grade",
}
STUDENT_FIELDS = {"ID_NO", "LAST_NAME", "FIRST_NAME", "MIDDLE_NAME"}


def decode_grade(raw):
    if pd.isna(raw) or not str(raw).strip():
        return None, "No Grade"
    key = str(raw).strip().upper()
    if key in GRADE_CODES:
        return None, GRADE_CODES[key]
    try:
        grade = Decimal(key)
        if grade.is_finite() and grade == 0:
            return None, "No Grade"
        if grade.is_finite() and 1 <= grade <= 5:
            return grade, "Passed" if grade <= 3 else "Failed"
    except InvalidOperation:
        pass
    raise ValueError("Use a grade from 1.00 to 5.00, INC, DRP, W, or NG.")


def read_grade_sheet(path):
    extension = Path(path).suffix.casefold()
    if extension in {".xlsx", ".xlsm"}:
        data = pd.read_excel(path, dtype=str, keep_default_na=False, engine="openpyxl")
    elif extension == ".csv":
        data = pd.read_csv(path, dtype=str, keep_default_na=False)
    else:
        raise ValueError("Choose an Excel workbook (.xlsx or .xlsm) or a CSV file.")
    data.columns = data.columns.str.strip()
    aliases = {
        "student id": "ID_NO", "id no": "ID_NO", "id number": "ID_NO",
        "last name": "LAST_NAME", "first name": "FIRST_NAME", "middle name": "MIDDLE_NAME",
    }
    data = data.rename(columns={
        header: aliases.get(header.lower().replace("_", " "), header) for header in data.columns
    })
    if "ID_NO" not in data or not set(data.columns) - STUDENT_FIELDS:
        raise ValueError("The sheet must have a Student ID column and at least one course column.")
    if data.columns.duplicated().any():
        raise ValueError("The sheet has duplicate column headings.")
    data["ID_NO"] = data["ID_NO"].str.strip()
    if (data["ID_NO"] == "").any() or data["ID_NO"].str.casefold().duplicated().any():
        raise ValueError("Every student row must have a unique student ID.")
    for course in (column for column in data.columns if column not in STUDENT_FIELDS):
        for line, value in enumerate(data[course], start=2):
            try:
                decode_grade(value)
            except ValueError as error:
                raise ValueError(f"Row {line}, {course}: {error}") from error
    return data


@dataclass(frozen=True)
class CourseStanding:
    code: str
    title: str
    term: str
    units: int
    grade: object
    status: str
    has_attempt: bool
    prerequisites: tuple
    blocked_by: tuple


@dataclass(frozen=True)
class StudentAppraisal:
    student_id: str
    name: str
    classification: str
    email: str
    phone: str
    courses: tuple
    model_estimate: str | None = None

    def missing_grades(self):
        return tuple(course for course in self.courses if course.has_attempt and course.status in {"INC", "No Grade"})

    def enrollment(self, term):
        return tuple(course for course in self.courses if course.term == term and course.status != "Passed")


def registration_courses(appraisal, term):
    return tuple(
        course for course in appraisal.enrollment(term)
        if not course.blocked_by and course.status != "INC"
        and not (course.has_attempt and course.status == "No Grade")
    )


def prerequisite_codes(value, known_codes):
    text = (value or "").strip().upper()
    if text in {"", "-", "NONE", "N/A", "NA", "NIL", "NO PREREQUISITE", "NO PREREQUISITES"}:
        return ()
    # Keep an unmatched requirement visible for human review instead of silently clearing it.
    normalized = {re.sub(r"[^A-Z0-9]", "", code.upper()): code for code in known_codes}
    codes = []
    for segment in re.split(r"[,;/&+\n]|\bAND\b", text):
        token = segment.strip()
        if token:
            codes.append(normalized.get(re.sub(r"[^A-Z0-9]", "", token), token))
    return tuple(dict.fromkeys(codes))


def load_student_appraisal(database, student_id, include_model=False):
    cursor = database.cursor
    cursor.execute(
        """
        SELECT ID_NO, CONCAT_WS(' ', FIRST_NAME, NULLIF(MIDDLE_NAME, ''), LAST_NAME),
               EMAIL_ADDRESS, PHONE_NUMBER
        FROM student_information WHERE ID_NO = %s
        """, (student_id,),
    )
    profile = cursor.fetchone()
    cursor.execute(
        """
        SELECT a.id_no, CONCAT_WS(' ', a.first_name, NULLIF(a.middle_name, ''), a.last_name),
               a.email_address, a.course_no, a.descriptive_title, a.year_level,
               a.units, a.prerequisite, a.grades, a.grade_status, a.remarks, a.taken_school_year
        FROM appraised_curriculum a
        JOIN (
            SELECT appraised_id, id_no FROM appraised_curriculum WHERE id_no = %s
            ORDER BY appraised_at DESC, school_year DESC, appraised_id DESC LIMIT 1
        ) recent ON recent.appraised_id = a.appraised_id AND recent.id_no = a.id_no
        ORDER BY a.year_level, a.course_no
        """, (student_id,),
    )
    appraised = cursor.fetchall()
    if not profile and not appraised:
        raise ValueError("Student record not found.")
    if not profile:
        profile = (*appraised[0][:3], None)

    if appraised:
        subjects = [
            (code, title, level, units, prerequisite, grade, remarks, bool(taken) or status == "Credited")
            for _, _, _, code, title, level, units, prerequisite, grade, status, remarks, taken in appraised
        ]
    else:
        columns, courses = database.get_curriculum_regular(student_id)
        subjects = [
            (course["COURSE_NO"], course["DESCRIPTIVE_TITLE"], course["YEAR_LEVEL"],
             course["UNITS"], course["PREREQUISITE"], None, None, False)
            for course in (dict(zip(columns, row)) for row in courses)
        ]

    # Earlier passing results and transferred credits satisfy prerequisites even
    # when a later attempt is incomplete.
    grades = {}
    passed = {code for code, _, _, _, _, credit, _, _ in subjects if credit is not None and 1 <= credit <= 3}
    for results in database.check_all_tables_for_grades(student_id).values():
        for code, grade in results.items():
            if grade is not None and 1 <= grade <= 5:
                grades[code] = decode_grade(grade)
                if grade <= 3:
                    passed.add(code)
    cursor.execute(
        """
        SELECT COURSE_NO, grade, grade_status
        FROM student_grades WHERE ID_NO = %s
        ORDER BY school_year, FIELD(semester, '1st','2nd','Summer'), grade_id
        """, (student_id,),
    )
    for code, grade, status in cursor.fetchall():
        grades[code] = (grade, status)
        if status == "Passed":
            passed.add(code)
    known = {subject[0] for subject in subjects} | set(grades)
    completed = {code.casefold() for code in passed}
    standing = []
    for code, title, level, units, prerequisite, credit, remarks, attempted in subjects:
        imported = re.search(r"(?:^|\n)Imported grade status: ([^\n]*)$", remarks or "")
        fallback = (None, imported[1]) if imported else decode_grade(credit)
        grade, status = grades.get(code, fallback)
        requirements = prerequisite_codes(prerequisite, known)
        standing.append(CourseStanding(
            code, title or "", str(level) if level is not None else "", units or 0, grade, status, attempted or code in grades,
            requirements, tuple(requirement for requirement in requirements if requirement.casefold() not in completed),
        ))
    model = estimate_classification(cursor, profile[0]) if include_model else None
    return StudentAppraisal(
        profile[0], profile[1], "Irregular" if appraised else "Regular",
        profile[2] or (appraised[0][2] if appraised else "") or "", profile[3] or "",
        tuple(standing), model,
    )


def estimate_classification(cursor, student_id):
    """Fit an advisory classifier from other students' recorded grade patterns."""
    cursor.execute(
        """
        SELECT g.ID_NO, COUNT(*),
               AVG(g.grade_status = 'Passed'),
               AVG(g.grade_status = 'Failed'),
               AVG(g.grade_status IN ('INC', 'No Grade')),
               EXISTS (SELECT 1 FROM appraised_curriculum ac WHERE ac.id_no = g.ID_NO)
        FROM student_grades g
        GROUP BY g.ID_NO
        HAVING COUNT(*) >= 3
        """
    )
    inputs, labels, target = [], [], None
    for identifier, _, passed, failed, lacking, irregular in cursor.fetchall():
        features = (float(passed), float(failed), float(lacking))
        if identifier.casefold() == student_id.casefold():
            target = features
        else:
            inputs.append(features)
            labels.append(int(irregular))
    if target is None or min(labels.count(0), labels.count(1)) < 5:
        return None
    from sklearn.neighbors import KNeighborsClassifier
    model = KNeighborsClassifier(n_neighbors=5, weights="distance", n_jobs=1)
    model.fit(inputs, labels)
    confidence = model.predict_proba([target])[0]
    if max(confidence) < 0.7:
        return None
    return "Irregular" if model.classes_[confidence.argmax()] else "Regular"

