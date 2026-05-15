from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from src.utility.forms_utility import load_output,load_file, store_data
from datetime import datetime, timedelta
import pytz
import os 

# Define required scopes
SCOPES = ['https://www.googleapis.com/auth/calendar']

def create_google_meet_event(title):
    # Authentication flow
    creds = None
    # The file token_calendar.json stores the user's access and refresh tokens, and is
    # created automatically when the authorization flow completes for the first time.
    token_path = 'token_calendar.json'
    if os.path.exists(token_path):
        creds = Credentials.from_authorized_user_file(token_path, SCOPES)
    
    # If there are no (valid) credentials available, let the user log in.
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            from google.auth.transport.requests import Request
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                'gmailcredentials.json', SCOPES)
            creds = flow.run_local_server(port=0)
        # Save the credentials for the next run
        with open(token_path, 'w') as token:
            token.write(creds.to_json())

    service = build('calendar', 'v3', credentials=creds)
    output = load_output(title)
    emails = load_file(f"{output['title']}/candidates/emails.json")
    kathmandu_tz = pytz.timezone("Asia/Kathmandu")
    start_time = datetime.now(kathmandu_tz).replace(hour=20, minute=0, second=0, microsecond=0) + timedelta(days=5)
    interval_minutes = 30
    total_duration = timedelta(minutes=interval_minutes * len(emails))

    end_time = start_time + total_duration
    
    # Correct attendees format
    attendees = [{'email': email} for email in emails]
    
    # Event body
    event = {
        'summary': f"Interview with {output['company_name']}",
        'description': f"Interview for the {output['title']}",
        'start': {
            'dateTime': start_time.isoformat(),
            'timeZone': 'Asia/Kathmandu',
        },
        'end': {
            'dateTime': end_time.isoformat(),
            'timeZone': 'Asia/Kathmandu',
        },
        'conferenceData': {
            'createRequest': {
                'conferenceSolutionKey': {'type': 'hangoutsMeet'},
                'requestId': f"req-{title}-{int(datetime.now().timestamp())}",
            }
        },
        'attendees': attendees,
    }

    # Insert the event
    event_result = service.events().insert(
        calendarId='primary',
        body=event,
        conferenceDataVersion=1
    ).execute()

    print('Event created:')
    print(f"Title: {event_result['summary']}")
    print(f"Meet Link: {event_result.get('hangoutLink')}")
    print(f"Event Link: {event_result.get('htmlLink')}")

    meet_details = {
        'title' :event_result['summary'],
        'meet_link' : event_result.get('hangoutLink'),
        'event_link' : event_result.get('htmlLink'),
        'start_time' : start_time.isoformat(),
        'time_interval' : interval_minutes,
        'timeZone': 'Asia/Kathmandu'
    }
    os.makedirs(f"{output['title']}/interview/",exist_ok= True)
    file_path = f"{output['title']}/interview/meet_details.json"
    store_data(meet_details, file_path)
