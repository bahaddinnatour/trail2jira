"""
Test Attachment Download for a Specific Case
This script tests the download functionality with case ID 114588
"""

from testrail import *
import json
import os
import sys

# Load configuration
with open('config.json') as config_file:
    config = json.load(config_file)

# Setup TestRail client
client = APIClient(config['testrail_url'])
client.user = config['testrail_user']
client.password = config['testrail_password']

# Check for proxy settings
if 'HTTP_PROXY' in os.environ or 'HTTPS_PROXY' in os.environ:
    client.proxies = {
        'http': os.environ.get('HTTP_PROXY'),
        'https': os.environ.get('HTTPS_PROXY')
    }
    print(f"Using proxy settings from environment variables")

# Create attachments directory
attachments_dir = 'attachments'
os.makedirs(attachments_dir, exist_ok=True)
print(f"Attachments directory: {os.path.abspath(attachments_dir)}\n")

# Test case ID (from your curl test)
TEST_CASE_ID = 114588

print("=" * 80)
print(f"TESTING ATTACHMENT DOWNLOAD FOR CASE ID: {TEST_CASE_ID}")
print("=" * 80)

try:
    # Step 1: Get attachments for the case
    print(f"\n1. Fetching attachments for case {TEST_CASE_ID}...")
    api_call = f'get_attachments_for_case/{TEST_CASE_ID}'
    print(f"   API Call: {api_call}")
    
    attachments_response = client.send_get(api_call)
    
    print(f"\n2. Response details:")
    print(f"   Type: {type(attachments_response)}")
    print(f"   Content: {attachments_response}")
    
    if not attachments_response:
        print("\n[ERROR] Empty or None response!")
        sys.exit(1)
    
    if not isinstance(attachments_response, dict):
        print(f"\n[ERROR] Response is not a dictionary!")
        sys.exit(1)
    
    if 'attachments' not in attachments_response:
        print(f"\n[ERROR] No 'attachments' key in response!")
        print(f"   Available keys: {list(attachments_response.keys())}")
        sys.exit(1)
    
    attachments = attachments_response['attachments']
    print(f"\n3. Found {len(attachments)} attachment(s)")
    
    if len(attachments) == 0:
        print("\n[WARNING] Case has no attachments!")
        sys.exit(0)
    
    # Display attachment details
    for idx, att in enumerate(attachments, 1):
        print(f"\n   Attachment {idx}:")
        print(f"     ID: {att.get('id')}")
        print(f"     Filename: {att.get('filename')}")
        print(f"     Size: {att.get('size')} bytes")
        print(f"     Created: {att.get('created_on')}")
        print(f"     User ID: {att.get('user_id')}")
    
    # Step 2: Download each attachment
    print(f"\n4. Downloading attachments...")
    
    for idx, att in enumerate(attachments, 1):
        att_id = att.get('id')
        att_filename = att.get('filename', 'unknown')
        
        print(f"\n   [{idx}/{len(attachments)}] Downloading: {att_filename}")
        print(f"   Attachment ID: {att_id}")
        
        # Prepare download
        local_filename = f"{attachments_dir}/test_case_{TEST_CASE_ID}_{att_filename}"
        print(f"   Local path: {local_filename}")
        
        try:
            # Download file
            print(f"   Calling: get_attachment/{att_id}")
            result = client.send_get(f"get_attachment/{att_id}", local_filename)
            
            print(f"   Download result: {result}")
            
            # Verify download
            if os.path.exists(local_filename):
                file_size = os.path.getsize(local_filename)
                print(f"   [SUCCESS] File saved!")
                print(f"   File size: {file_size} bytes")
                
                if file_size == 0:
                    print(f"   [WARNING] File is empty (0 bytes)!")
                elif file_size != att.get('size', 0):
                    print(f"   [WARNING] File size mismatch! Expected: {att.get('size')}, Got: {file_size}")
                else:
                    print(f"   [OK] File size matches expected size")
            else:
                print(f"   [FAILED] File was not created at expected path")
                
        except Exception as e:
            print(f"   [ERROR] Download failed: {e}")
            import traceback
            traceback.print_exc()
    
    # Step 3: List downloaded files
    print(f"\n5. Listing all files in attachments directory:")
    if os.path.exists(attachments_dir):
        files = os.listdir(attachments_dir)
        if files:
            for f in files:
                full_path = os.path.join(attachments_dir, f)
                size = os.path.getsize(full_path)
                print(f"   - {f} ({size} bytes)")
        else:
            print("   [WARNING] Directory is empty!")
    else:
        print("   [ERROR] Attachments directory doesn't exist!")
    
    print("\n" + "=" * 80)
    print("TEST COMPLETE")
    print("=" * 80)
    
except Exception as e:
    print(f"\n[ERROR] Test failed: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
