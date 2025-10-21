
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from src.utility.forms_utility import store_data, load_output, format_job_description_for_google_forms
from src.config.form_config import get_scopes
import os

class FormsWorkflow:
    def __init__(self, scopes, credentials_file, title):
        self.scopes = scopes
        self.credentials_file = credentials_file
        self.title = title
        self.link = None
        self.form_id = None
        self.creds = None
        self.forms_service = None
        self.drive_service = None

    def authenticate(self):
        flow = InstalledAppFlow.from_client_secrets_file(self.credentials_file, self.scopes)
        self.creds = flow.run_local_server(port=0)
        self.forms_service = build('forms', 'v1', credentials=self.creds)
        self.drive_service = build('drive', 'v3', credentials=self.creds)

    def create_folder_if_not_exists(self):
        """Check if folder with self.title exists, if not, create it."""
        query = f"mimeType='application/vnd.google-apps.folder' and name='{self.title}' and 'root' in parents"
        result = self.drive_service.files().list(q=query, fields="files(id, name)").execute()
        files = result.get("files", [])
        if files:
            return files[0]["id"]
        else:
            folder_metadata = {
                "name": self.title,
                "mimeType": "application/vnd.google-apps.folder"
            }
            folder = self.drive_service.files().create(body=folder_metadata, fields="id").execute()
            return folder["id"]

    def create_form(self, job_role, job_description=None):
        self.authenticate()

        # Step 1: Create Google Form
        form_body = {"info": {"title": f"Application Form for {job_role}"}}
        form = self.forms_service.forms().create(body=form_body).execute()
        self.form_id = form["formId"]
        self.link = f"https://docs.google.com/forms/d/{self.form_id}/edit"

        # Step 2: Add description and candidate info fields
        requests = []
        if job_description:
            job_description = format_job_description_for_google_forms(job_description)
            requests.append({
                "updateFormInfo": {
                    "info": {"description": job_description},
                    "updateMask": "description"
                }
            })
        requests.extend([
            {"createItem": {"item": {"title": "Full Name", "questionItem": {"question": {"required": True, "textQuestion": {}}}}, "location": {"index": 0}}},
            {"createItem": {"item": {"title": "Email Address", "questionItem": {"question": {"required": True, "textQuestion": {}}}}, "location": {"index": 1}}},
            {"createItem": {"item": {"title": "Phone Number", "questionItem": {"question": {"required": True, "textQuestion": {}}}}, "location": {"index": 2}}},
        ])
        self.forms_service.forms().batchUpdate(formId=self.form_id, body={"requests": requests}).execute()

        print(f"\n✅ Form created! Edit it here: {self.link}\n")
        return self.link

   

    def add_upload_content(self):
        print("\n\nUpload content functionality to be implemented.\n")
        print("This requires manual setup due to Google Forms limitations.\n")
        print(f"Please visit the form link to add file upload fields: {self.link}\n")

        response = ""
        while(response != "done"):
            response = input("Type 'done' when you have finished setting up the form: ")
        
        print("Form setup complete.\n")
        return
    
    def store_form_details(self):
        details = {"link": self.link, "form_id": self.form_id, "title": f"Application Form for {self.title}"}
        data = load_output(self.title)
        os.makedirs(f"{data['title']}/form_details/", exist_ok=True)
        file_path = f"{data['title']}/form_details/details.json"
        store_data(details, file_path)
        print("✅ Form details saved")

    def run_workflow(self, job_role, job_description=None):
        self.create_form(job_role, job_description)
        # self.add_upload_content()
     
        self.store_form_details()
        return self.link


# if __name__ == "__main__":
#     title = "AI engineer trainee"
#     workflow = FormsWorkflow(get_scopes(), "credentials.json", title)
#     data = load_output(title)
#     workflow.run_workflow(data['title'], data['jd'])


 