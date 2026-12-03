"""Schema definitions from deparment.sql, without exported records."""

SCHEMA_STATEMENTS = (
    r"""CREATE TABLE IF NOT EXISTS `academic_terms` (
  `term_id` int(11) NOT NULL AUTO_INCREMENT,
  `school_year` varchar(9) NOT NULL,
  `semester` varchar(10) NOT NULL,
  `start_date` date DEFAULT NULL,
  `end_date` date DEFAULT NULL,
  `is_current` tinyint(1) NOT NULL DEFAULT 0,
  `grades_open` tinyint(1) NOT NULL DEFAULT 1,
  PRIMARY KEY (`term_id`),
  UNIQUE KEY `uq_term` (`school_year`,`semester`),
  CONSTRAINT `chk_term_sem` CHECK (`semester` in ('1st','2nd','Summer'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    r"""CREATE TABLE IF NOT EXISTS `admin_management` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `username` varchar(100) NOT NULL,
  `email` varchar(100) NOT NULL,
  `password` varchar(255) NOT NULL,
  `salt` varchar(255) NOT NULL,
  `role` varchar(50) NOT NULL,
  `is_active` tinyint(1) NOT NULL,
  `last_login` datetime NOT NULL,
  `registration_date` datetime NOT NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    r"""CREATE TABLE IF NOT EXISTS `curriculum_version` (
  `curriculum_id` int(11) NOT NULL AUTO_INCREMENT,
  `name` varchar(100) DEFAULT NULL,
  `effective_sy` varchar(9) DEFAULT NULL,
  `is_active` tinyint(1) DEFAULT 1,
  `description` varchar(255) DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT current_timestamp(),
  `created_by` int(11) DEFAULT NULL,
  PRIMARY KEY (`curriculum_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    r"""CREATE TABLE IF NOT EXISTS `deans_list_criteria` (
  `criteria_id` int(11) NOT NULL AUTO_INCREMENT,
  `school_year` varchar(9) NOT NULL,
  `max_gwa` decimal(3,2) NOT NULL DEFAULT 1.75,
  `max_single_grade` decimal(3,2) NOT NULL DEFAULT 2.50,
  `min_units_semester` int(11) NOT NULL DEFAULT 15,
  `min_units_annual` int(11) NOT NULL DEFAULT 30,
  PRIMARY KEY (`criteria_id`),
  UNIQUE KEY `uq_dlc_sy` (`school_year`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    r"""CREATE TABLE IF NOT EXISTS `students` (
  `ID_NO` varchar(25) NOT NULL,
  `LAST_NAME` varchar(100) NOT NULL,
  `FIRST_NAME` varchar(100) NOT NULL,
  `MIDDLE_NAME` varchar(100) NOT NULL,
  `YEAR` int(11) NOT NULL,
  `AGE` int(11) NOT NULL,
  `SEX` int(11) NOT NULL,
  `EMAIL_ADDRESS` varchar(250) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    r"""CREATE TABLE IF NOT EXISTS `studgrade_pass` (
  `ID_NO` varchar(30) NOT NULL,
  `LAST_NAME` varchar(110) NOT NULL,
  `MIDDLE_NAME` varchar(110) NOT NULL,
  `FIRST_NAME` varchar(110) NOT NULL,
  `PASSWORD` varchar(100) DEFAULT NULL,
  `password_hash` varchar(255) DEFAULT NULL,
  `is_active` tinyint(1) NOT NULL DEFAULT 1,
  `deactivated_at` datetime DEFAULT NULL,
  `last_login` datetime DEFAULT NULL,
  PRIMARY KEY (`ID_NO`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    r"""CREATE TABLE IF NOT EXISTS `templates` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `file_name` varchar(255) NOT NULL,
  `file_data` longtext NOT NULL,
  `uploaded_at` timestamp NOT NULL DEFAULT current_timestamp(),
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    r"""CREATE TABLE IF NOT EXISTS `appraised_curriculum` (
  `appraised_id` varchar(20) NOT NULL,
  `id_no` varchar(50) NOT NULL,
  `last_name` varchar(110) NOT NULL,
  `first_name` varchar(100) NOT NULL,
  `middle_name` varchar(100) NOT NULL,
  `year` int(11) DEFAULT NULL,
  `sex` varchar(10) DEFAULT NULL,
  `age` int(11) DEFAULT NULL,
  `email_address` varchar(100) DEFAULT NULL,
  `course_no` varchar(100) NOT NULL,
  `descriptive_title` varchar(255) DEFAULT NULL,
  `year_level` decimal(3,1) DEFAULT NULL,
  `units` int(11) DEFAULT NULL,
  `lec` int(11) DEFAULT NULL,
  `lab` int(11) DEFAULT NULL,
  `prerequisite` varchar(255) DEFAULT NULL,
  `grades` decimal(5,2) DEFAULT NULL,
  `school_year` varchar(100) NOT NULL,
  `from_curriculum_id` int(11) DEFAULT NULL,
  `to_curriculum_id` int(11) DEFAULT NULL,
  `credited_from_course_no` varchar(100) DEFAULT NULL,
  `taken_school_year` varchar(9) DEFAULT NULL,
  `taken_semester` varchar(10) DEFAULT NULL,
  `grade_status` enum('Credited','Not Yet Taken') NOT NULL DEFAULT 'Not Yet Taken',
  `appraised_by` int(11) DEFAULT NULL,
  `appraised_at` datetime NOT NULL DEFAULT current_timestamp(),
  `remarks` varchar(255) DEFAULT NULL,
  PRIMARY KEY (`appraised_id`,`id_no`,`course_no`),
  KEY `idx_ac_student` (`id_no`),
  KEY `idx_ac_from` (`from_curriculum_id`),
  KEY `idx_ac_to` (`to_curriculum_id`),
  KEY `idx_ac_by` (`appraised_by`),
  CONSTRAINT `fk_ac_by` FOREIGN KEY (`appraised_by`) REFERENCES `admin_management` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_ac_from` FOREIGN KEY (`from_curriculum_id`) REFERENCES `curriculum_version` (`curriculum_id`),
  CONSTRAINT `fk_ac_to` FOREIGN KEY (`to_curriculum_id`) REFERENCES `curriculum_version` (`curriculum_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    r"""CREATE TABLE IF NOT EXISTS `curriculum_regular` (
  `COURSE_NO` varchar(100) NOT NULL,
  `DESCRIPTIVE_TITLE` varchar(255) NOT NULL,
  `YEAR_LEVEL` decimal(5,1) NOT NULL,
  `UNITS` int(11) NOT NULL,
  `LEC` int(11) NOT NULL,
  `LAB` int(11) NOT NULL,
  `PREREQUISITE` varchar(255) NOT NULL,
  `GRADES` decimal(10,2) NOT NULL,
  `SY_REVISION` varchar(100) NOT NULL,
  `curriculum_id` int(11) NOT NULL,
  `counts_in_gwa` tinyint(1) NOT NULL DEFAULT 1,
  `is_active` tinyint(1) NOT NULL DEFAULT 1,
  PRIMARY KEY (`curriculum_id`,`COURSE_NO`),
  KEY `curriculum_id` (`curriculum_id`),
  CONSTRAINT `curriculum_regular_ibfk_1` FOREIGN KEY (`curriculum_id`) REFERENCES `curriculum_version` (`curriculum_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    r"""CREATE TABLE IF NOT EXISTS `grade_uploads` (
  `upload_id` int(11) NOT NULL AUTO_INCREMENT,
  `file_name` varchar(255) NOT NULL,
  `school_year` varchar(9) NOT NULL,
  `semester` varchar(10) NOT NULL,
  `uploaded_by` int(11) DEFAULT NULL,
  `uploaded_at` datetime NOT NULL DEFAULT current_timestamp(),
  `rows_total` int(11) NOT NULL DEFAULT 0,
  `rows_ok` int(11) NOT NULL DEFAULT 0,
  `rows_failed` int(11) NOT NULL DEFAULT 0,
  `status` enum('Pending','Processed') NOT NULL DEFAULT 'Pending',
  `remarks` varchar(255) DEFAULT NULL,
  PRIMARY KEY (`upload_id`),
  KEY `idx_gu_term` (`school_year`,`semester`),
  KEY `idx_gu_by` (`uploaded_by`),
  CONSTRAINT `fk_gu_by` FOREIGN KEY (`uploaded_by`) REFERENCES `admin_management` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_gu_term` FOREIGN KEY (`school_year`, `semester`) REFERENCES `academic_terms` (`school_year`, `semester`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    r"""CREATE TABLE IF NOT EXISTS `student_information` (
  `ID_NO` varchar(100) NOT NULL,
  `curriculum_id` int(11) DEFAULT NULL,
  `LAST_NAME` varchar(100) NOT NULL,
  `FIRST_NAME` varchar(100) NOT NULL,
  `MIDDLE_NAME` varchar(100) NOT NULL,
  `YR` varchar(100) NOT NULL,
  `AGE` varchar(100) NOT NULL,
  `BIRTHDAY` date DEFAULT NULL,
  `SEX` char(25) NOT NULL,
  `PARENT_GUARDIAN` varchar(150) DEFAULT NULL,
  `PHONE_NUMBER` varchar(10) DEFAULT NULL,
  `EMAIL_ADDRESS` varchar(100) NOT NULL,
  `SHS` varchar(100) NOT NULL,
  `ADDRESS` varchar(100) NOT NULL,
  `ENROLLED_YEAR` varchar(15) DEFAULT NULL,
  `TO_BE_ENROLLED_YEAR` varchar(20) DEFAULT NULL,
  `student_type` enum('New','Transferee','Returnee','Shiftee') NOT NULL DEFAULT 'New',
  `date_registered` datetime NOT NULL DEFAULT current_timestamp(),
  `registered_by` int(11) DEFAULT NULL,
  `is_active` tinyint(1) NOT NULL DEFAULT 1,
  `inactive_reason` varchar(255) DEFAULT NULL,
  `inactivated_at` datetime DEFAULT NULL,
  `inactivated_by` int(11) DEFAULT NULL,
  PRIMARY KEY (`ID_NO`),
  KEY `curriculum_id` (`curriculum_id`),
  KEY `idx_si_active` (`is_active`),
  CONSTRAINT `student_information_ibfk_1` FOREIGN KEY (`curriculum_id`) REFERENCES `curriculum_version` (`curriculum_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    r"""CREATE TABLE IF NOT EXISTS `curriculum_equivalency` (
  `equiv_id` int(11) NOT NULL AUTO_INCREMENT,
  `from_curriculum_id` int(11) NOT NULL,
  `from_course_no` varchar(100) NOT NULL,
  `to_curriculum_id` int(11) NOT NULL,
  `to_course_no` varchar(100) NOT NULL,
  `remarks` varchar(255) DEFAULT NULL,
  PRIMARY KEY (`equiv_id`),
  UNIQUE KEY `uq_equiv` (`from_curriculum_id`,`from_course_no`,`to_curriculum_id`,`to_course_no`),
  KEY `idx_eq_to` (`to_curriculum_id`,`to_course_no`),
  CONSTRAINT `fk_eq_from` FOREIGN KEY (`from_curriculum_id`, `from_course_no`) REFERENCES `curriculum_regular` (`curriculum_id`, `COURSE_NO`),
  CONSTRAINT `fk_eq_to` FOREIGN KEY (`to_curriculum_id`, `to_course_no`) REFERENCES `curriculum_regular` (`curriculum_id`, `COURSE_NO`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    r"""CREATE TABLE IF NOT EXISTS `deans_list` (
  `deans_list_id` int(11) NOT NULL AUTO_INCREMENT,
  `school_year` varchar(9) NOT NULL,
  `semester` varchar(10) NOT NULL,
  `ID_NO` varchar(100) NOT NULL,
  `year_level` tinyint(4) DEFAULT NULL,
  `units_counted` int(11) NOT NULL,
  `gwa` decimal(4,2) NOT NULL,
  `worst_grade` decimal(4,2) DEFAULT NULL,
  `generated_at` datetime NOT NULL DEFAULT current_timestamp(),
  `generated_by` int(11) DEFAULT NULL,
  PRIMARY KEY (`deans_list_id`),
  UNIQUE KEY `uq_dl` (`school_year`,`semester`,`ID_NO`),
  KEY `idx_dl_student` (`ID_NO`),
  CONSTRAINT `fk_dl_student` FOREIGN KEY (`ID_NO`) REFERENCES `student_information` (`ID_NO`) ON DELETE CASCADE,
  CONSTRAINT `chk_dl_sem` CHECK (`semester` in ('1st','2nd','Summer','Annual'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    r"""CREATE TABLE IF NOT EXISTS `enrollment` (
  `enrollment_id` int(11) NOT NULL AUTO_INCREMENT,
  `ID_NO` varchar(100) NOT NULL,
  `SCHOOL_YEAR` varchar(20) NOT NULL,
  `ENROLLMENT_DATE` datetime DEFAULT current_timestamp(),
  `STATUS` enum('Not Enrolled','Enrolled','Stopped','Returnee','Dropped') DEFAULT 'Not Enrolled',
  PRIMARY KEY (`enrollment_id`),
  KEY `ID_NO` (`ID_NO`),
  CONSTRAINT `enrollment_ibfk_1` FOREIGN KEY (`ID_NO`) REFERENCES `student_information` (`ID_NO`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    r"""CREATE TABLE IF NOT EXISTS `first_year_first_semester` (
  `ID_NO` varchar(20) NOT NULL,
  `LAST_NAME` varchar(50) NOT NULL,
  `FIRST_NAME` varchar(50) NOT NULL,
  `MIDDLE_NAME` varchar(50) DEFAULT NULL,
  `SCHOOL_YEAR` varchar(20) NOT NULL,
  `COURSE_NO` varchar(20) NOT NULL,
  `GRADES` decimal(4,2) DEFAULT NULL,
  PRIMARY KEY (`ID_NO`,`COURSE_NO`,`SCHOOL_YEAR`),
  CONSTRAINT `first_year_first_semester_ibfk_1` FOREIGN KEY (`ID_NO`) REFERENCES `student_information` (`ID_NO`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    r"""CREATE TABLE IF NOT EXISTS `first_year_second_semester` (
  `ID_NO` varchar(20) NOT NULL,
  `LAST_NAME` varchar(50) NOT NULL,
  `FIRST_NAME` varchar(50) NOT NULL,
  `MIDDLE_NAME` varchar(50) DEFAULT NULL,
  `SCHOOL_YEAR` varchar(20) NOT NULL,
  `COURSE_NO` varchar(20) NOT NULL,
  `GRADES` decimal(4,2) DEFAULT NULL,
  PRIMARY KEY (`ID_NO`,`COURSE_NO`,`SCHOOL_YEAR`),
  CONSTRAINT `first_year_second_semester_ibfk_1` FOREIGN KEY (`ID_NO`) REFERENCES `student_information` (`ID_NO`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    r"""CREATE TABLE IF NOT EXISTS `fourth_year_first_semester` (
  `ID_NO` varchar(20) NOT NULL,
  `LAST_NAME` varchar(50) NOT NULL,
  `FIRST_NAME` varchar(50) NOT NULL,
  `MIDDLE_NAME` varchar(50) DEFAULT NULL,
  `SCHOOL_YEAR` varchar(20) NOT NULL,
  `COURSE_NO` varchar(20) NOT NULL,
  `GRADES` decimal(4,2) DEFAULT NULL,
  PRIMARY KEY (`ID_NO`,`COURSE_NO`,`SCHOOL_YEAR`),
  CONSTRAINT `fourth_year_first_semester_ibfk_1` FOREIGN KEY (`ID_NO`) REFERENCES `student_information` (`ID_NO`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    r"""CREATE TABLE IF NOT EXISTS `fourth_year_second_semester` (
  `ID_NO` varchar(20) NOT NULL,
  `LAST_NAME` varchar(50) NOT NULL,
  `FIRST_NAME` varchar(50) NOT NULL,
  `MIDDLE_NAME` varchar(50) DEFAULT NULL,
  `SCHOOL_YEAR` varchar(20) NOT NULL,
  `COURSE_NO` varchar(20) NOT NULL,
  `GRADES` decimal(4,2) DEFAULT NULL,
  PRIMARY KEY (`ID_NO`,`COURSE_NO`,`SCHOOL_YEAR`),
  CONSTRAINT `fourth_year_second_semester_ibfk_1` FOREIGN KEY (`ID_NO`) REFERENCES `student_information` (`ID_NO`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    r"""CREATE TABLE IF NOT EXISTS `grade_upload_rows` (
  `row_id` bigint(20) NOT NULL AUTO_INCREMENT,
  `upload_id` int(11) NOT NULL,
  `ID_NO` varchar(100) NOT NULL,
  `COURSE_NO` varchar(100) NOT NULL,
  `grade_raw` varchar(10) DEFAULT NULL,
  `row_status` enum('Pending','OK','Error','Skipped') NOT NULL DEFAULT 'Pending',
  `error_message` varchar(255) DEFAULT NULL,
  PRIMARY KEY (`row_id`),
  KEY `idx_gur_upload` (`upload_id`,`row_status`),
  CONSTRAINT `fk_gur_upload` FOREIGN KEY (`upload_id`) REFERENCES `grade_uploads` (`upload_id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    r"""CREATE TABLE IF NOT EXISTS `second_year_first_semester` (
  `ID_NO` varchar(20) NOT NULL,
  `LAST_NAME` varchar(50) NOT NULL,
  `FIRST_NAME` varchar(50) NOT NULL,
  `MIDDLE_NAME` varchar(50) DEFAULT NULL,
  `SCHOOL_YEAR` varchar(20) NOT NULL,
  `COURSE_NO` varchar(20) NOT NULL,
  `GRADES` decimal(4,2) DEFAULT NULL,
  PRIMARY KEY (`ID_NO`,`COURSE_NO`,`SCHOOL_YEAR`),
  CONSTRAINT `second_year_first_semester_ibfk_1` FOREIGN KEY (`ID_NO`) REFERENCES `student_information` (`ID_NO`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    r"""CREATE TABLE IF NOT EXISTS `second_year_second_semester` (
  `ID_NO` varchar(20) NOT NULL,
  `LAST_NAME` varchar(50) NOT NULL,
  `FIRST_NAME` varchar(50) NOT NULL,
  `MIDDLE_NAME` varchar(50) DEFAULT NULL,
  `SCHOOL_YEAR` varchar(20) NOT NULL,
  `COURSE_NO` varchar(20) NOT NULL,
  `GRADES` decimal(4,2) DEFAULT NULL,
  PRIMARY KEY (`ID_NO`,`COURSE_NO`,`SCHOOL_YEAR`),
  CONSTRAINT `second_year_second_semester_ibfk_1` FOREIGN KEY (`ID_NO`) REFERENCES `student_information` (`ID_NO`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    r"""CREATE TABLE IF NOT EXISTS `student_grades` (
  `grade_id` bigint(20) NOT NULL AUTO_INCREMENT,
  `ID_NO` varchar(100) NOT NULL,
  `curriculum_id` int(11) NOT NULL,
  `COURSE_NO` varchar(100) NOT NULL,
  `school_year` varchar(9) NOT NULL,
  `semester` varchar(10) NOT NULL,
  `grade` decimal(4,2) DEFAULT NULL,
  `grade_status` enum('Passed','Failed','INC','Dropped','Withdrawn','No Grade') NOT NULL DEFAULT 'No Grade',
  `remarks` varchar(255) DEFAULT NULL,
  `upload_id` int(11) DEFAULT NULL,
  `encoded_by` int(11) DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT current_timestamp(),
  `updated_at` datetime NOT NULL DEFAULT current_timestamp() ON UPDATE current_timestamp(),
  PRIMARY KEY (`grade_id`),
  UNIQUE KEY `uq_grade` (`ID_NO`,`COURSE_NO`,`school_year`,`semester`),
  KEY `idx_sg_term` (`school_year`,`semester`),
  KEY `idx_sg_course` (`curriculum_id`,`COURSE_NO`),
  KEY `idx_sg_status` (`grade_status`),
  KEY `idx_sg_upload` (`upload_id`),
  KEY `idx_sg_by` (`encoded_by`),
  CONSTRAINT `fk_sg_by` FOREIGN KEY (`encoded_by`) REFERENCES `admin_management` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_sg_course` FOREIGN KEY (`curriculum_id`, `COURSE_NO`) REFERENCES `curriculum_regular` (`curriculum_id`, `COURSE_NO`),
  CONSTRAINT `fk_sg_student` FOREIGN KEY (`ID_NO`) REFERENCES `student_information` (`ID_NO`) ON DELETE CASCADE,
  CONSTRAINT `fk_sg_term` FOREIGN KEY (`school_year`, `semester`) REFERENCES `academic_terms` (`school_year`, `semester`),
  CONSTRAINT `fk_sg_upload` FOREIGN KEY (`upload_id`) REFERENCES `grade_uploads` (`upload_id`) ON DELETE SET NULL,
  CONSTRAINT `chk_sg_grade` CHECK (`grade` is null or `grade` >= 1.00 and `grade` <= 5.00)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    r"""CREATE TABLE IF NOT EXISTS `student_status_log` (
  `log_id` int(11) NOT NULL AUTO_INCREMENT,
  `ID_NO` varchar(100) NOT NULL,
  `action` enum('Inactivated','Reactivated') NOT NULL,
  `reason` varchar(255) DEFAULT NULL,
  `changed_by` int(11) DEFAULT NULL,
  `changed_at` datetime NOT NULL DEFAULT current_timestamp(),
  PRIMARY KEY (`log_id`),
  KEY `idx_ssl_student` (`ID_NO`),
  CONSTRAINT `fk_ssl_student` FOREIGN KEY (`ID_NO`) REFERENCES `student_information` (`ID_NO`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    r"""CREATE TABLE IF NOT EXISTS `third_year_first_semester` (
  `ID_NO` varchar(20) NOT NULL,
  `LAST_NAME` varchar(50) NOT NULL,
  `FIRST_NAME` varchar(50) NOT NULL,
  `MIDDLE_NAME` varchar(50) DEFAULT NULL,
  `SCHOOL_YEAR` varchar(20) NOT NULL,
  `COURSE_NO` varchar(20) NOT NULL,
  `GRADES` decimal(4,2) DEFAULT NULL,
  PRIMARY KEY (`ID_NO`,`COURSE_NO`,`SCHOOL_YEAR`),
  CONSTRAINT `third_year_first_semester_ibfk_1` FOREIGN KEY (`ID_NO`) REFERENCES `student_information` (`ID_NO`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    r"""CREATE TABLE IF NOT EXISTS `third_year_second_semester` (
  `ID_NO` varchar(20) NOT NULL,
  `LAST_NAME` varchar(50) NOT NULL,
  `FIRST_NAME` varchar(50) NOT NULL,
  `MIDDLE_NAME` varchar(50) DEFAULT NULL,
  `SCHOOL_YEAR` varchar(20) NOT NULL,
  `COURSE_NO` varchar(20) NOT NULL,
  `GRADES` decimal(4,2) DEFAULT NULL,
  PRIMARY KEY (`ID_NO`,`COURSE_NO`,`SCHOOL_YEAR`),
  CONSTRAINT `third_year_second_semester_ibfk_1` FOREIGN KEY (`ID_NO`) REFERENCES `student_information` (`ID_NO`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    r"""CREATE TABLE IF NOT EXISTS `inc_records` (
  `inc_id` int(11) NOT NULL AUTO_INCREMENT,
  `grade_id` bigint(20) NOT NULL,
  `date_issued` date NOT NULL,
  `deadline` date NOT NULL,
  `reason` varchar(255) DEFAULT NULL,
  `instructor` varchar(150) DEFAULT NULL,
  `status` enum('Pending','Completed','Failed','Expired') NOT NULL DEFAULT 'Pending',
  `created_at` datetime NOT NULL DEFAULT current_timestamp(),
  PRIMARY KEY (`inc_id`),
  UNIQUE KEY `uq_inc_grade` (`grade_id`),
  KEY `idx_inc_status` (`status`,`deadline`),
  CONSTRAINT `fk_inc_grade` FOREIGN KEY (`grade_id`) REFERENCES `student_grades` (`grade_id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
    r"""CREATE TABLE IF NOT EXISTS `inc_completion_forms` (
  `form_id` int(11) NOT NULL AUTO_INCREMENT,
  `inc_id` int(11) NOT NULL,
  `form_no` varchar(50) DEFAULT NULL,
  `date_filed` date NOT NULL,
  `final_grade` decimal(4,2) DEFAULT NULL,
  `file_path` varchar(255) DEFAULT NULL,
  `approval_status` enum('Submitted','Approved','Rejected') NOT NULL DEFAULT 'Submitted',
  `approved_by` varchar(150) DEFAULT NULL,
  `date_approved` date DEFAULT NULL,
  `recorded_by` int(11) DEFAULT NULL,
  `remarks` varchar(255) DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT current_timestamp(),
  PRIMARY KEY (`form_id`),
  KEY `idx_icf_inc` (`inc_id`),
  KEY `idx_icf_by` (`recorded_by`),
  CONSTRAINT `fk_icf_by` FOREIGN KEY (`recorded_by`) REFERENCES `admin_management` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_icf_inc` FOREIGN KEY (`inc_id`) REFERENCES `inc_records` (`inc_id`) ON DELETE CASCADE,
  CONSTRAINT `chk_icf_grade` CHECK (`final_grade` is null or `final_grade` >= 1.00 and `final_grade` <= 5.00)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci""",
)


SCHEMA_OBJECTS = (
    r"""CREATE OR REPLACE VIEW v_student_grades AS
SELECT g.grade_id, g.ID_NO,
       CONCAT(s.LAST_NAME, ', ', s.FIRST_NAME, ' ', s.MIDDLE_NAME) AS student_name,
       g.school_year, g.semester,
       FLOOR(c.YEAR_LEVEL) AS curriculum_year,
       c.COURSE_NO, c.DESCRIPTIVE_TITLE, c.UNITS, c.counts_in_gwa,
       g.grade, g.grade_status, g.remarks, g.updated_at
FROM student_grades g
JOIN student_information s ON s.ID_NO = g.ID_NO
JOIN curriculum_regular c  ON c.curriculum_id = g.curriculum_id AND c.COURSE_NO = g.COURSE_NO""",
    r"""CREATE OR REPLACE VIEW v_student_term_summary AS
SELECT g.ID_NO, g.school_year, g.semester,
       COUNT(*) AS courses,
       SUM(IF(c.counts_in_gwa = 1 AND g.grade IS NOT NULL, c.UNITS, 0)) AS units_counted,
       SUM(IF(g.grade_status = 'Passed', c.UNITS, 0)) AS units_earned,
       ROUND(SUM(IF(c.counts_in_gwa = 1 AND g.grade IS NOT NULL, g.grade * c.UNITS, 0))
             / NULLIF(SUM(IF(c.counts_in_gwa = 1 AND g.grade IS NOT NULL, c.UNITS, 0)), 0), 2) AS gwa,
       MAX(g.grade) AS worst_grade,
       SUM(g.grade_status = 'INC') AS inc_count,
       SUM(g.grade_status = 'Failed') AS failed_count,
       SUM(g.grade_status IN ('Dropped','Withdrawn')) AS dropped_count
FROM student_grades g
JOIN curriculum_regular c ON c.curriculum_id = g.curriculum_id AND c.COURSE_NO = g.COURSE_NO
GROUP BY g.ID_NO, g.school_year, g.semester""",
    r"""CREATE OR REPLACE VIEW v_student_year_summary AS
SELECT g.ID_NO, g.school_year,
       COUNT(*) AS courses,
       SUM(IF(c.counts_in_gwa = 1 AND g.grade IS NOT NULL, c.UNITS, 0)) AS units_counted,
       SUM(IF(g.grade_status = 'Passed', c.UNITS, 0)) AS units_earned,
       ROUND(SUM(IF(c.counts_in_gwa = 1 AND g.grade IS NOT NULL, g.grade * c.UNITS, 0))
             / NULLIF(SUM(IF(c.counts_in_gwa = 1 AND g.grade IS NOT NULL, c.UNITS, 0)), 0), 2) AS gwa,
       MAX(g.grade) AS worst_grade,
       SUM(g.grade_status = 'INC') AS inc_count,
       SUM(g.grade_status = 'Failed') AS failed_count,
       EXISTS (SELECT 1 FROM deans_list d
                WHERE d.ID_NO = g.ID_NO AND d.school_year = g.school_year
                  AND d.semester = 'Annual') AS is_deans_lister
FROM student_grades g
JOIN curriculum_regular c ON c.curriculum_id = g.curriculum_id AND c.COURSE_NO = g.COURSE_NO
GROUP BY g.ID_NO, g.school_year""",
    r"""CREATE OR REPLACE VIEW v_student_appraisal AS
SELECT s.ID_NO, s.curriculum_id,
       c.COURSE_NO, c.DESCRIPTIVE_TITLE, c.YEAR_LEVEL, c.UNITS, c.PREREQUISITE, c.counts_in_gwa,
       COALESCE(g.school_year, ac.taken_school_year) AS school_year,
       COALESCE(g.semester, ac.taken_semester)       AS semester,
       IF(g.grade_id IS NULL AND ac.course_no IS NOT NULL, ac.grades, g.grade) AS grade,
       CASE WHEN g.grade_id IS NOT NULL THEN g.grade_status
            WHEN ac.course_no IS NOT NULL THEN 'Passed'
            ELSE 'Not Yet Taken' END AS appraisal_status,
       ac.credited_from_course_no
FROM student_information s
JOIN curriculum_regular c ON c.curriculum_id = s.curriculum_id AND c.is_active = 1
LEFT JOIN student_grades g
       ON g.grade_id = (SELECT g2.grade_id FROM student_grades g2
                         WHERE g2.ID_NO = s.ID_NO
                           AND g2.curriculum_id = c.curriculum_id
                           AND g2.COURSE_NO = c.COURSE_NO
                         ORDER BY g2.school_year DESC, FIELD(g2.semester,'1st','2nd','Summer') DESC
                         LIMIT 1)
LEFT JOIN appraised_curriculum ac
       ON ac.id_no = s.ID_NO AND ac.to_curriculum_id = c.curriculum_id
      AND ac.course_no = c.COURSE_NO AND ac.grade_status = 'Credited'
      AND ac.appraised_id = (SELECT ac2.appraised_id FROM appraised_curriculum ac2
                              WHERE ac2.id_no = s.ID_NO AND ac2.to_curriculum_id = c.curriculum_id
                                AND ac2.course_no = c.COURSE_NO
                              ORDER BY ac2.appraised_at DESC LIMIT 1)""",
    r"""CREATE OR REPLACE VIEW v_appraised_curriculum AS
SELECT ac.appraised_id, ac.id_no,
       CONCAT(ac.last_name, ', ', ac.first_name, ' ', ac.middle_name) AS student_name,
       fv.name AS from_curriculum, tv.name AS to_curriculum,
       ac.course_no, ac.descriptive_title, ac.year_level, ac.units, ac.prerequisite,
       ac.grades, ac.grade_status, ac.credited_from_course_no,
       ac.taken_school_year, ac.taken_semester, ac.appraised_at
FROM appraised_curriculum ac
LEFT JOIN curriculum_version fv ON fv.curriculum_id = ac.from_curriculum_id
LEFT JOIN curriculum_version tv ON tv.curriculum_id = ac.to_curriculum_id""",
    r"""CREATE OR REPLACE VIEW v_inc_status AS
SELECT r.inc_id, g.grade_id, g.ID_NO,
       CONCAT(s.LAST_NAME, ', ', s.FIRST_NAME, ' ', s.MIDDLE_NAME) AS student_name,
       g.COURSE_NO, c.DESCRIPTIVE_TITLE, g.school_year, g.semester,
       r.date_issued, r.deadline, r.status, r.instructor,
       DATEDIFF(r.deadline, CURDATE()) AS days_left,
       (r.status = 'Pending' AND r.deadline < CURDATE()) AS is_overdue,
       (SELECT COUNT(*) FROM inc_completion_forms f WHERE f.inc_id = r.inc_id) AS forms_filed
FROM inc_records r
JOIN student_grades g      ON g.grade_id = r.grade_id
JOIN student_information s ON s.ID_NO = g.ID_NO
JOIN curriculum_regular c  ON c.curriculum_id = g.curriculum_id AND c.COURSE_NO = g.COURSE_NO""",
    r"""CREATE OR REPLACE VIEW v_deans_list AS
SELECT d.school_year, d.semester, d.ID_NO,
       CONCAT(s.LAST_NAME, ', ', s.FIRST_NAME, ' ', s.MIDDLE_NAME) AS student_name,
       d.year_level, d.units_counted, d.gwa, d.worst_grade, d.generated_at
FROM deans_list d
JOIN student_information s ON s.ID_NO = d.ID_NO""",
    r"""CREATE OR REPLACE PROCEDURE sp_add_school_year(IN p_school_year VARCHAR(9))
BEGIN
  INSERT IGNORE INTO academic_terms (school_year, semester)
  VALUES (p_school_year, '1st'), (p_school_year, '2nd'), (p_school_year, 'Summer');
END""",
    r"""CREATE OR REPLACE TRIGGER trg_grades_bi BEFORE INSERT ON student_grades FOR EACH ROW
BEGIN
  IF NEW.grade IS NOT NULL AND NEW.grade_status IN ('Passed','Failed','No Grade') THEN
    SET NEW.grade_status = IF(NEW.grade <= 3.00, 'Passed', 'Failed');
  END IF;
  IF NEW.grade_status IN ('INC','Dropped','Withdrawn') THEN
    SET NEW.grade = NULL;
  END IF;
END""",
    r"""CREATE OR REPLACE TRIGGER trg_grades_bu BEFORE UPDATE ON student_grades FOR EACH ROW
BEGIN
  IF NEW.grade IS NOT NULL AND NEW.grade_status IN ('Passed','Failed','No Grade') THEN
    SET NEW.grade_status = IF(NEW.grade <= 3.00, 'Passed', 'Failed');
  END IF;
  IF NEW.grade_status IN ('INC','Dropped','Withdrawn') THEN
    SET NEW.grade = NULL;
  END IF;
END""",
    r"""CREATE OR REPLACE TRIGGER trg_grades_ai AFTER INSERT ON student_grades FOR EACH ROW
BEGIN
  IF NEW.grade_status = 'INC' THEN
    INSERT IGNORE INTO inc_records (grade_id, date_issued, deadline)
    VALUES (NEW.grade_id, CURDATE(), DATE_ADD(CURDATE(), INTERVAL 1 YEAR));
  END IF;
END""",
    r"""CREATE OR REPLACE TRIGGER trg_grades_au AFTER UPDATE ON student_grades FOR EACH ROW
BEGIN
  IF NEW.grade_status = 'INC' AND OLD.grade_status <> 'INC' THEN
    INSERT IGNORE INTO inc_records (grade_id, date_issued, deadline)
    VALUES (NEW.grade_id, CURDATE(), DATE_ADD(CURDATE(), INTERVAL 1 YEAR));
  END IF;
  IF OLD.grade_status = 'INC' AND NEW.grade_status IN ('Passed','Failed') THEN
    UPDATE inc_records
       SET status = IF(NEW.grade_status = 'Passed', 'Completed', 'Failed')
     WHERE grade_id = NEW.grade_id AND status = 'Pending';
  END IF;
END""",
    r"""CREATE OR REPLACE PROCEDURE sp_register_student(
  IN p_id_no VARCHAR(100), IN p_last VARCHAR(100), IN p_first VARCHAR(100), IN p_middle VARCHAR(100),
  IN p_year_level VARCHAR(100), IN p_birthday DATE, IN p_sex CHAR(25),
  IN p_guardian VARCHAR(150), IN p_phone VARCHAR(10), IN p_email VARCHAR(100),
  IN p_shs VARCHAR(100), IN p_address VARCHAR(100), IN p_enrolled_year VARCHAR(15),
  IN p_curriculum_id INT, IN p_student_type VARCHAR(20), IN p_school_year VARCHAR(20),
  IN p_password_hash VARCHAR(255), IN p_registered_by INT)
BEGIN
  DECLARE v_cur INT;
  DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;

  IF EXISTS (SELECT 1 FROM student_information WHERE ID_NO = p_id_no) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Student ID already exists';
  END IF;

  SET v_cur = p_curriculum_id;
  IF v_cur IS NULL THEN
    SELECT curriculum_id INTO v_cur FROM curriculum_version
     WHERE is_active = 1 ORDER BY effective_sy DESC, curriculum_id DESC LIMIT 1;
  END IF;

  START TRANSACTION;
  INSERT INTO student_information
    (ID_NO, curriculum_id, LAST_NAME, FIRST_NAME, MIDDLE_NAME, YR, AGE, BIRTHDAY, SEX,
     PARENT_GUARDIAN, PHONE_NUMBER, EMAIL_ADDRESS, SHS, ADDRESS, ENROLLED_YEAR,
     student_type, registered_by)
  VALUES
    (p_id_no, v_cur, p_last, p_first, p_middle, p_year_level,
     IFNULL(CAST(TIMESTAMPDIFF(YEAR, p_birthday, CURDATE()) AS CHAR), ''), p_birthday, p_sex,
     p_guardian, p_phone, p_email, p_shs, p_address, p_enrolled_year,
     IFNULL(p_student_type, 'New'), p_registered_by);

  IF p_school_year IS NOT NULL THEN
    INSERT INTO enrollment (ID_NO, SCHOOL_YEAR, STATUS) VALUES (p_id_no, p_school_year, 'Enrolled');
  END IF;

  IF p_password_hash IS NOT NULL THEN
    INSERT INTO studgrade_pass (ID_NO, LAST_NAME, MIDDLE_NAME, FIRST_NAME, PASSWORD, password_hash)
    VALUES (p_id_no, p_last, p_middle, p_first, NULL, p_password_hash);
  END IF;
  COMMIT;
END""",
    r"""CREATE OR REPLACE PROCEDURE sp_set_student_active(
  IN p_id_no VARCHAR(100), IN p_active TINYINT, IN p_reason VARCHAR(255), IN p_by INT)
BEGIN
  DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;
  IF NOT EXISTS (SELECT 1 FROM student_information WHERE ID_NO = p_id_no) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Student not found';
  END IF;

  START TRANSACTION;
  UPDATE student_information
     SET is_active       = p_active,
         inactive_reason = IF(p_active = 1, NULL, p_reason),
         inactivated_at  = IF(p_active = 1, NULL, NOW()),
         inactivated_by  = IF(p_active = 1, NULL, p_by)
   WHERE ID_NO = p_id_no;

  UPDATE studgrade_pass
     SET is_active      = p_active,
         deactivated_at = IF(p_active = 1, NULL, NOW())
   WHERE ID_NO = p_id_no;

  INSERT INTO student_status_log (ID_NO, action, reason, changed_by)
  VALUES (p_id_no, IF(p_active = 1, 'Reactivated', 'Inactivated'), p_reason, p_by);
  COMMIT;
END""",
    r"""CREATE OR REPLACE PROCEDURE sp_add_curriculum(
  IN p_name VARCHAR(100), IN p_effective_sy VARCHAR(9), IN p_copy_from_id INT,
  IN p_description VARCHAR(255), IN p_created_by INT)
BEGIN
  DECLARE v_new INT;
  DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;

  START TRANSACTION;
  INSERT INTO curriculum_version (name, effective_sy, is_active, description, created_by)
  VALUES (p_name, p_effective_sy, 1, p_description, p_created_by);
  SET v_new = LAST_INSERT_ID();

  IF p_copy_from_id IS NOT NULL THEN
    INSERT INTO curriculum_regular
      (COURSE_NO, DESCRIPTIVE_TITLE, YEAR_LEVEL, UNITS, LEC, LAB, PREREQUISITE, GRADES,
       SY_REVISION, curriculum_id, counts_in_gwa, is_active)
    SELECT COURSE_NO, DESCRIPTIVE_TITLE, YEAR_LEVEL, UNITS, LEC, LAB, PREREQUISITE, 0,
           p_effective_sy, v_new, counts_in_gwa, is_active
      FROM curriculum_regular WHERE curriculum_id = p_copy_from_id;
  END IF;
  COMMIT;
  SELECT v_new AS curriculum_id;
END""",
    r"""CREATE OR REPLACE PROCEDURE sp_process_grade_upload(IN p_upload_id INT)
BEGIN
  DECLARE v_sy VARCHAR(9);
  DECLARE v_sem VARCHAR(10);
  DECLARE v_by INT;
  DECLARE v_open TINYINT;

  SELECT u.school_year, u.semester, u.uploaded_by, t.grades_open
    INTO v_sy, v_sem, v_by, v_open
    FROM grade_uploads u
    JOIN academic_terms t ON t.school_year = u.school_year AND t.semester = u.semester
   WHERE u.upload_id = p_upload_id;

  IF v_sy IS NULL THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Upload not found';
  END IF;
  IF v_open = 0 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Grade uploads are closed for this term';
  END IF;

  -- normalise
  UPDATE grade_upload_rows
     SET grade_raw = UPPER(TRIM(grade_raw)), ID_NO = TRIM(ID_NO), COURSE_NO = TRIM(COURSE_NO)
   WHERE upload_id = p_upload_id AND row_status = 'Pending';

  -- blank cells = nothing to record
  UPDATE grade_upload_rows SET row_status = 'Skipped'
   WHERE upload_id = p_upload_id AND row_status = 'Pending'
     AND (grade_raw IS NULL OR grade_raw = '');

  -- validation
  UPDATE grade_upload_rows r
    LEFT JOIN student_information s ON s.ID_NO = r.ID_NO
     SET r.row_status = 'Error', r.error_message = 'Student ID not found'
   WHERE r.upload_id = p_upload_id AND r.row_status = 'Pending' AND s.ID_NO IS NULL;

  UPDATE grade_upload_rows r
    JOIN student_information s ON s.ID_NO = r.ID_NO
     SET r.row_status = 'Error', r.error_message = 'Student account is inactive'
   WHERE r.upload_id = p_upload_id AND r.row_status = 'Pending' AND s.is_active = 0;

  UPDATE grade_upload_rows r
    JOIN student_information s ON s.ID_NO = r.ID_NO
     SET r.row_status = 'Error', r.error_message = 'Student has no curriculum assigned'
   WHERE r.upload_id = p_upload_id AND r.row_status = 'Pending' AND s.curriculum_id IS NULL;

  UPDATE grade_upload_rows r
    JOIN student_information s ON s.ID_NO = r.ID_NO
    LEFT JOIN curriculum_regular c ON c.curriculum_id = s.curriculum_id AND c.COURSE_NO = r.COURSE_NO
     SET r.row_status = 'Error', r.error_message = 'Course not in the student''s curriculum'
   WHERE r.upload_id = p_upload_id AND r.row_status = 'Pending' AND c.COURSE_NO IS NULL;

  UPDATE grade_upload_rows
     SET row_status = 'Error', error_message = 'Invalid grade (use 1.00-5.00, INC, DRP or W)'
   WHERE upload_id = p_upload_id AND row_status = 'Pending'
     AND grade_raw NOT IN ('INC','DRP','W')
     AND (grade_raw NOT REGEXP '^[1-5](\\.[0-9]{1,2})?$' OR CAST(grade_raw AS DECIMAL(4,2)) > 5.00);

  -- load (re-uploading the same term updates the existing grade)
  INSERT INTO student_grades
    (ID_NO, curriculum_id, COURSE_NO, school_year, semester, grade, grade_status, upload_id, encoded_by)
  SELECT r.ID_NO, s.curriculum_id, r.COURSE_NO, v_sy, v_sem,
         IF(r.grade_raw IN ('INC','DRP','W'), NULL, CAST(r.grade_raw AS DECIMAL(4,2))),
         CASE r.grade_raw WHEN 'INC' THEN 'INC' WHEN 'DRP' THEN 'Dropped' WHEN 'W' THEN 'Withdrawn' ELSE 'No Grade' END,
         p_upload_id, v_by
    FROM grade_upload_rows r
    JOIN student_information s ON s.ID_NO = r.ID_NO
   WHERE r.upload_id = p_upload_id AND r.row_status = 'Pending'
  ON DUPLICATE KEY UPDATE
         grade = VALUES(grade), grade_status = VALUES(grade_status),
         upload_id = VALUES(upload_id), encoded_by = VALUES(encoded_by);

  UPDATE grade_upload_rows SET row_status = 'OK'
   WHERE upload_id = p_upload_id AND row_status = 'Pending';

  UPDATE grade_uploads
     SET rows_total  = (SELECT COUNT(*) FROM grade_upload_rows WHERE upload_id = p_upload_id),
         rows_ok     = (SELECT COUNT(*) FROM grade_upload_rows WHERE upload_id = p_upload_id AND row_status = 'OK'),
         rows_failed = (SELECT COUNT(*) FROM grade_upload_rows WHERE upload_id = p_upload_id AND row_status = 'Error'),
         status      = 'Processed'
   WHERE upload_id = p_upload_id;

  SELECT rows_total, rows_ok, rows_failed FROM grade_uploads WHERE upload_id = p_upload_id;
END""",
    r"""CREATE OR REPLACE PROCEDURE sp_file_inc_completion(
  IN p_inc_id INT, IN p_form_no VARCHAR(50), IN p_date_filed DATE,
  IN p_file_path VARCHAR(255), IN p_recorded_by INT)
BEGIN
  DECLARE v_status VARCHAR(20);
  SELECT status INTO v_status FROM inc_records WHERE inc_id = p_inc_id;
  IF v_status IS NULL THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'INC record not found';
  END IF;
  IF v_status <> 'Pending' THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'This INC is already closed';
  END IF;

  INSERT INTO inc_completion_forms (inc_id, form_no, date_filed, file_path, recorded_by)
  VALUES (p_inc_id, p_form_no, IFNULL(p_date_filed, CURDATE()), p_file_path, p_recorded_by);
  SELECT LAST_INSERT_ID() AS form_id;
END""",
    r"""CREATE OR REPLACE PROCEDURE sp_approve_inc_completion(
  IN p_form_id INT, IN p_final_grade DECIMAL(4,2), IN p_approver VARCHAR(150), IN p_remarks VARCHAR(255))
BEGIN
  DECLARE v_grade_id BIGINT;
  DECLARE v_status VARCHAR(20);
  DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;

  SELECT r.grade_id, f.approval_status INTO v_grade_id, v_status
    FROM inc_completion_forms f JOIN inc_records r ON r.inc_id = f.inc_id
   WHERE f.form_id = p_form_id;

  IF v_grade_id IS NULL THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Completion form not found';
  END IF;
  IF v_status = 'Approved' THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Form already approved';
  END IF;
  IF p_final_grade IS NULL OR p_final_grade < 1.00 OR p_final_grade > 5.00 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Final grade must be between 1.00 and 5.00';
  END IF;

  START TRANSACTION;
  UPDATE inc_completion_forms
     SET approval_status = 'Approved', final_grade = p_final_grade, approved_by = p_approver,
         date_approved = CURDATE(), remarks = IFNULL(p_remarks, remarks)
   WHERE form_id = p_form_id;

  -- trigger sets Passed/Failed and closes the INC record
  UPDATE student_grades SET grade = p_final_grade, grade_status = 'No Grade'
   WHERE grade_id = v_grade_id;
  COMMIT;
END""",
    r"""CREATE OR REPLACE PROCEDURE sp_reject_inc_completion(IN p_form_id INT, IN p_remarks VARCHAR(255))
BEGIN
  UPDATE inc_completion_forms
     SET approval_status = 'Rejected', remarks = p_remarks
   WHERE form_id = p_form_id AND approval_status = 'Submitted';
  SELECT ROW_COUNT() AS rows_updated;
END""",
    r"""CREATE OR REPLACE PROCEDURE sp_appraise_student_curriculum(
  IN p_id_no VARCHAR(100), IN p_to_curriculum_id INT,
  IN p_school_year VARCHAR(9), IN p_semester VARCHAR(10),
  IN p_by INT, IN p_remarks VARCHAR(255))
BEGIN
  DECLARE v_from INT DEFAULT NULL;
  DECLARE v_aid VARCHAR(20);
  DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;

  IF p_semester NOT IN ('1st','2nd','Summer') THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Semester must be 1st, 2nd or Summer';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM student_information WHERE ID_NO = p_id_no) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Student not found';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM curriculum_version WHERE curriculum_id = p_to_curriculum_id) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'New curriculum not found';
  END IF;

  SET v_aid = CONCAT(SUBSTRING(p_school_year, 1, 4), '-', p_semester, ' Semester');

  -- re-run of the same appraisal keeps its original "from" curriculum
  SELECT from_curriculum_id INTO v_from FROM appraised_curriculum
   WHERE appraised_id = v_aid AND id_no = p_id_no AND to_curriculum_id = p_to_curriculum_id
     AND from_curriculum_id IS NOT NULL
   LIMIT 1;
  IF v_from IS NULL THEN
    SELECT curriculum_id INTO v_from FROM student_information WHERE ID_NO = p_id_no;
  END IF;
  IF v_from IS NULL THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Student has no current curriculum';
  END IF;
  IF v_from = p_to_curriculum_id THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Student is already on this curriculum';
  END IF;

  START TRANSACTION;
  DELETE FROM appraised_curriculum WHERE appraised_id = v_aid AND id_no = p_id_no;

  INSERT INTO appraised_curriculum
    (appraised_id, id_no, last_name, first_name, middle_name, year, sex, age, email_address,
     course_no, descriptive_title, year_level, units, lec, lab, prerequisite, grades, school_year,
     from_curriculum_id, to_curriculum_id, credited_from_course_no, taken_school_year, taken_semester,
     grade_status, appraised_by, remarks)
  SELECT v_aid, s.ID_NO, s.LAST_NAME, s.FIRST_NAME, s.MIDDLE_NAME,
         CAST(s.YR AS UNSIGNED), s.SEX, CAST(s.AGE AS UNSIGNED), s.EMAIL_ADDRESS,
         c.COURSE_NO, c.DESCRIPTIVE_TITLE, c.YEAR_LEVEL, c.UNITS, c.LEC, c.LAB, c.PREREQUISITE,
         IFNULL(cr.grade, 0.00), p_school_year,
         v_from, p_to_curriculum_id, cr.from_course_no, cr.taken_sy, cr.taken_sem,
         IF(cr.from_course_no IS NULL, 'Not Yet Taken', 'Credited'), p_by, p_remarks
    FROM student_information s
    JOIN curriculum_regular c ON c.curriculum_id = p_to_curriculum_id AND c.is_active = 1
    LEFT JOIN (
      SELECT x.to_course_no, x.from_course_no, x.taken_sy, x.taken_sem, x.grade
        FROM (
          SELECT m.to_course_no, g.COURSE_NO AS from_course_no,
                 g.school_year AS taken_sy, g.semester AS taken_sem, g.grade,
                 ROW_NUMBER() OVER (PARTITION BY m.to_course_no ORDER BY g.grade ASC, g.school_year DESC) AS rn
            FROM (
              SELECT e.from_course_no, e.to_course_no FROM curriculum_equivalency e
               WHERE e.from_curriculum_id = v_from AND e.to_curriculum_id = p_to_curriculum_id
              UNION
              SELECT o.COURSE_NO, n.COURSE_NO FROM curriculum_regular o
                JOIN curriculum_regular n ON n.COURSE_NO = o.COURSE_NO
               WHERE o.curriculum_id = v_from AND n.curriculum_id = p_to_curriculum_id
            ) m
            JOIN student_grades g ON g.ID_NO = p_id_no AND g.curriculum_id = v_from
                                 AND g.COURSE_NO = m.from_course_no AND g.grade_status = 'Passed'
        ) x
       WHERE x.rn = 1
    ) cr ON cr.to_course_no = c.COURSE_NO
   WHERE s.ID_NO = p_id_no;

  UPDATE student_information SET curriculum_id = p_to_curriculum_id WHERE ID_NO = p_id_no;
  COMMIT;

  SELECT SUM(grade_status = 'Credited') AS courses_credited,
         SUM(grade_status <> 'Credited') AS courses_remaining,
         SUM(IF(grade_status = 'Credited', units, 0)) AS units_credited,
         SUM(IF(grade_status <> 'Credited', units, 0)) AS units_remaining
    FROM appraised_curriculum WHERE appraised_id = v_aid AND id_no = p_id_no;
END""",
    r"""CREATE OR REPLACE PROCEDURE sp_generate_deans_list(IN p_school_year VARCHAR(9), IN p_semester VARCHAR(10), IN p_by INT)
BEGIN
  DECLARE v_max_gwa DECIMAL(3,2);
  DECLARE v_max_grade DECIMAL(3,2);
  DECLARE v_min_units INT;

  IF p_semester NOT IN ('1st','2nd','Summer','Annual') THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Semester must be 1st, 2nd, Summer or Annual';
  END IF;

  SELECT max_gwa, max_single_grade, IF(p_semester = 'Annual', min_units_annual, min_units_semester)
    INTO v_max_gwa, v_max_grade, v_min_units
    FROM deans_list_criteria
   WHERE school_year IN (p_school_year, 'DEFAULT')
   ORDER BY (school_year = 'DEFAULT') ASC LIMIT 1;

  IF v_max_gwa IS NULL THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'No Dean''s list criteria found';
  END IF;

  DELETE FROM deans_list WHERE school_year = p_school_year AND semester = p_semester;

  INSERT INTO deans_list (school_year, semester, ID_NO, year_level, units_counted, gwa, worst_grade, generated_by)
  SELECT p_school_year, p_semester, x.ID_NO, x.year_level, x.units_counted, x.gwa, x.worst_grade, p_by
    FROM (
      SELECT g.ID_NO,
             MAX(FLOOR(c.YEAR_LEVEL)) AS year_level,
             SUM(IF(c.counts_in_gwa = 1, c.UNITS, 0)) AS units_counted,
             ROUND(SUM(IF(c.counts_in_gwa = 1, g.grade * c.UNITS, 0))
                   / NULLIF(SUM(IF(c.counts_in_gwa = 1, c.UNITS, 0)), 0), 2) AS gwa,
             MAX(g.grade) AS worst_grade,
             SUM(g.grade_status <> 'Passed') AS not_passed
        FROM student_grades g
        JOIN curriculum_regular c  ON c.curriculum_id = g.curriculum_id AND c.COURSE_NO = g.COURSE_NO
        JOIN student_information s ON s.ID_NO = g.ID_NO AND s.is_active = 1
       WHERE g.school_year = p_school_year
         AND (p_semester = 'Annual' OR g.semester = p_semester)
       GROUP BY g.ID_NO
    ) x
   WHERE x.not_passed = 0
     AND x.gwa IS NOT NULL
     AND x.gwa <= v_max_gwa
     AND x.worst_grade <= v_max_grade
     AND x.units_counted >= v_min_units;

  SELECT ROW_COUNT() AS deans_listers;
END""",
)
