


from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.discovery import build
from src.utility.forms_utility import store_data , load_output , format_job_description_for_google_forms , load_file
from src.config.form_config import get_scopes
import json
import os

class ResponseWorkflow:
    def __init__(self, scopes, service_file,title):
        self.scopes = scopes
        self.service_account_file = service_file
        self.title = title
        self.creds = None
        self.drive_service = None
        self.sheets_service= None

    

    def authenticate(self):
        self.creds = service_account.Credentials.from_service_account_file(
            self.service_account_file, scopes=self.scopes
        )

        self.drive_service = build('drive', 'v3', credentials=self.creds)
        self.sheets_service = build('sheets', 'v4', credentials=self.creds)

    def get_sheet_data(self):
        """
        Finds the Google Sheet named '{title} (Responses)',
        retrieves all responses, and returns (responses, total_responses).
        """


        sheet_name = f"Application Form for {self.title} (Responses)"
        query = f"mimeType='application/vnd.google-apps.spreadsheet' and name='{sheet_name}'"
        results = self.drive_service.files().list(q=query, fields="files(id, name)").execute()
        files = results.get("files", [])

        if not files:
            print(f"❌ Could not find Google Sheet: {sheet_name}")
            return [], 0

        sheet_id = files[0]["id"]
        print(f"📄 Found sheet: {sheet_name} ({sheet_id})")

        result = self.sheets_service.spreadsheets().values().get(
            spreadsheetId=sheet_id,
            range="A:Z"
        ).execute()

        values = result.get("values", [])
        if len(values) <= 1:
            print("❌ No responses found yet.")
            return [], 0

        headers = values[0]
        rows = values[1:]

        responses = [dict(zip(headers, row)) for row in rows]
        total_responses = len(responses)

        print(f"✅ Total Responses: {total_responses}")
        return responses, total_responses

    
    def store_responses(self):
        responses,total_responses = self.get_form_responses()
        data = load_output(self.title)
        os.makedirs(f"{data['title']}/responses", exist_ok= True)
        file_path = f"{data['title']}/responses/responses.json"
        store_data(responses, file_path)
        return total_responses
    

    def run(self):
        self.authenticate()
        responses,total_responses = self.get_sheet_data()
        return responses, total_responses



SERVICE_ACCOUNT_FILE = "service_account.json"


# if __name__ == "__main__":
#     form_title = "AI engineer trainee"
#     collector = ResponseWorkflow(get_scopes(), SERVICE_ACCOUNT_FILE , form_title)
#     responses, total = collector.run()
#     print(f"\n📊 Total Responses: {total}")
#     print("📋 Sample Response:")
#     if responses:
#         print(responses[0])
