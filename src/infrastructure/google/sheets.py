import requests
import json

_session = requests.Session()

def sync_to_sheets(lead_data, apps_script_url, sync_token=None):
    """
    POSTs a lead object to the Google Apps Script webhook synchronously.
    HTTPS is required for secure transmission.
    """
    if not apps_script_url or not apps_script_url.startswith("https://script.google.com/macros/"):
        return False
        
    try:
        payload = lead_data.copy() if hasattr(lead_data, "copy") else lead_data
        
        # Add sync token to payload for App Script verification
        if sync_token:
            payload["_sync_token"] = sync_token
            
        headers = {"Content-Type": "application/json"}
        # Also keep header for standard practice
        if sync_token:
            headers["Authorization"] = f"Bearer {sync_token}"
            
        response = _session.post(
            apps_script_url, 
            data=json.dumps(payload),
            headers=headers,
            timeout=15,
            allow_redirects=True
        )
        
        # DEBUG: Log response details
        print(f"Sheets sync status: {response.status_code}")
        if response.status_code != 200:
            print(f"Sheets sync failure: {response.text}")
        else:
            # Apps Script might return success message in text
            print(f"Sheets sync response: {response.text[:100]}")
            
        return response.status_code == 200
    except Exception as e:
        print(f"Sheets sync exception: {e}")
        return False
