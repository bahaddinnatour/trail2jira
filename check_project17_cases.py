"""
Check all cases in Project 17 to find case 114588
"""

from testrail import *
import json
import os

# Load configuration
with open('config.json') as config_file:
    config = json.load(config_file)

# Setup TestRail client
client = APIClient(config['testrail_url'])
client.user = config['testrail_user']
client.password = config['testrail_password']

PROJECT_ID = 17

print("=" * 80)
print("CHECKING ALL CASES IN PROJECT 17")
print("=" * 80)

offset = 0
limit = 250
all_cases = []
page = 1

while True:
    print(f"\nFetching page {page} (offset: {offset})...")
    
    try:
        response = client.send_get(f'get_cases/{PROJECT_ID}&offset={offset}&limit={limit}')
        
        if not response:
            print("No more results")
            break
        
        cases = response if isinstance(response, list) else response.get('cases', [])
        print(f"  Found {len(cases)} cases on this page")
        
        if len(cases) == 0:
            break
        
        all_cases.extend(cases)
        
        # Check if case 114588 is in this batch
        case_ids = [c['id'] for c in cases]
        if 114588 in case_ids:
            print(f"\n  *** FOUND CASE 114588 on page {page}! ***")
            idx = case_ids.index(114588)
            print(f"  Position in page: {idx + 1}/{len(cases)}")
            print(f"  Position overall: {offset + idx + 1}/{offset + len(cases)}")
        
        print(f"  Case ID range: {min(case_ids)} - {max(case_ids)}")
        
        # Check for more results
        if isinstance(response, dict) and '_links' in response:
            if response['_links'].get('next') is None:
                print("  No more pages (next link is None)")
                break
        
        if len(cases) < limit:
            print(f"  Last page (only {len(cases)} cases returned)")
            break
        
        offset += limit
        page += 1
        
    except Exception as e:
        print(f"Error: {e}")
        break

print(f"\n{'=' * 80}")
print(f"TOTAL CASES IN PROJECT 17: {len(all_cases)}")
print(f"{'=' * 80}")

if all_cases:
    all_ids = [c['id'] for c in all_cases]
    print(f"Case ID range: {min(all_ids)} - {max(all_ids)}")
    
    if 114588 in all_ids:
        print(f"\n✓ Case 114588 IS in project 17")
        idx = all_ids.index(114588)
        print(f"  Position: {idx + 1}/{len(all_cases)}")
    else:
        print(f"\n✗ Case 114588 NOT found in project 17")
        print(f"  (Maybe it's in a different project or not accessible)")
