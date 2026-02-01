-- SQL Script to Clear All Data from TestRail Database
-- This will delete all records from all tables but keep the table structure
-- Run this script using: sqlite3 testrail.db < clear_database.sql

-- Disable foreign key constraints temporarily (if any)
PRAGMA foreign_keys = OFF;

-- Clear all tables in reverse dependency order

-- Clear results (depends on tests)
DELETE FROM results;

-- Clear tests (depends on runs)
DELETE FROM tests;

-- Clear runs (depends on plans, suites)
DELETE FROM runs;

-- Clear plans (depends on milestones, suites)
DELETE FROM plans;

-- Clear cases (depends on suites, sections)
DELETE FROM cases;

-- Clear sections (depends on suites)
DELETE FROM sections;

-- Clear milestones (depends on projects)
DELETE FROM milestones;

-- Clear suites (depends on projects)
DELETE FROM suites;

-- Clear templates (depends on projects)
DELETE FROM templates;

-- Clear attachments
DELETE FROM attachments;

-- Clear jira_mappings (if exists)
DELETE FROM jira_mappings;

-- Clear reference data
DELETE FROM statuses;
DELETE FROM result_fields;
DELETE FROM priorities;
DELETE FROM case_fields;
DELETE FROM case_types;
DELETE FROM users;
DELETE FROM projects;

-- Re-enable foreign key constraints
PRAGMA foreign_keys = ON;

-- Vacuum to reclaim space
VACUUM;

-- Display summary
SELECT 'Database cleared successfully!' AS status;
