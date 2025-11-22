from googleapiclient.discovery import build
from langchain_community.tools.gmail.utils import get_gmail_credentials, build_resource_service
import base64
from src.utility.interview_utility import extract_email_address
from src.utility.forms_utility import store_data,load_output
import os 

class InterviewCandidates:
    def __init__(self,title):
        self.email_list = []
        self.title = title

        
    def get_emails_with_subject_ready_for_interview(self):
        """Retrieve emails from Gmail with subject 'Ready for Interview'."""
        # Authenticate using your existing Gmail credentials setup
        credentials = get_gmail_credentials(
            token_file="token.json",
            scopes=["https://mail.google.com/"],
            client_secrets_file="gmailcredentials.json",
        )
        service = build_resource_service(credentials=credentials)

        # Gmail search query
        query = 'subject:"Ready for Interview"'

        # List matching messages
        results = service.users().messages().list(userId="me", q=query).execute()
        messages = results.get("messages", [])

        if not messages:
            print("❌ No emails found with subject 'Ready for Interview'.")
            return []

        print(f"📨 Found {len(messages)} email(s) with subject 'Ready for Interview':\n")

        for msg in messages:
            msg_data = service.users().messages().get(userId="me", id=msg["id"], format="full").execute()
            headers = msg_data.get("payload", {}).get("headers", [])

        
            sender = next((h["value"] for h in headers if h["name"] == "From"), "")
            email = extract_email_address(sender)
            self.email_list.append(email)
        
    def store_emails(self):
        output = load_output(self.title)
        os.makedirs(f"{output['title']}/candidates/",exist_ok= True)
        store_data(self.email_list , f"{output['title']}/candidates/emails.json")


    def run(self):
        self.get_emails_with_subject_ready_for_interview()
        self.store_emails()
        return self.email_list

if __name__ == "__main__":
    candidates = InterviewCandidates(title = "AI Engineer Intern")
    emails = candidates.run()
    print(emails)