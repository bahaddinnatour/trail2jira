"""
Check if we're missing data due to lack of pagination in main import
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

# Setup TestRail client
client = APIClient(config['testrail_url'])
client.user = config['testrail_user']
client.password = config['testrail_password']

print(f"Checking data completeness for project: {migration_config['testrail_project_name']}")
print(f"Project ID: {project_id}\n")

# Get project info
project = client.send_get(f'get_project/{project_id}')
suite_mode = project.get('suite_mode', 3)

print("="*80)
print("DATABASE vs TESTRAIL COMPARISON")
print("="*80)

# ============================================================================
# CHECK CASES
# ============================================================================
print("\n[CASES]")

# Count in database
cursor.execute('SELECT COUNT(*) FROM cases')
db_case_count = cursor.fetchone()[0]
print(f"  In database: {db_case_count}")

# Count in TestRail with pagination
tr_case_count = 0
if suite_mode == 1 or suite_mode == 2:
    # Single repository mode
    offset = 0
    limit = 250
    
    while True:
        cases_response = client.send_get(f'get_cases/{project_id}&offset={offset}&limit={limit}')
        cases = cases_response if isinstance(cases_response, list) else cases_response.get('cases', [])
        
        if not cases:
            break
        
        tr_case_count += len(cases)
        
        if len(cases) < limit:
            break
        
        offset += limit
else:
    # Multiple suites mode
    suites = client.send_get(f'get_suites/{project_id}')
    if isinstance(suites, dict):
        suites = suites.get('suites', [])
    
    for suite in suites:
        suite_id = suite['id']
        offset = 0
        limit = 250
        
        while True:
            cases_response = client.send_get(f'get_cases/{project_id}&suite_id={suite_id}&offset={offset}&limit={limit}')
            cases = cases_response if isinstance(cases_response, list) else cases_response.get('cases', [])
            
            if not cases:
                break
            
            tr_case_count += len(cases)
            
            if len(cases) < limit:
                break
            
            offset += limit

print(f"  In TestRail: {tr_case_count}")
missing_cases = tr_case_count - db_case_count
if missing_cases > 0:
    print(f"  ⚠️ MISSING: {missing_cases} cases")
else:
    print(f"  ✅ All cases imported")

# ============================================================================
# CHECK PLANS
# ============================================================================
print("\n[PLANS]")

# Count in database
cursor.execute('SELECT COUNT(*) FROM plans')
db_plan_count = cursor.fetchone()[0]
print(f"  In database: {db_plan_count}")

# Count in TestRail with pagination
tr_plan_count = 0
offset = 0
limit = 250

while True:
    plans_response = client.send_get(f'get_plans/{project_id}&offset={offset}&limit={limit}')
    plans = plans_response if isinstance(plans_response, list) else plans_response.get('plans', [])
    
    if not plans:
        break
    
    tr_plan_count += len(plans)
    
    if len(plans) < limit:
        break
    
    offset += limit

print(f"  In TestRail: {tr_plan_count}")
missing_plans = tr_plan_count - db_plan_count
if missing_plans > 0:
    print(f"  ⚠️ MISSING: {missing_plans} plans")
else:
    print(f"  ✅ All plans imported")

# ============================================================================
# CHECK RUNS
# ============================================================================
print("\n[RUNS]")

# Count in database
cursor.execute('SELECT COUNT(*) FROM runs')
db_run_count = cursor.fetchone()[0]
print(f"  In database: {db_run_count}")

# Count in TestRail with pagination
tr_run_count = 0
offset = 0
limit = 250

while True:
    runs_response = client.send_get(f'get_runs/{project_id}&offset={offset}&limit={limit}')
    runs = runs_response if isinstance(runs_response, list) else runs_response.get('runs', [])
    
    if not runs:
        break
    
    tr_run_count += len(runs)
    
    if len(runs) < limit:
        break
    
    offset += limit

print(f"  In TestRail: {tr_run_count}")
missing_runs = tr_run_count - db_run_count
if missing_runs > 0:
    print(f"  ⚠️ MISSING: {missing_runs} runs")
else:
    print(f"  ✅ All runs imported")

# ============================================================================
# SUMMARY
# ============================================================================
print("\n" + "="*80)
print("SUMMARY")
print("="*80)

total_missing = missing_cases + missing_plans + missing_runs

if total_missing > 0:
    print(f"\n⚠️ PAGINATION ISSUE DETECTED!")
    print(f"\nTotal missing items: {total_missing}")
    print(f"  - Missing cases: {missing_cases}")
    print(f"  - Missing plans: {missing_plans}")
    print(f"  - Missing runs: {missing_runs}")
    print(f"\n💡 The main importer (importer.py) needs pagination fixes!")
    print(f"   Without pagination, only the first 250 items are imported.")
else:
    print(f"\n✅ All data imported successfully!")
    print(f"   No pagination issues detected.")

db.close()
