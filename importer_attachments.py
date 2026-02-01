"""
Separate Attachment Importer for TestRail
This script imports attachments from TestRail with detailed progress logging
"""

from testrail import *
from sqlite3 import *
import json
import sys
import os
import traceback
import time
from datetime import datetime

# Helper function to print with immediate flush
def print_flush(*args, **kwargs):
    print(*args, **kwargs)
    sys.stdout.flush()

# Helper function to check pause state
def check_pause():
    """Check if pause flag file exists and wait until it's removed"""
    while os.path.exists('.attachment_pause'):
        time.sleep(0.5)  # Check every half second
    return True

# Load configuration
with open('config.json') as config_file:
    config = json.load(config_file)

# Load migration configuration
try:
    with open('migration_config.json') as mig_file:
        migration_config = json.load(mig_file)
        SELECTED_PROJECT_ID = migration_config.get('testrail_project_id')
        print_flush("=" * 80)
        print_flush(f"IMPORTING ATTACHMENTS FOR: {migration_config.get('testrail_project_name')}")
        print_flush(f"Project ID: {SELECTED_PROJECT_ID}")
        print_flush("=" * 80)
except FileNotFoundError:
    print_flush("=" * 80)
    print_flush("⚠ WARNING: migration_config.json not found!")
    print_flush("Please run project selection first.")
    print_flush("=" * 80)
    sys.exit(1)

# Connect to database
db = connect('testrail.db')
cursor = db.cursor()

# Initialize API request counter BEFORE setting up the client wrapper
total_api_requests = 0

# Setup TestRail client
client = APIClient(config['testrail_url'])
client.user = config['testrail_user']
client.password = config['testrail_password']

# Wrap the send_get method to track API requests
original_send_get = client.send_get
def tracked_send_get(*args, **kwargs):
    global total_api_requests
    total_api_requests += 1
    return original_send_get(*args, **kwargs)
client.send_get = tracked_send_get

# Check for proxy settings
if 'HTTP_PROXY' in os.environ or 'HTTPS_PROXY' in os.environ:
    client.proxies = {
        'http': os.environ.get('HTTP_PROXY'),
        'https': os.environ.get('HTTPS_PROXY')
    }
    print_flush(f"Using proxy settings from environment variables")

print_flush("\n" + "=" * 80)
print_flush("FETCHING AND DOWNLOADING ATTACHMENTS")
print_flush("=" * 80)

# Test API connectivity
print_flush("\nTesting API connectivity...")
try:
    test_project = client.send_get(f'get_project/{SELECTED_PROJECT_ID}')
    print_flush(f"[OK] Successfully connected to TestRail")
    print_flush(f"     Project: {test_project.get('name', 'Unknown')}")
    print_flush(f"     Suite Mode: {test_project.get('suite_mode', 'Unknown')}")
    
    # Check suite mode
    suite_mode = test_project.get('suite_mode')
    if suite_mode == 1:
        print_flush("     Project uses: Single repository for all cases (mode 1)")
    elif suite_mode == 2:
        print_flush("     Project uses: Single repository with baselines (mode 2)")
    elif suite_mode == 3:
        print_flush("     Project uses: Multiple test suites (mode 3)")
    
except Exception as e:
    print_flush(f"[ERROR] Failed to connect to TestRail API: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# Test attachments API with a known case that has attachments
print_flush("\nTesting attachments API with case ID 114588 (from your curl test)...")
try:
    test_attachments = client.send_get('get_attachments_for_case/114588')
    print_flush(f"[OK] Attachments API is accessible")
    print_flush(f"     Response type: {type(test_attachments)}")
    print_flush(f"     Response keys: {test_attachments.keys() if isinstance(test_attachments, dict) else 'Not a dict'}")
    if isinstance(test_attachments, dict) and 'attachments' in test_attachments:
        print_flush(f"     Found {len(test_attachments['attachments'])} attachment(s) in test case")
        if len(test_attachments['attachments']) > 0:
            print_flush(f"     First attachment: {test_attachments['attachments'][0].get('filename', 'unknown')}")
    print_flush(f"     Full response: {str(test_attachments)[:500]}")
except Exception as e:
    print_flush(f"[WARNING] Failed to fetch test attachments: {e}")
    import traceback
    traceback.print_exc()

# Create table if not exists
cursor.execute('''CREATE TABLE IF NOT EXISTS attachments (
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

# Create attachments directory
attachments_dir = 'attachments'
os.makedirs(attachments_dir, exist_ok=True)
print_flush(f"\nAttachments will be saved to: {os.path.abspath(attachments_dir)}\n")

# Start timer
start_time = datetime.now()
print_flush(f"Import started at: {start_time.strftime('%Y-%m-%d %H:%M:%S')}\n")

attachment_count = 0
skipped_count = 0
failed_count = 0

# Statistics tracking
total_cases_scanned = 0
total_tests_scanned = 0
cases_with_attachments = 0
tests_with_attachments = 0
# Note: total_api_requests is initialized earlier before the client wrapper

# ============================================================================
# PART 1: GET ATTACHMENTS FOR TEST CASES
# ============================================================================
print_flush("\n" + "=" * 80)
print_flush("PART 1/2: FETCHING CASE ATTACHMENTS")
print_flush("=" * 80)

try:
    print_flush("\nFetching suites...")
    
    # Check if project uses suites (mode 3) or single repository (mode 1)
    test_project = client.send_get(f'get_project/{SELECTED_PROJECT_ID}')
    suite_mode = test_project.get('suite_mode', 3)
    
    suites = []
    
    if suite_mode == 1 or suite_mode == 2:
        # Single repository mode - no suites, fetch cases directly with pagination
        print_flush(f"Project uses single repository mode (mode {suite_mode}) - fetching all cases...")
        try:
            all_cases = []
            offset = 0
            limit = 250
            page = 1
            
            while True:
                print_flush(f"  -> Fetching page {page} (offset: {offset})...")
                cases_response = client.send_get(f'get_cases/{SELECTED_PROJECT_ID}&offset={offset}&limit={limit}')
                
                if not cases_response:
                    print_flush(f"  -> No more results")
                    break
                
                cases = cases_response if isinstance(cases_response, list) else cases_response.get('cases', [])
                print_flush(f"  -> Got {len(cases)} case(s) on this page")
                
                if len(cases) == 0:
                    break
                
                all_cases.extend(cases)
                
                # Check for more pages
                if isinstance(cases_response, dict) and '_links' in cases_response:
                    if cases_response['_links'].get('next') is None:
                        print_flush(f"  -> No more pages")
                        break
                
                if len(cases) < limit:
                    print_flush(f"  -> Last page")
                    break
                
                offset += limit
                page += 1
            
            print_flush(f"Found {len(all_cases)} total case(s) in project across {page} page(s)")
            
            # Create a virtual suite to process
            if all_cases:
                suites = [{'id': 0, 'name': 'All Cases', 'cases': all_cases}]
            else:
                print_flush("WARNING: No cases found!")
        except Exception as e:
            print_flush(f"ERROR fetching cases: {e}")
            import traceback
            traceback.print_exc()
    else:
        # Multiple suites mode (mode 3)
        suites_response = client.send_get(f'get_suites/{SELECTED_PROJECT_ID}')
        print_flush(f"DEBUG: Suites API response type: {type(suites_response)}")
        print_flush(f"DEBUG: Suites API response: {suites_response}")
        
        if suites_response:
            suites = suites_response if isinstance(suites_response, list) else suites_response.get('suites', [])
            print_flush(f"Found {len(suites)} suite(s) to process")
        else:
            print_flush("WARNING: No suites response received!")
    
    if len(suites) == 0:
        print_flush("ERROR: No suites or cases found! Cannot proceed with case attachments.")
        print_flush("This could mean:")
        print_flush("  1. The project has no test suites/cases")
        print_flush("  2. Your account doesn't have access to view them")
        print_flush("  3. The project ID is incorrect")
    
    for suite_idx, suite in enumerate(suites, 1):
        suite_name = suite.get('name', 'Unknown')
        suite_id = suite.get('id')
        print_flush(f"\n[Suite {suite_idx}/{len(suites)}] Processing: {suite_name} (ID: {suite_id})")
        
        try:
            # If cases are already in the suite dict (single repository mode), use them
            if 'cases' in suite:
                cases = suite['cases']
                print_flush(f"  -> Using pre-loaded {len(cases)} case(s)")
            else:
                # Otherwise fetch cases for this suite
                cases_response = client.send_get(f'get_cases/{SELECTED_PROJECT_ID}&suite_id={suite_id}')
                print_flush(f"  -> DEBUG: Cases API response type: {type(cases_response)}")
                
                if not cases_response:
                    print_flush(f"  -> No cases found in this suite (empty response)")
                    continue
                    
                cases = cases_response if isinstance(cases_response, list) else cases_response.get('cases', [])
                print_flush(f"  -> Found {len(cases)} case(s) in this suite")
            
            if len(cases) == 0:
                print_flush(f"  -> WARNING: Suite has no cases")
                continue
            
            for case_idx, case in enumerate(cases, 1):
                # Check for pause
                check_pause()
                
                # Track statistics
                total_cases_scanned += 1
                
                # Show progress every 50 cases or for first/last with timing
                if case_idx == 1 or case_idx == len(cases) or case_idx % 50 == 0:
                    elapsed = (datetime.now() - start_time).total_seconds()
                    rate = total_api_requests / elapsed if elapsed > 0 else 0
                    print_flush(f"  -> Checked {case_idx}/{len(cases)} cases... [{int(elapsed)}s elapsed, {rate:.1f} req/s]")
                
                try:
                    # Get attachments for this case
                    attachments_response = client.send_get(f'get_attachments_for_case/{case["id"]}')
                    
                    # Skip if no response or no attachments key
                    if not attachments_response or 'attachments' not in attachments_response:
                        continue
                    
                    case_attachments = attachments_response['attachments']
                    
                    # Only process if there are actual attachments
                    if len(case_attachments) == 0:
                        continue
                    
                    cases_with_attachments += 1
                    print_flush(f"  -> Case {case['id']}: Found {len(case_attachments)} attachment(s)")
                    
                    for att in case_attachments:
                        att_filename = att.get('filename', 'unknown')
                        att_id = att.get('id')
                        
                        print_flush(f"     -> Processing: {att_filename} (ID: {att_id})")
                        
                        try:
                            # Prepare paths
                            attachment_url = f"{config['testrail_url']}index.php?/attachments/get/{att_id}"
                            local_filename = f"{attachments_dir}/case_{case['id']}_{att_filename}"
                            
                            # Check if already exists in database AND on filesystem
                            cursor.execute('SELECT id, local_path FROM attachments WHERE id = ? AND entity_type = ? AND entity_id = ?',
                                         (att_id, 'case', case['id']))
                            db_record = cursor.fetchone()
                            
                            if db_record and os.path.exists(local_filename):
                                print_flush(f"        [SKIP] Already in database and file exists")
                                skipped_count += 1
                                continue
                            elif db_record:
                                print_flush(f"        [RE-DOWNLOAD] In database but file missing on filesystem")
                            
                            # Download file
                            print_flush(f"        [DOWNLOAD] Downloading to: {local_filename}")
                            result = client.send_get(f"get_attachment/{att_id}", local_filename)
                            
                            # Verify download
                            if result == local_filename and os.path.exists(local_filename):
                                file_size = os.path.getsize(local_filename)
                                if file_size > 0:
                                    # Store in database
                                    cursor.execute(
                                        'INSERT OR REPLACE INTO attachments (id, entity_type, entity_id, filename, size, created_on, user_id, url, local_path) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
                                        (att_id, 'case', case['id'], att_filename, 
                                         att.get('size'), att.get('created_on'), 
                                         att.get('user_id'), attachment_url, local_filename)
                                    )
                                    # Commit immediately to prevent data loss
                                    db.commit()
                                    attachment_count += 1
                                    print_flush(f"        [OK] Downloaded {file_size} bytes - Total: {attachment_count}")
                                else:
                                    print_flush(f"        [FAIL] File downloaded but size is 0")
                                    failed_count += 1
                            else:
                                print_flush(f"        [FAIL] Download failed: {result}")
                                failed_count += 1
                                
                        except Exception as e:
                            print_flush(f"        [ERROR] {str(e)}")
                            failed_count += 1
                            traceback.print_exc()
                
                except Exception as e:
                    print_flush(f"     -> ERROR checking attachments for case {case.get('id', 'unknown')}: {e}")
                    import traceback
                    traceback.print_exc()
                    
        except Exception as e:
            print_flush(f"  -> ERROR processing suite {suite.get('id', 'unknown')}: {e}")
            import traceback
            traceback.print_exc()
            
    db.commit()
    print_flush(f"\n[OK] Case attachments completed - Downloaded: {attachment_count}, Skipped: {skipped_count}, Failed: {failed_count}")
    
except Exception as e:
    print_flush(f"\n[ERROR] Failed to fetch case attachments: {e}")
    traceback.print_exc()

# ============================================================================
# PART 2: GET ATTACHMENTS FOR PLANS
# ============================================================================
print_flush("\n" + "=" * 80)
print_flush("PART 2/5: FETCHING PLAN ATTACHMENTS")
print_flush("=" * 80)

plan_attachment_count = 0
total_plans_scanned = 0
plans_with_attachments = 0

try:
    print_flush("\nFetching test plans...")
    
    # Fetch all plans with pagination
    all_plans = []
    offset = 0
    limit = 250
    page = 1
    
    while True:
        print_flush(f"  -> Fetching plans page {page} (offset: {offset})...")
        plans_response = client.send_get(f'get_plans/{SELECTED_PROJECT_ID}&offset={offset}&limit={limit}')
        
        if not plans_response:
            break
        
        plans = plans_response.get('plans', []) if isinstance(plans_response, dict) else plans_response
        print_flush(f"  -> Got {len(plans)} plan(s) on this page")
        
        if len(plans) == 0:
            break
        
        all_plans.extend(plans)
        
        # Check for more pages
        if isinstance(plans_response, dict) and '_links' in plans_response:
            if plans_response['_links'].get('next') is None:
                break
        
        if len(plans) < limit:
            break
        
        offset += limit
        page += 1
    
    plans = all_plans
    print_flush(f"Found {len(plans)} total plan(s) to process across {page} page(s)")
    
    for plan_idx, plan in enumerate(plans, 1):
        check_pause()
        total_plans_scanned += 1
        
        if plan_idx == 1 or plan_idx == len(plans) or plan_idx % 10 == 0:
            print_flush(f"  -> Checking plan {plan_idx}/{len(plans)} (ID: {plan['id']})...")
        
        try:
            # Get attachments for this plan
            attachments_response = client.send_get(f'get_attachments_for_plan/{plan["id"]}')
            
            if not attachments_response or 'attachments' not in attachments_response:
                continue
            
            plan_attachments = attachments_response['attachments']
            
            if len(plan_attachments) == 0:
                continue
            
            plans_with_attachments += 1
            print_flush(f"  -> Plan {plan['id']}: Found {len(plan_attachments)} attachment(s)")
            
            for att in plan_attachments:
                att_filename = att.get('filename', 'unknown')
                att_id = att.get('id')
                
                try:
                    attachment_url = f"{config['testrail_url']}index.php?/attachments/get/{att_id}"
                    local_filename = f"{attachments_dir}/plan_{plan['id']}_{att_filename}"
                    
                    cursor.execute('SELECT id FROM attachments WHERE id = ? AND entity_type = ? AND entity_id = ?',
                                 (att_id, 'plan', plan['id']))
                    if cursor.fetchone():
                        skipped_count += 1
                        continue
                    
                    download_result = client.send_get(f"get_attachment/{att_id}", local_filename)
                    
                    if download_result == local_filename and os.path.exists(local_filename):
                        file_size = os.path.getsize(local_filename)
                        if file_size > 0:
                            cursor.execute(
                                'INSERT OR REPLACE INTO attachments (id, entity_type, entity_id, filename, size, created_on, user_id, url, local_path) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
                                (att_id, 'plan', plan['id'], att_filename, 
                                 att.get('size'), att.get('created_on'), 
                                 att.get('user_id'), attachment_url, local_filename)
                            )
                            # Commit immediately to prevent data loss
                            db.commit()
                            attachment_count += 1
                            plan_attachment_count += 1
                            print_flush(f"        [OK] {att_filename} ({file_size} bytes) - Total: {attachment_count}")
                        else:
                            failed_count += 1
                    else:
                        failed_count += 1
                        
                except Exception as e:
                    print_flush(f"        [ERROR] {att_filename}: {str(e)}")
                    failed_count += 1
                    
        except Exception as e:
            print_flush(f"  -> Error processing plan {plan.get('id', 'unknown')}: {e}")
    
    db.commit()
    print_flush(f"\n[OK] Plan attachments completed - Downloaded: {plan_attachment_count}")
    
except Exception as e:
    print_flush(f"\n[ERROR] Failed to fetch plan attachments: {e}")
    traceback.print_exc()

# ============================================================================
# PART 3: GET ATTACHMENTS FOR RUNS
# ============================================================================
print_flush("\n" + "=" * 80)
print_flush("PART 3/5: FETCHING RUN ATTACHMENTS")
print_flush("=" * 80)

run_attachment_count = 0
total_runs_scanned = 0
runs_with_attachments = 0

try:
    print_flush("\nFetching test runs...")
    
    # Fetch all runs with pagination (reuse from earlier if available)
    all_runs = []
    offset = 0
    limit = 250
    page = 1
    
    while True:
        print_flush(f"  -> Fetching runs page {page} (offset: {offset})...")
        runs_response = client.send_get(f'get_runs/{SELECTED_PROJECT_ID}&offset={offset}&limit={limit}')
        
        if not runs_response:
            break
        
        runs = runs_response.get('runs', []) if isinstance(runs_response, dict) else runs_response
        print_flush(f"  -> Got {len(runs)} run(s) on this page")
        
        if len(runs) == 0:
            break
        
        all_runs.extend(runs)
        
        if isinstance(runs_response, dict) and '_links' in runs_response:
            if runs_response['_links'].get('next') is None:
                break
        
        if len(runs) < limit:
            break
        
        offset += limit
        page += 1
    
    runs = all_runs
    print_flush(f"Found {len(runs)} total run(s) to process across {page} page(s)")
    
    for run_idx, run in enumerate(runs, 1):
        check_pause()
        total_runs_scanned += 1
        
        if run_idx == 1 or run_idx == len(runs) or run_idx % 10 == 0:
            print_flush(f"  -> Checking run {run_idx}/{len(runs)} (ID: {run['id']})...")
        
        try:
            # Get attachments for this run
            attachments_response = client.send_get(f'get_attachments_for_run/{run["id"]}')
            
            if not attachments_response or 'attachments' not in attachments_response:
                continue
            
            run_attachments = attachments_response['attachments']
            
            if len(run_attachments) == 0:
                continue
            
            runs_with_attachments += 1
            print_flush(f"  -> Run {run['id']}: Found {len(run_attachments)} attachment(s)")
            
            for att in run_attachments:
                att_filename = att.get('filename', 'unknown')
                att_id = att.get('id')
                
                try:
                    attachment_url = f"{config['testrail_url']}index.php?/attachments/get/{att_id}"
                    local_filename = f"{attachments_dir}/run_{run['id']}_{att_filename}"
                    
                    cursor.execute('SELECT id FROM attachments WHERE id = ? AND entity_type = ? AND entity_id = ?',
                                 (att_id, 'run', run['id']))
                    if cursor.fetchone():
                        skipped_count += 1
                        continue
                    
                    download_result = client.send_get(f"get_attachment/{att_id}", local_filename)
                    
                    if download_result == local_filename and os.path.exists(local_filename):
                        file_size = os.path.getsize(local_filename)
                        if file_size > 0:
                            cursor.execute(
                                'INSERT OR REPLACE INTO attachments (id, entity_type, entity_id, filename, size, created_on, user_id, url, local_path) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
                                (att_id, 'run', run['id'], att_filename, 
                                 att.get('size'), att.get('created_on'), 
                                 att.get('user_id'), attachment_url, local_filename)
                            )
                            # Commit immediately to prevent data loss
                            db.commit()
                            attachment_count += 1
                            run_attachment_count += 1
                            print_flush(f"        [OK] {att_filename} ({file_size} bytes) - Total: {attachment_count}")
                        else:
                            failed_count += 1
                    else:
                        failed_count += 1
                        
                except Exception as e:
                    print_flush(f"        [ERROR] {att_filename}: {str(e)}")
                    failed_count += 1
                    
        except Exception as e:
            print_flush(f"  -> Error processing run {run.get('id', 'unknown')}: {e}")
    
    db.commit()
    print_flush(f"\n[OK] Run attachments completed - Downloaded: {run_attachment_count}")
    
except Exception as e:
    print_flush(f"\n[ERROR] Failed to fetch run attachments: {e}")
    traceback.print_exc()

# ============================================================================
# PART 4: GET ATTACHMENTS FOR PLAN ENTRIES
# ============================================================================
print_flush("\n" + "=" * 80)
print_flush("PART 4/5: FETCHING PLAN ENTRY ATTACHMENTS")
print_flush("=" * 80)

plan_entry_attachment_count = 0
total_plan_entries_scanned = 0
plan_entries_with_attachments = 0

try:
    print_flush("\nFetching plan entries from plans...")
    
    # Re-fetch plans or use cached ones
    all_plans = []
    offset = 0
    limit = 250
    page = 1
    
    while True:
        plans_response = client.send_get(f'get_plans/{SELECTED_PROJECT_ID}&offset={offset}&limit={limit}')
        
        if not plans_response:
            break
        
        plans = plans_response.get('plans', []) if isinstance(plans_response, dict) else plans_response
        
        if len(plans) == 0:
            break
        
        all_plans.extend(plans)
        
        if isinstance(plans_response, dict) and '_links' in plans_response:
            if plans_response['_links'].get('next') is None:
                break
        
        if len(plans) < limit:
            break
        
        offset += limit
        page += 1
    
    print_flush(f"Found {len(all_plans)} plan(s) to check for entries")
    
    for plan_idx, plan in enumerate(all_plans, 1):
        check_pause()
        
        if plan_idx == 1 or plan_idx == len(all_plans) or plan_idx % 10 == 0:
            print_flush(f"  -> Checking plan {plan_idx}/{len(all_plans)} for entries...")
        
        try:
            # Get full plan details to access entries
            plan_details = client.send_get(f'get_plan/{plan["id"]}')
            
            if not plan_details or 'entries' not in plan_details:
                continue
            
            entries = plan_details['entries']
            
            if len(entries) == 0:
                continue
            
            print_flush(f"  -> Plan {plan['id']}: Found {len(entries)} entry/entries")
            
            for entry in entries:
                check_pause()
                total_plan_entries_scanned += 1
                entry_id = entry.get('id')
                
                try:
                    # Get attachments for this plan entry
                    attachments_response = client.send_get(f'get_attachments_for_plan_entry/{plan["id"]}/{entry_id}')
                    
                    if not attachments_response or 'attachments' not in attachments_response:
                        continue
                    
                    entry_attachments = attachments_response['attachments']
                    
                    if len(entry_attachments) == 0:
                        continue
                    
                    plan_entries_with_attachments += 1
                    print_flush(f"     -> Plan {plan['id']} Entry {entry_id}: Found {len(entry_attachments)} attachment(s)")
                    
                    for att in entry_attachments:
                        att_filename = att.get('filename', 'unknown')
                        att_id = att.get('id')
                        
                        try:
                            attachment_url = f"{config['testrail_url']}index.php?/attachments/get/{att_id}"
                            local_filename = f"{attachments_dir}/plan_entry_{plan['id']}_{entry_id}_{att_filename}"
                            
                            cursor.execute('SELECT id FROM attachments WHERE id = ? AND entity_type = ? AND entity_id = ?',
                                         (att_id, 'plan_entry', entry_id))
                            if cursor.fetchone():
                                skipped_count += 1
                                continue
                            
                            download_result = client.send_get(f"get_attachment/{att_id}", local_filename)
                            
                            if download_result == local_filename and os.path.exists(local_filename):
                                file_size = os.path.getsize(local_filename)
                                if file_size > 0:
                                    cursor.execute(
                                        'INSERT OR REPLACE INTO attachments (id, entity_type, entity_id, filename, size, created_on, user_id, url, local_path) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
                                        (att_id, 'plan_entry', entry_id, att_filename, 
                                         att.get('size'), att.get('created_on'), 
                                         att.get('user_id'), attachment_url, local_filename)
                                    )
                                    # Commit immediately to prevent data loss
                                    db.commit()
                                    attachment_count += 1
                                    plan_entry_attachment_count += 1
                                    print_flush(f"           [OK] {att_filename} ({file_size} bytes) - Total: {attachment_count}")
                                else:
                                    failed_count += 1
                            else:
                                failed_count += 1
                                
                        except Exception as e:
                            print_flush(f"           [ERROR] {att_filename}: {str(e)}")
                            failed_count += 1
                            
                except Exception as e:
                    print_flush(f"     -> Error processing plan entry {entry_id}: {e}")
                    
        except Exception as e:
            print_flush(f"  -> Error processing plan {plan.get('id', 'unknown')}: {e}")
    
    db.commit()
    print_flush(f"\n[OK] Plan entry attachments completed - Downloaded: {plan_entry_attachment_count}")
    
except Exception as e:
    print_flush(f"\n[ERROR] Failed to fetch plan entry attachments: {e}")
    traceback.print_exc()

# ============================================================================
# PART 5: GET ATTACHMENTS FOR TEST RESULTS
# ============================================================================
print_flush("\n" + "=" * 80)
print_flush("PART 5/5: FETCHING RESULT ATTACHMENTS")
print_flush("=" * 80)

result_attachment_count = 0

try:
    print_flush("\nFetching test runs...")
    
    # Fetch all runs with pagination
    all_runs = []
    offset = 0
    limit = 250
    page = 1
    
    while True:
        print_flush(f"  -> Fetching runs page {page} (offset: {offset})...")
        runs_response = client.send_get(f'get_runs/{SELECTED_PROJECT_ID}&offset={offset}&limit={limit}')
        
        if not runs_response:
            break
        
        runs = runs_response.get('runs', []) if isinstance(runs_response, dict) else runs_response
        print_flush(f"  -> Got {len(runs)} run(s) on this page")
        
        if len(runs) == 0:
            break
        
        all_runs.extend(runs)
        
        # Check for more pages
        if isinstance(runs_response, dict) and '_links' in runs_response:
            if runs_response['_links'].get('next') is None:
                break
        
        if len(runs) < limit:
            break
        
        offset += limit
        page += 1
    
    runs = all_runs
    print_flush(f"Found {len(runs)} total run(s) to process across {page} page(s)")
    
    for run_idx, run in enumerate(runs, 1):
        # Check for pause
        check_pause()
        
        run_name = run.get('name', 'Unknown')
        print_flush(f"\n[Run {run_idx}/{len(runs)}] Processing: {run_name} (ID: {run['id']})")
        
        try:
            # Fetch all tests in this run with pagination
            all_tests = []
            offset = 0
            limit = 250
            test_page = 1
            
            while True:
                tests_response = client.send_get(f'get_tests/{run["id"]}&offset={offset}&limit={limit}')
                if not tests_response:
                    break
                    
                tests = tests_response if isinstance(tests_response, list) else tests_response.get('tests', [])
                
                if len(tests) == 0:
                    break
                
                all_tests.extend(tests)
                
                # Check for more pages
                if isinstance(tests_response, dict) and '_links' in tests_response:
                    if tests_response['_links'].get('next') is None:
                        break
                
                if len(tests) < limit:
                    break
                
                offset += limit
                test_page += 1
            
            tests = all_tests
            if len(tests) == 0:
                print_flush(f"  -> No tests found in this run")
                continue
            
            print_flush(f"  -> Found {len(tests)} test(s) across {test_page} page(s)")
            
            for test_idx, test in enumerate(tests, 1):
                # Check for pause
                check_pause()
                
                # Track statistics
                total_tests_scanned += 1
                
                # Show progress every 50 tests with timing
                if test_idx == 1 or test_idx == len(tests) or test_idx % 50 == 0:
                    elapsed = (datetime.now() - start_time).total_seconds()
                    rate = total_api_requests / elapsed if elapsed > 0 else 0
                    print_flush(f"  -> Checked {test_idx}/{len(tests)} tests... [{int(elapsed)}s elapsed, {rate:.1f} req/s]")
                
                try:
                    # CRITICAL: Get RESULTS for this test - attachments are on RESULTS, not tests!
                    # Results may also be paginated
                    all_results = []
                    result_offset = 0
                    result_limit = 250
                    
                    while True:
                        results_response = client.send_get(f'get_results/{test["id"]}&offset={result_offset}&limit={result_limit}')
                        if not results_response:
                            break
                        
                        results = results_response if isinstance(results_response, list) else results_response.get('results', [])
                        
                        if len(results) == 0:
                            break
                        
                        all_results.extend(results)
                        
                        # Check for more pages
                        if isinstance(results_response, dict) and '_links' in results_response:
                            if results_response['_links'].get('next') is None:
                                break
                        
                        if len(results) < result_limit:
                            break
                        
                        result_offset += result_limit
                    
                    results = all_results
                    if len(results) == 0:
                        continue
                    
                    # Check each result for attachments
                    for result in results:
                        try:
                            # Get attachments for this test (they're stored at test level but associated with results)
                            attachments_response = client.send_get(f'get_attachments_for_test/{test["id"]}')
                            
                            if not attachments_response or 'attachments' not in attachments_response:
                                continue
                            
                            test_attachments = attachments_response['attachments']
                            
                            if len(test_attachments) == 0:
                                continue
                            
                            # Only count/log once per test (not per result)
                            if result == results[0]:
                                tests_with_attachments += 1
                                print_flush(f"  -> Test {test['id']}: Found {len(test_attachments)} attachment(s) ({len(results)} result(s))")
                            
                            # Process each attachment and associate with this result
                            for att in test_attachments:
                                att_filename = att.get('filename', 'unknown')
                                att_id = att.get('id')
                                
                                try:
                                    # Prepare paths - associate with specific result
                                    attachment_url = f"{config['testrail_url']}index.php?/attachments/get/{att_id}"
                                    local_filename = f"{attachments_dir}/result_{result['id']}_{att_filename}"
                                    
                                    # Check if already exists in database AND on filesystem
                                    cursor.execute('SELECT id, local_path FROM attachments WHERE id = ? AND entity_type = ? AND entity_id = ?',
                                                 (att_id, 'result', result['id']))
                                    db_record = cursor.fetchone()
                                    
                                    if db_record and os.path.exists(local_filename):
                                        skipped_count += 1
                                        continue
                                    elif db_record:
                                        print_flush(f"        [RE-DOWNLOAD] In database but file missing: {att_filename}")
                                    
                                    # Download file
                                    download_result = client.send_get(f"get_attachment/{att_id}", local_filename)
                                    
                                    # Verify download
                                    if download_result == local_filename and os.path.exists(local_filename):
                                        file_size = os.path.getsize(local_filename)
                                        if file_size > 0:
                                            # Store in database
                                            cursor.execute(
                                                'INSERT OR REPLACE INTO attachments (id, entity_type, entity_id, filename, size, created_on, user_id, url, local_path) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
                                                (att_id, 'result', result['id'], att_filename, 
                                                 att.get('size'), att.get('created_on'), 
                                                 att.get('user_id'), attachment_url, local_filename)
                                            )
                                            # Commit immediately to prevent data loss
                                            db.commit()
                                            attachment_count += 1
                                            result_attachment_count += 1
                                            print_flush(f"        [OK] {att_filename} ({file_size} bytes) - Total: {attachment_count}")
                                        else:
                                            print_flush(f"        [FAIL] File size is 0: {att_filename}")
                                            failed_count += 1
                                    else:
                                        print_flush(f"        [FAIL] Download failed: {att_filename}")
                                        failed_count += 1
                                        
                                except Exception as e:
                                    print_flush(f"        [ERROR] {att_filename}: {str(e)}")
                                    failed_count += 1
                            
                            # Break after processing attachments (they're the same for all results of this test)
                            break
                            
                        except Exception as e:
                            print_flush(f"     -> Error processing result {result.get('id', 'unknown')}: {e}")
                            continue
                
                except Exception as e:
                    print_flush(f"     -> Error checking attachments for test {test.get('id', 'unknown')}: {e}")
                    
        except Exception as e:
            print_flush(f"  -> Error processing run {run.get('id', 'unknown')}: {e}")
    
    db.commit()
    print_flush(f"\n[OK] Result attachments completed - Downloaded: {result_attachment_count}")
    
except Exception as e:
    print_flush(f"\n[ERROR] Failed to fetch result attachments: {e}")
    traceback.print_exc()

# ============================================================================
# FINAL SUMMARY
# ============================================================================
end_time = datetime.now()
duration = end_time - start_time
duration_seconds = duration.total_seconds()
hours = int(duration_seconds // 3600)
minutes = int((duration_seconds % 3600) // 60)
seconds = int(duration_seconds % 60)

# Calculate requests per second
requests_per_second = total_api_requests / duration_seconds if duration_seconds > 0 else 0

print_flush("\n" + "=" * 80)
print_flush("ATTACHMENT IMPORT SUMMARY")
print_flush("=" * 80)
print_flush(f"")
print_flush(f"TIMING:")
print_flush(f"  Start Time: {start_time.strftime('%Y-%m-%d %H:%M:%S')}")
print_flush(f"  End Time: {end_time.strftime('%Y-%m-%d %H:%M:%S')}")
print_flush(f"  Duration: {hours:02d}:{minutes:02d}:{seconds:02d} ({duration_seconds:.1f} seconds)")
print_flush(f"  Total API Requests: {total_api_requests}")
print_flush(f"  Requests/Second: {requests_per_second:.2f}")
print_flush(f"")
print_flush(f"ENTITY SCANS:")
print_flush(f"  Cases Scanned: {total_cases_scanned}")
print_flush(f"  Cases with Attachments: {cases_with_attachments}")
print_flush(f"  Plans Scanned: {total_plans_scanned}")
print_flush(f"  Plans with Attachments: {plans_with_attachments}")
print_flush(f"  Runs Scanned: {total_runs_scanned}")
print_flush(f"  Runs with Attachments: {runs_with_attachments}")
print_flush(f"  Plan Entries Scanned: {total_plan_entries_scanned}")
print_flush(f"  Plan Entries with Attachments: {plan_entries_with_attachments}")
print_flush(f"  Tests Scanned: {total_tests_scanned}")
print_flush(f"  Tests with Attachments: {tests_with_attachments}")
print_flush(f"")
print_flush(f"ATTACHMENT BREAKDOWN:")
print_flush(f"  From Cases: {attachment_count - plan_attachment_count - run_attachment_count - plan_entry_attachment_count - result_attachment_count}")
print_flush(f"  From Plans: {plan_attachment_count}")
print_flush(f"  From Runs: {run_attachment_count}")
print_flush(f"  From Plan Entries: {plan_entry_attachment_count}")
print_flush(f"  From Results: {result_attachment_count}")
print_flush(f"")
print_flush(f"TOTALS:")
print_flush(f"  Total Downloaded: {attachment_count}")
print_flush(f"  Total Skipped: {skipped_count}")
print_flush(f"  Total Failed: {failed_count}")
print_flush(f"  Storage Location: {os.path.abspath(attachments_dir)}")
print_flush("=" * 80)

db.close()
print_flush("\n[COMPLETE] Attachment import finished!")
