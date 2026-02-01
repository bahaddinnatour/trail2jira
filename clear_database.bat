@echo off
REM Clear TestRail Database - Windows Batch Script
REM This script will delete all data from testrail.db

echo ========================================
echo TestRail Database Cleaner
echo ========================================
echo.
echo WARNING: This will delete ALL data from testrail.db
echo The database structure will be preserved.
echo.

set /p confirm="Are you sure you want to continue? (yes/no): "

if /i NOT "%confirm%"=="yes" (
    echo Operation cancelled.
    goto :end
)

echo.
echo Clearing database...

REM Check if database exists
if not exist "testrail.db" (
    echo ERROR: testrail.db not found in current directory
    goto :end
)

REM Run the SQL script
sqlite3 testrail.db < clear_database.sql

if %ERRORLEVEL% EQU 0 (
    echo.
    echo ========================================
    echo Database cleared successfully!
    echo ========================================
) else (
    echo.
    echo ERROR: Failed to clear database
    echo Make sure sqlite3 is installed and in your PATH
)

:end
echo.
pause
