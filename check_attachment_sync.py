import sqlite3
import os

conn = sqlite3.connect('testrail.db')
cursor = conn.cursor()

# Get all attachments by entity type
cursor.execute('SELECT entity_type, COUNT(*) FROM attachments GROUP BY entity_type')
by_type = cursor.fetchall()

print("Attachments by entity type:")
for entity_type, count in by_type:
    print(f"  {entity_type}: {count}")

# Get detailed case attachment info
cursor.execute('''
    SELECT entity_id, COUNT(*) as att_count 
    FROM attachments 
    WHERE entity_type="case" 
    GROUP BY entity_id 
    ORDER BY entity_id
''')
case_attachments = cursor.fetchall()

print(f"\nCase attachment distribution:")
print(f"  Total unique cases: {len(case_attachments)}")
for case_id, att_count in case_attachments:
    print(f"    Case {case_id}: {att_count} attachment(s)")

# Count files in directory
attachment_files = [f for f in os.listdir('attachments') if os.path.isfile(os.path.join('attachments', f))]
print(f"\nFiles in attachments directory: {len(attachment_files)}")

# Parse case IDs from filenames
case_files = {}
for filename in attachment_files:
    if filename.startswith('case_'):
        parts = filename.split('_', 2)
        if len(parts) >= 2:
            try:
                case_id = int(parts[1])
                if case_id not in case_files:
                    case_files[case_id] = []
                case_files[case_id].append(filename)
            except ValueError:
                pass

print(f"\nCases with files in directory: {len(case_files)}")
for case_id in sorted(case_files.keys()):
    print(f"  Case {case_id}: {len(case_files[case_id])} file(s)")

# Find mismatches
db_case_ids = set(c[0] for c in case_attachments)
file_case_ids = set(case_files.keys())

missing_in_db = file_case_ids - db_case_ids
missing_files = db_case_ids - file_case_ids

if missing_in_db:
    print(f"\n⚠ Cases with files but NOT in database: {missing_in_db}")

if missing_files:
    print(f"\n⚠ Cases in database but NO files found: {missing_files}")

conn.close()
