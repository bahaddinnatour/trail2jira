"""
Find cases that have attachments in TestRail but not in local database
"""
import json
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

# Get cases with attachments from database
cursor.execute('SELECT DISTINCT entity_id FROM attachments WHERE entity_type="case"')
cases_in_db = set(row[0] for row in cursor.fetchall())
print(f"Cases with attachments in database: {len(cases_in_db)}")
print(f"Case IDs: {sorted(cases_in_db)}\n")

# Setup TestRail client
client = APIClient(config['testrail_url'])
client.user = config['testrail_user']
client.password = config['testrail_password']

# Get project info
project = client.send_get(f'get_project/{project_id}')
suite_mode = project.get('suite_mode', 3)

print(f"Project: {project.get('name')}")
print(f"Suite mode: {suite_mode}\n")

# Fetch all cases
all_cases = []
if suite_mode == 1 or suite_mode == 2:
    # Single repository mode
    print("Fetching cases (single repository mode)...")
    offset = 0
    limit = 250
    
    while True:
        cases_response = client.send_get(f'get_cases/{project_id}&offset={offset}&limit={limit}')
        cases = cases_response if isinstance(cases_response, list) else cases_response.get('cases', [])
        
        if not cases:
            break
        
        all_cases.extend(cases)
        
        if len(cases) < limit:
            break
        
        offset += limit
else:
    # Multiple suites mode
    print("Fetching suites...")
    suites = client.send_get(f'get_suites/{project_id}')
    if isinstance(suites, dict):
        suites = suites.get('suites', [])
    
    for suite in suites:
        suite_id = suite['id']
        print(f"  Fetching cases for suite {suite['name']}...")
        cases_response = client.send_get(f'get_cases/{project_id}&suite_id={suite_id}')
        cases = cases_response if isinstance(cases_response, list) else cases_response.get('cases', [])
        all_cases.extend(cases)

print(f"\nTotal cases in project: {len(all_cases)}")

# Check each case for attachments
print("\nChecking cases for attachments...\n")
cases_with_attachments_in_testrail = []
missing_in_db = []

for case in all_cases:
    case_id = case['id']
    
    # Check if this case has attachments in TestRail
    try:
        attachments_response = client.send_get(f'get_attachments_for_case/{case_id}')
        
        if attachments_response and 'attachments' in attachments_response:
            attachments = attachments_response['attachments']
            
            if len(attachments) > 0:
                cases_with_attachments_in_testrail.append(case_id)
                
                if case_id not in cases_in_db:
                    missing_in_db.append({
                        'case_id': case_id,
                        'title': case.get('title', 'Unknown'),
                        'attachment_count': len(attachments),
                        'attachments': [{'id': a['id'], 'filename': a.get('filename', 'unknown')} for a in attachments]
                    })
                    print(f"❌ Case {case_id}: {case.get('title', 'Unknown')[:60]}")
                    print(f"   Has {len(attachments)} attachment(s) in TestRail but NOT in database")
                    for att in attachments:
                        print(f"     - {att.get('filename', 'unknown')} (ID: {att['id']})")
                    print()
    
    except Exception as e:
        print(f"⚠ Error checking case {case_id}: {e}")

print(f"\n{'='*80}")
print(f"SUMMARY")
print(f"{'='*80}")
print(f"Cases with attachments in TestRail: {len(cases_with_attachments_in_testrail)}")
print(f"Cases with attachments in database: {len(cases_in_db)}")
print(f"Cases MISSING from database: {len(missing_in_db)}")

if missing_in_db:
    print(f"\nMissing case IDs: {[m['case_id'] for m in missing_in_db]}")
    print(f"\nTotal missing attachments: {sum(m['attachment_count'] for m in missing_in_db)}")

db.close()
