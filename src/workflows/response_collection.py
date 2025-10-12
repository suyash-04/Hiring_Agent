from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from src.utility.forms_utility import store_data , load_output , format_job_description_for_google_forms , load_file
from src.config.form_config import get_scopes
import json
import os

class ResponseWorkflow:
    def __init__(self, scopes, credentials_file):
        self.scopes = scopes
        self.credentials_file = credentials_file
        self.link = None
        self.form_id = None
        self.creds = None
        self.service = None

    def get_form_details(self):
        data = load_output()
        file_path = f"{data['title']}/form_details/details.json"
        details = load_file(file_path)
        self.link = details['link']
        self.form_id = details['form_id']


    def authenticate(self):
        flow = InstalledAppFlow.from_client_secrets_file(
            self.credentials_file, self.scopes)
        self.creds = flow.run_local_server(port=0)
        self.service = build('forms', 'v1', credentials=self.creds)
    
    def get_form_responses(self):
        if not self.form_id:
            raise ValueError("Form ID is not set. Create a form first.")

        self.authenticate()
        responses = self.service.forms().responses().list(formId=self.form_id).execute()
        if 'responses' not in responses:
            print("❌ No responses yet.")
            return [],0

        total_responses = len(responses['responses'])
        print(f"✅ Total Responses: {total_responses}")
        return responses, total_responses
    
    def store_responses(self):
        responses,total_responses = self.get_form_responses()
        data = load_output()
        data['total_responses']= total_responses
        os.makedirs(f"{data['title']}/responses", exist_ok= True)
        file_path = f"{data['title']}/responses/responses.json"
        store_data(responses, file_path)
        return total_responses
    

    def run(self):
        self.authenticate()
        self.get_form_details()
        responses,total_responses = self.get_form_responses()
        return total_responses
if __name__ == "__main__":
    worflow = ResponseWorkflow(get_scopes(), "credentials.json")
    worflow.run()