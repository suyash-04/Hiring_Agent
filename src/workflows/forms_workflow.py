from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from src.utility.forms_utility import store_data, load_output , format_job_description_for_google_forms
from src.config.form_config import get_scopes
import os

class FormsWorkflow:
    def __init__(self, scopes, credentials_file):
        self.scopes = scopes
        self.credentials_file = credentials_file
        self.link = None
        self.form_id = None
        self.creds = None
        self.service = None

    
    def authenticate(self):
        flow = InstalledAppFlow.from_client_secrets_file(
            self.credentials_file, self.scopes)
        self.creds = flow.run_local_server(port=0)
        self.service = build('forms', 'v1', credentials=self.creds)
       

    def create_form(self,job_role , job_description : None):

        self.authenticate()
            # Step 1: Create form (title only)
        form_body = {
            "info": {"title": f"Application Form for {job_role}"}
        }
        form = self.service.forms().create(body=form_body).execute()
        form_id = form["formId"]

        # Step 2: Add description and fields
        requests = []
        job_description = format_job_description_for_google_forms(job_description)
        if job_description:
            requests.append({
                "updateFormInfo": {
                    "info": {"description": job_description},
                    "updateMask": "description"
                }
            })

        # Add candidate info fields
    
        requests.extend([
            {"createItem": {"item": {"title": "Full Name", "questionItem": {"question": {"required": True, "textQuestion": {}}}}, "location": {"index": 0}}},
            {"createItem": {"item": {"title": "Email Address", "questionItem": {"question": {"required": True, "textQuestion": {}}}}, "location": {"index": 1}}},
            {"createItem": {"item": {"title": "Phone Number", "questionItem": {"question": {"required": True, "textQuestion": {}}}}, "location": {"index": 2}}},
            {"createItem": {"item": {"title": "Address / City / Country", "questionItem": {"question": {"required": True, "textQuestion": {}}}}, "location": {"index": 3}}},
            {"createItem": {"item": {"title": "LinkedIn / Portfolio / GitHub (Optional)", "questionItem": {"question": {"required": False, "textQuestion": {}}}}, "location": {"index": 4}}},
            
        
        ])

    
        self.service.forms().batchUpdate(formId=form_id, body={"requests": requests}).execute()
        self.form_id = form_id
        self.link = f"https://docs.google.com/forms/d/{form_id}/edit"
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
        details = {"link" : self.link, "form_id": self.form_id}
        data = load_output()
        os.makedirs(f"{data['title']}/form_details/" , exist_ok= True)
        file_path = f"{data['title']}/form_details/details.json"
        store_data(details, file_path)
        print ("details uploaded")

    def run_workflow(self, job_role, job_description=None):
        print("🔧 Creating Google Form...")
        form_link= self.create_form(job_role, job_description)
        print(f"\n✅ Form created! Edit it here: {form_link}\n")

        self.add_upload_content()
        self.store_form_details()



if __name__ == "__main__":
    worflow = FormsWorkflow(get_scopes(), "credentials.json")
    data = load_output()
    worflow.run_workflow(data['title'], data['jd'])
    