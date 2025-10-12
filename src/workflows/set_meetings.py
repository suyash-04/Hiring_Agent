from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from src.utility.forms_utility import load_output,load_file, store_data
from datetime import datetime, timedelta
import pytz
import os 
# Define required scopes
SCOPES = ['https://www.googleapis.com/auth/calendar']

def create_google_meet_event():
    # Authentication flow
    flow = InstalledAppFlow.from_client_secrets_file(
        'gmailcredentials.json', SCOPES)
    creds = flow.run_local_server(port=0)

    service = build('calendar', 'v3', credentials=creds)
    output = load_output()
    emails = load_file(f"{output['title']}/candidates/emails.json")
    kathmandu_tz = pytz.timezone("Asia/Kathmandu")
    start_time = datetime.now(kathmandu_tz).replace(hour=20, minute=0, second=0, microsecond=0) + timedelta(days=5)
    interval_minutes = 30
    total_duration = timedelta(minutes=interval_minutes * len(emails))

    end_time = start_time + total_duration
    # Event body
    event = {
        'summary': f"Interview with {output['company_name']}",
        'description': f"Interview for the {output['title']}",
        'start': {
            'dateTime': start_time.isoformat(),  # adjust time
            'timeZone': 'Asia/Kathmandu',
        },
        'end': {
            'dateTime': end_time.isoformat(),
            'timeZone': 'Asia/Kathmandu',
        },
        'conferenceData': {
            'createRequest': {
                'conferenceSolutionKey': {'type': 'hangoutsMeet'},
                'requestId': 'some-random-id-1234',
            }
        },
        'attendees': [
            {'email': emails},
        ],
    }

    # Insert the event
    event_result = service.events().insert(
        calendarId='primary',
        body=event,
        conferenceDataVersion=1
    ).execute()

    print('Event created:')
    print(f"Title: {event_result['summary']}")
    print(f"Meet Link: {event_result['hangoutLink']}")
    print(f"Event Link: {event_result['htmlLink']}")

    meet_details = {
        'title' :event_result['summary'],
        'meet_link' : event_result['hangoutLink'],
        'event_link' : event_result['htmlLink'],
        'start_time' : start_time.isoformat(),
        'time_interval' : interval_minutes,
        'timeZone': 'Asia/Kathmandu'

    }
    os.makedirs(f"{output['title']}/interview/")
    file_path = f"{output['title']}/interview/meet_details.json"
    store_data(meet_details, file_path)
create_google_meet_event()