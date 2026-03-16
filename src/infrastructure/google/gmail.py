import os
import base64
from email.mime.text import MIMEText
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

# If modifying these scopes, delete the file token.json.
SCOPES = ['https://www.googleapis.com/auth/gmail.send']

def get_gmail_service():
    """Shows basic usage of the Gmail API.
    Lists the user's Gmail labels.
    """
    creds = None
    # The file token.json stores the user's access and refresh tokens, and is
    # created automatically when the authorization flow completes for the first
    # time.
    token_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))), "data", "token.json")
    if os.path.exists(token_path):
        creds = Credentials.from_authorized_user_file(token_path, SCOPES)
    # If there are no (valid) credentials available, let the user log in.
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            cred_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))), "resources", "credentials.json")
            flow = InstalledAppFlow.from_client_secrets_file(
                cred_path, SCOPES)
            creds = flow.run_local_server(port=0)
        # Save the credentials for the next run
        with open(token_path, 'w') as token:
            token.write(creds.to_json())

    service = build('gmail', 'v1', credentials=creds)
    return service

def send_email_background(to_address, subject, body_text):
    try:
        service = get_gmail_service()
        
        message = MIMEText(body_text)
        message['to'] = to_address
        message['subject'] = subject
        
        # Encode the message in base64 URL safe
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
        body = {'raw': raw}
        
        # Call the Gmail API to send the message
        sent_message = service.users().messages().send(userId="me", body=body).execute()
        return True, sent_message['id']
    except Exception as e:
        return False, str(e)

def is_authenticated():
    """Verify if the token file exists."""
    token_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))), "data", "token.json")
    return os.path.exists(token_path)

if __name__ == '__main__':
    print("Initiating Gmail Authentication Setup...")
    
    cred_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))), "resources", "credentials.json")
    if not os.path.exists(cred_path):
        print(f"ERROR: credentials.json not found at {cred_path}")
        print("Please download it from Google Cloud Console and save it there.")
    else:
        try:
            get_gmail_service()
            print("\n✅ SUCCESS: Authentication complete! 'token.json' has been created.")
            print("You can now send emails in the background.")
        except Exception as e:
            print(f"\n❌ ERROR: Authentication failed: {e}")
