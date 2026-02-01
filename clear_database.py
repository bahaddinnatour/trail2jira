#!/usr/bin/env python3
"""
Clear TestRail Database - Python Script
This script provides a safe way to clear all data from testrail.db
"""

import sqlite3
import os
from datetime import datetime

def clear_database():
    """Clear all data from the TestRail database"""
    
    db_path = 'testrail.db'
    
    # Check if database exists
    if not os.path.exists(db_path):
        print(f"ERROR: Database file '{db_path}' not found!")
        return False
    
    # Confirm action
    print("=" * 60)
    print("TestRail Database Cleaner")
    print("=" * 60)
    print(f"\nDatabase: {db_path}")
    print(f"Size: {os.path.getsize(db_path) / 1024 / 1024:.2f} MB")
    print("\nWARNING: This will delete ALL data from the database!")
    print("The database structure will be preserved.\n")
    
    response = input("Are you sure you want to continue? (yes/no): ").strip().lower()
    
    if response != 'yes':
        print("\nOperation cancelled.")
        return False
    
    try:
        # Create backup before clearing
        backup_name = f"testrail_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
        print(f"\nCreating backup: {backup_name}")
        
        import shutil
        shutil.copy2(db_path, backup_name)
        print(f"✓ Backup created successfully!")
        
        # Connect to database
        print("\nConnecting to database...")
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Disable foreign keys temporarily
        cursor.execute("PRAGMA foreign_keys = OFF")
        
        # List of tables in dependency order (reverse)
        tables = [
            'results',
            'tests',
            'runs',
            'plans',
            'cases',
            'sections',
            'milestones',
            'suites',
            'templates',
            'attachments',
            'jira_mappings',
            'statuses',
            'result_fields',
            'priorities',
            'case_fields',
            'case_types',
            'users',
            'projects'
        ]
        
        print("\nClearing tables:")
        total_deleted = 0
        
        for table in tables:
            try:
                # Check if table exists
                cursor.execute(f"SELECT count(*) FROM sqlite_master WHERE type='table' AND name='{table}'")
                if cursor.fetchone()[0] == 0:
                    continue
                
                # Get row count before deletion
                cursor.execute(f"SELECT COUNT(*) FROM {table}")
                count = cursor.fetchone()[0]
                
                if count > 0:
                    # Delete all records
                    cursor.execute(f"DELETE FROM {table}")
                    print(f"  ✓ {table}: {count} records deleted")
                    total_deleted += count
                else:
                    print(f"  - {table}: already empty")
                    
            except sqlite3.Error as e:
                print(f"  ✗ {table}: {e}")
        
        # Re-enable foreign keys
        cursor.execute("PRAGMA foreign_keys = ON")
        
        # Commit changes
        conn.commit()
        
        # Vacuum to reclaim space
        print("\nOptimizing database...")
        cursor.execute("VACUUM")
        
        # Close connection
        conn.close()
        
        print("\n" + "=" * 60)
        print("Database cleared successfully!")
        print(f"Total records deleted: {total_deleted}")
        print(f"Backup saved as: {backup_name}")
        print("=" * 60)
        
        return True
        
    except Exception as e:
        print(f"\nERROR: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    clear_database()
