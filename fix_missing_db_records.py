"""
Quick Fix: Add missing database records for already-downloaded attachments
This script will re-check all cases and add DB records for files that exist but aren't in the database
"""
import json
import os
import sqlite3
from testrail import APIClient

# Load configs
with open('config.json') as f:
    config = json.load(f)

with open('migration_config.json') as f:
    migration_config = json.load(f)

project_id = migration_config['testrail_project_id']

# Connect to database
db = sqlite3.connect('testrail.db')
cursor = db.cursor()

# Setup TestRail client
client = APIClient(config['testrail_url'])
client.user = config['testrail_user']
client.password = config['testrail_password']

print(f"Fixing missing database records for project: {migration_config['testrail_project_name']}")
print(f"Project ID: {project_id}\n")

# Get the 13 missing case IDs
missing_cases = [93348, 93349, 93350, 93351, 93352, 93353, 93354, 93355, 93356, 93357, 93358, 93359, 93360]

attachments_dir = 'attachments'
fixed_count = 0

for case_id in missing_cases:
    print(f"\nProcessing Case {case_id}...")
    
    try:
        # Get attachments for this case from TestRail
        attachments_response = client.send_get(f'get_attachments_for_case/{case_id}')
        
        if not attachments_response or 'attachments' not in attachments_response:
            print(f"  ⚠ No attachments found in TestRail")
            continue
        
        attachments = attachments_response['attachments']
        
        for att in attachments:
            att_id = att['id']
            att_filename = att.get('filename', 'unknown')
            local_filename = f"{attachments_dir}/case_{case_id}_{att_filename}"
            
            # Check if file exists
            if not os.path.exists(local_filename):
                print(f"  ⚠ File not found: {att_filename}")
                continue
            
            # Check if already in database
            cursor.execute('SELECT id FROM attachments WHERE id = ? AND entity_type = ? AND entity_id = ?',
                         (att_id, 'case', case_id))
            
            if cursor.fetchone():
                print(f"  ✓ Already in DB: {att_filename}")
                continue
            
            # Add to database
            attachment_url = f"{config['testrail_url']}index.php?/attachments/get/{att_id}"
            file_size = os.path.getsize(local_filename)
            
            cursor.execute(
                'INSERT INTO attachments (id, entity_type, entity_id, filename, size, created_on, user_id, url, local_path) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
                (att_id, 'case', case_id, att_filename, 
                 att.get('size'), att.get('created_on'), 
                 att.get('user_id'), attachment_url, local_filename)
            )
            db.commit()
            fixed_count += 1
            print(f"  ✅ FIXED: {att_filename} (ID: {att_id}, Size: {file_size} bytes)")
    
    except Exception as e:
        print(f"  ❌ Error: {e}")

db.close()

print(f"\n{'='*80}")
print(f"REPAIR COMPLETE")
print(f"{'='*80}")
print(f"Fixed {fixed_count} missing database record(s)")
print(f"\nRun check_attachment_sync.py to verify the fix.")
