-- SQL setup script for AI-Powered Resume Analyzer
-- Run in MySQL Shell / Workbench / CLI:
--   mysql -u root -p < sql/init_mysql.sql

CREATE DATABASE IF NOT EXISTS resume_analyzer_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

-- Optional dedicated application user (uncomment and change password for production):
-- CREATE USER IF NOT EXISTS 'resume_user'@'localhost' IDENTIFIED BY 'ChangeMeStrongPass123!';
-- GRANT ALL PRIVILEGES ON resume_analyzer_db.* TO 'resume_user'@'localhost';
-- FLUSH PRIVILEGES;

USE resume_analyzer_db;
