import sqlite3
import os

conn = sqlite3.connect('testrail.db')
cursor = conn.cursor()

# Count attachments in database
cursor.execute('SELECT COUNT(*) FROM attachments WHERE entity_type="case"')
total_in_db = cursor.fetchone()[0]

# Count unique cases with attachments
cursor.execute('SELECT COUNT(DISTINCT entity_id) FROM attachments WHERE entity_type="case"')
unique_cases = cursor.fetchone()[0]

# Get all case attachments
cursor.execute('SELECT entity_id, filename, local_path FROM attachments WHERE entity_type="case" ORDER BY entity_id')
all_attachments = cursor.fetchall()

print(f"Total case attachments in database: {total_in_db}")
print(f"Unique cases with attachments: {unique_cases}")
print(f"\nFiles in attachments directory: {len([f for f in os.listdir('attachments') if os.path.isfile(os.path.join('attachments', f))])}")

# Check which files exist
missing_files = []
existing_files = []

for entity_id, filename, local_path in all_attachments:
    if os.path.exists(local_path):
        existing_files.append((entity_id, filename))
    else:
        missing_files.append((entity_id, filename, local_path))

print(f"\nAttachments with existing files: {len(existing_files)}")
print(f"Attachments with missing files: {len(missing_files)}")

if missing_files:
    print("\nMissing files:")
    for entity_id, filename, path in missing_files[:10]:  # Show first 10
        print(f"  Case {entity_id}: {filename} -> {path}")

conn.close()
