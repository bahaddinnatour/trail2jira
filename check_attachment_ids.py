"""
Check attachment IDs for the missing cases
"""
import json
from testrail import APIClient

# Load configs
with open('config.json') as f:
    config = json.load(f)

with open('migration_config.json') as f:
    migration_config = json.load(f)

# Setup TestRail client
client = APIClient(config['testrail_url'])
client.user = config['testrail_user']
client.password = config['testrail_password']

# Check the missing cases
missing_cases = [93348, 93349, 93350, 93351, 93352, 93353, 93354, 93355, 93356, 93357, 93358, 93359, 93360]

print("Checking attachment IDs for missing cases:\n")

all_attachment_ids = set()

for case_id in missing_cases:
    try:
        attachments_response = client.send_get(f'get_attachments_for_case/{case_id}')
        
        if attachments_response and 'attachments' in attachments_response:
            attachments = attachments_response['attachments']
            
            for att in attachments:
                att_id = att['id']
                att_filename = att.get('filename', 'unknown')
                all_attachment_ids.add(att_id)
                print(f"Case {case_id}: Attachment ID {att_id} - {att_filename}")
    
    except Exception as e:
        print(f"Case {case_id}: Error - {e}")

print(f"\n{'='*80}")
print(f"SUMMARY")
print(f"{'='*80}")
print(f"Total cases checked: {len(missing_cases)}")
print(f"Unique attachment IDs: {len(all_attachment_ids)}")
print(f"Attachment IDs: {sorted(all_attachment_ids)}")
