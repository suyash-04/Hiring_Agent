from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
import requests
import os
from src.config.form_config import get_scopes
from src.utility.forms_utility import load_output

def get_folder_id(service, parent_id, folder_name):
    """Return the folder ID for a given name and parent folder."""
    query = f"'{parent_id}' in parents and mimeType='application/vnd.google-apps.folder' and name='{folder_name}'"
    results = service.files().list(q=query, fields="files(id, name)").execute()
    folders = results.get("files", [])
    return folders[0]["id"] if folders else None

def download_resumes_from_drive(title):
    # Authenticate
    flow = InstalledAppFlow.from_client_secrets_file('credentials.json', get_scopes())
    creds = flow.run_local_server(port=0)
    drive_service = build('drive', 'v3', credentials=creds)

    # Step 1: Find root folder ("My Drive")
    root_id = "root"

    # Step 2: Locate "Application Form for {title} (File Responses)"
    app_form_folder_name = f"Application Form for {title} (File Responses)"
    app_form_folder_id = get_folder_id(drive_service, root_id, app_form_folder_name)
    if not app_form_folder_id:
        print(f"❌ Could not find folder: {app_form_folder_name}")
        return

    # Step 3: Locate "Upload Your Resume (File Responses)" inside it
    resume_folder_name = "Upload Your Resume (File Responses)"
    resume_folder_id = get_folder_id(drive_service, app_form_folder_id, resume_folder_name)
    if not resume_folder_id:
        print(f"❌ Could not find subfolder: {resume_folder_name}")
        return

    # Step 4: List all PDF files in the resume folder
    query = f"'{resume_folder_id}' in parents and mimeType='application/pdf'"
    results = drive_service.files().list(q=query, fields="files(id, name)").execute()
    files = results.get("files", [])

    if not files:
        print("❌ No PDF files found in the folder.")
        return

    print(f"📂 Found {len(files)} PDF file(s) in '{resume_folder_name}'.\n")

    # Step 5: Download all files locally
    os.makedirs(f"{title}/resumes", exist_ok=True)
    for file in files:
        file_id = file["id"]
        file_name = file["name"]
        print(f"⬇️  Downloading: {file_name}")

        request = requests.get(
            f"https://www.googleapis.com/drive/v3/files/{file_id}?alt=media",
            headers={"Authorization": f"Bearer {creds.token}"}
        )

        file_path = os.path.join(f"{title}/resumes", file_name)
        with open(file_path, "wb") as f:
            f.write(request.content)
        print(f"✅ Saved: {file_path}\n")


if __name__ == "__main__":
    data = load_output()
    title = data['title']
    download_resumes_from_drive(title)