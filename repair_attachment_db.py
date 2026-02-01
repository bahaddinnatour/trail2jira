"""
Repair Script: Add missing database records for downloaded attachment files
"""
import json
import os
import sqlite3
import re
from datetime import datetime

# Load config
with open('config.json') as f:
    config = json.load(f)

# Connect to database
db = sqlite3.connect('testrail.db')
cursor = db.cursor()

# Get all attachment files
attachments_dir = 'attachments'
attachment_files = [f for f in os.listdir(attachments_dir) if os.path.isfile(os.path.join(attachments_dir, f))]

print(f"Found {len(attachment_files)} files in attachments directory\n")

# Pattern to match: case_<case_id>_<filename>
case_pattern = re.compile(r'^case_(\d+)_(.+)$')

repaired_count = 0
skipped_count = 0
error_count = 0

for filename in attachment_files:
    match = case_pattern.match(filename)
    
    if not match:
        print(f"⚠ Skipping file with unexpected name format: {filename}")
        skipped_count += 1
        continue
    
    case_id = int(match.group(1))
    original_filename = match.group(2)
    local_path = os.path.join(attachments_dir, filename)
    file_size = os.path.getsize(local_path)
    
    # Check if this file is already in database
    # We need to find the attachment ID from the filename
    # Since we don't have the attachment ID in the filename, we'll check by entity_id and filename
    cursor.execute('''
        SELECT id FROM attachments 
        WHERE entity_type = 'case' 
        AND entity_id = ? 
        AND filename = ?
    ''', (case_id, original_filename))
    
    existing = cursor.fetchone()
    
    if existing:
        # print(f"✓ Case {case_id}: {original_filename} - Already in database")
        skipped_count += 1
    else:
        # File exists but not in database - we need to add it
        # Problem: We don't know the attachment ID from TestRail
        # We need to make up a temporary ID or fetch it from TestRail
        
        print(f"❌ Case {case_id}: {original_filename}")
        print(f"   File exists but NOT in database")
        print(f"   Path: {local_path}")
        print(f"   Size: {file_size} bytes")
        
        # We'll need to fetch from TestRail to get the attachment ID
        error_count += 1

print(f"\n{'='*80}")
print(f"SCAN RESULTS")
print(f"{'='*80}")
print(f"Total files: {len(attachment_files)}")
print(f"Already in database: {skipped_count}")
print(f"Missing from database: {error_count}")
print(f"\n⚠ To fix this, we need to re-fetch attachment metadata from TestRail")
print(f"   or re-run the import which will skip existing files and add DB records")

db.close()
