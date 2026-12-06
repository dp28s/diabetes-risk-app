-- Diabetes Risk Prediction - MySQL 8 schema (Phase 1)
CREATE DATABASE IF NOT EXISTS diabetes_risk CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE diabetes_risk;

CREATE TABLE users (
  id INT AUTO_INCREMENT PRIMARY KEY,
  email VARCHAR(255) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  full_name VARCHAR(150) NOT NULL,
  role ENUM('patient','doctor','admin') NOT NULL,
  status ENUM('pending','active','deactivated','suspended') NOT NULL DEFAULT 'pending',
  preferred_language VARCHAR(5) NOT NULL DEFAULT 'en',
  failed_logins INT NOT NULL DEFAULT 0,
  last_login_at DATETIME NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX idx_users_role_status (role, status)
) ENGINE=InnoDB;

CREATE TABLE patient_profiles (
  user_id INT PRIMARY KEY,
  date_of_birth DATE NULL,
  sex ENUM('female','male','other') NULL,
  phone VARCHAR(20) NULL,
  height_cm DECIMAL(5,1) NULL,
  family_history_diabetes TINYINT(1) NOT NULL DEFAULT 0,
  medical_history TEXT NULL,
  medications TEXT NULL,
  food_preferences TEXT NULL,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE doctor_profiles (
  user_id INT PRIMARY KEY,
  specialization VARCHAR(100) NULL,
  license_number VARCHAR(50) NULL,
  phone VARCHAR(20) NULL,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- One ACTIVE doctor per patient (history kept via ended_at).
CREATE TABLE assignments (
  id INT AUTO_INCREMENT PRIMARY KEY,
  patient_id INT NOT NULL,
  doctor_id INT NOT NULL,
  assigned_by INT NOT NULL,
  assigned_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  ended_at DATETIME NULL,
  active_patient_key INT GENERATED ALWAYS AS (IF(ended_at IS NULL, patient_id, NULL)) STORED,
  UNIQUE KEY uq_one_active_doctor (active_patient_key),
  INDEX idx_assign_doctor (doctor_id, ended_at),
  FOREIGN KEY (patient_id) REFERENCES users(id) ON DELETE CASCADE,
  FOREIGN KEY (doctor_id) REFERENCES users(id) ON DELETE CASCADE,
  FOREIGN KEY (assigned_by) REFERENCES users(id)
) ENGINE=InnoDB;

CREATE TABLE health_measurements (
  id INT AUTO_INCREMENT PRIMARY KEY,
  patient_id INT NOT NULL,
  pregnancies TINYINT UNSIGNED NULL,
  glucose DECIMAL(5,1) NULL,
  blood_pressure DECIMAL(5,1) NULL COMMENT 'diastolic mmHg',
  skin_thickness DECIMAL(4,1) NULL,
  insulin DECIMAL(6,1) NULL,
  bmi DECIMAL(4,1) NULL,
  diabetes_pedigree DECIMAL(4,3) NULL,
  age TINYINT UNSIGNED NULL,
  weight_kg DECIMAL(5,1) NULL,
  recorded_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_meas_patient (patient_id, recorded_at),
  FOREIGN KEY (patient_id) REFERENCES users(id) ON DELETE CASCADE,
  CHECK (glucose IS NULL OR glucose BETWEEN 40 AND 400),
  CHECK (bmi IS NULL OR bmi BETWEEN 10 AND 70)
) ENGINE=InnoDB;

CREATE TABLE food_activity_logs (
  id INT AUTO_INCREMENT PRIMARY KEY,
  patient_id INT NOT NULL,
  log_date DATE NOT NULL,
  meal_details TEXT NULL,
  walking_steps INT UNSIGNED NULL,
  exercise_minutes SMALLINT UNSIGNED NULL,
  sleep_hours DECIMAL(3,1) NULL,
  notes TEXT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_log_patient (patient_id, log_date),
  FOREIGN KEY (patient_id) REFERENCES users(id) ON DELETE CASCADE,
  CHECK (sleep_hours IS NULL OR sleep_hours BETWEEN 0 AND 24)
) ENGINE=InnoDB;

CREATE TABLE model_versions (
  id INT AUTO_INCREMENT PRIMARY KEY,
  version_label VARCHAR(50) NOT NULL UNIQUE,
  algorithm VARCHAR(50) NOT NULL,
  file_path VARCHAR(255) NOT NULL,
  metrics_json JSON NULL,
  is_active TINYINT(1) NOT NULL DEFAULT 0,
  created_by INT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE predictions (
  id INT AUTO_INCREMENT PRIMARY KEY,
  patient_id INT NOT NULL,
  measurement_id INT NOT NULL,
  model_version_id INT NOT NULL,
  probability DECIMAL(5,4) NOT NULL,
  risk_level ENUM('low','moderate','high') NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_pred_patient (patient_id, created_at),
  FOREIGN KEY (patient_id) REFERENCES users(id) ON DELETE CASCADE,
  FOREIGN KEY (measurement_id) REFERENCES health_measurements(id) ON DELETE CASCADE,
  FOREIGN KEY (model_version_id) REFERENCES model_versions(id)
) ENGINE=InnoDB;

CREATE TABLE diet_plans (
  id INT AUTO_INCREMENT PRIMARY KEY,
  patient_id INT NOT NULL,
  doctor_id INT NOT NULL,
  title VARCHAR(150) NOT NULL,
  meal_suggestions TEXT NOT NULL,
  precautions TEXT NULL,
  lifestyle_recommendations TEXT NULL,
  version INT NOT NULL DEFAULT 1,
  status ENUM('draft','active','archived') NOT NULL DEFAULT 'active',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX idx_plan_patient (patient_id, status),
  FOREIGN KEY (patient_id) REFERENCES users(id) ON DELETE CASCADE,
  FOREIGN KEY (doctor_id) REFERENCES users(id)
) ENGINE=InnoDB;

CREATE TABLE appointments (
  id INT AUTO_INCREMENT PRIMARY KEY,
  patient_id INT NOT NULL,
  doctor_id INT NOT NULL,
  scheduled_at DATETIME NOT NULL,
  reason VARCHAR(255) NOT NULL,
  status ENUM('upcoming','completed','cancelled') NOT NULL DEFAULT 'upcoming',
  followup_instructions TEXT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX idx_appt_doctor (doctor_id, scheduled_at),
  INDEX idx_appt_patient (patient_id, scheduled_at),
  FOREIGN KEY (patient_id) REFERENCES users(id) ON DELETE CASCADE,
  FOREIGN KEY (doctor_id) REFERENCES users(id)
) ENGINE=InnoDB;

CREATE TABLE followup_notes (
  id INT AUTO_INCREMENT PRIMARY KEY,
  patient_id INT NOT NULL,
  doctor_id INT NOT NULL,
  appointment_id INT NULL,
  note_type ENUM('observation','progress','followup','care_plan') NOT NULL DEFAULT 'observation',
  note TEXT NOT NULL,
  visible_to_patient TINYINT(1) NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_note_patient (patient_id, created_at),
  FOREIGN KEY (patient_id) REFERENCES users(id) ON DELETE CASCADE,
  FOREIGN KEY (doctor_id) REFERENCES users(id),
  FOREIGN KEY (appointment_id) REFERENCES appointments(id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE review_reports (
  id INT AUTO_INCREMENT PRIMARY KEY,
  appointment_id INT NOT NULL UNIQUE,
  patient_id INT NOT NULL,
  doctor_id INT NOT NULL,
  public_id VARCHAR(32) NOT NULL UNIQUE COMMENT 'unguessable id in QR URL; not a credential (login still required)',
  snapshot_json JSON NOT NULL COMMENT 'point-in-time copy of the review content',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_report_patient (patient_id, created_at),
  FOREIGN KEY (appointment_id) REFERENCES appointments(id) ON DELETE CASCADE,
  FOREIGN KEY (patient_id) REFERENCES users(id) ON DELETE CASCADE,
  FOREIGN KEY (doctor_id) REFERENCES users(id)
) ENGINE=InnoDB;

CREATE TABLE report_share_tokens (
  id INT AUTO_INCREMENT PRIMARY KEY,
  report_id INT NOT NULL,
  token_hash CHAR(64) NOT NULL UNIQUE COMMENT 'SHA-256 of the random link token',
  expires_at DATETIME NOT NULL,
  revoked TINYINT(1) NOT NULL DEFAULT 0,
  created_by INT NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (report_id) REFERENCES review_reports(id) ON DELETE CASCADE,
  FOREIGN KEY (created_by) REFERENCES users(id)
) ENGINE=InnoDB;

CREATE TABLE audit_logs (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  actor_user_id INT NULL,
  action VARCHAR(80) NOT NULL,
  entity_type VARCHAR(50) NULL,
  entity_id INT NULL,
  ip_address VARCHAR(45) NULL,
  details JSON NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_audit_actor (actor_user_id, created_at),
  INDEX idx_audit_action (action, created_at),
  FOREIGN KEY (actor_user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB;
