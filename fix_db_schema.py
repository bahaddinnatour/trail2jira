"""
Fix Database Schema: Change primary key to allow same attachment on multiple entities
"""
import sqlite3
import os

# Backup the database first
print("Creating backup...")
if os.path.exists('testrail.db'):
    import shutil
    shutil.copy2('testrail.db', 'testrail.db.backup')
    print("✓ Backup created: testrail.db.backup\n")

# Connect to database
db = sqlite3.connect('testrail.db')
cursor = db.cursor()

# Get current data
print("Reading existing attachment data...")
cursor.execute('SELECT * FROM attachments')
existing_data = cursor.fetchall()
print(f"✓ Found {len(existing_data)} existing attachment records\n")

# Get column names
cursor.execute('PRAGMA table_info(attachments)')
columns = [row[1] for row in cursor.fetchall()]
print(f"Current columns: {columns}\n")

# Drop and recreate table with corrected schema
print("Recreating table with fixed schema...")

cursor.execute('DROP TABLE IF EXISTS attachments')

# New schema: Use composite primary key instead of single column primary key
cursor.execute('''CREATE TABLE attachments (
    id INTEGER NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id INTEGER NOT NULL,
    filename TEXT,
    size INTEGER,
    created_on INTEGER,
    user_id INTEGER,
    url TEXT,
    local_path TEXT,
    PRIMARY KEY (id, entity_type, entity_id)
)''')

print("✓ Table recreated with composite primary key\n")

# Re-insert existing data
print(f"Restoring {len(existing_data)} existing records...")
cursor.executemany(
    'INSERT INTO attachments (id, entity_type, entity_id, filename, size, created_on, user_id, url, local_path) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
    existing_data
)

db.commit()
print("✓ Data restored\n")

# Verify
cursor.execute('SELECT COUNT(*) FROM attachments')
count = cursor.fetchone()[0]
print(f"✓ Verified: {count} records in new table\n")

db.close()

print("="*80)
print("SCHEMA FIX COMPLETE!")
print("="*80)
print("The attachments table now uses a composite primary key (id, entity_type, entity_id)")
print("This allows the same attachment ID to be associated with multiple entities.")
print("\nYou can now run fix_missing_db_records.py to add the missing records.")
