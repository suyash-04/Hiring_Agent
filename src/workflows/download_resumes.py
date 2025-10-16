from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload
import os
import io

SERVICE_ACCOUNT_FILE = "service_account.json"
SCOPES = ["https://www.googleapis.com/auth/drive.readonly"]

def get_folder_id_by_name(drive_service, folder_name, parent_id=None):
    query = f"mimeType='application/vnd.google-apps.folder' and name='{folder_name}'"
    if parent_id:
        query += f" and '{parent_id}' in parents"
    results = drive_service.files().list(q=query, fields="files(id, name)").execute()
    folders = results.get('files', [])
    if not folders:
        raise ValueError(f"Folder '{folder_name}' not found.")
    return folders[0]['id']

def download_resumes(job_title):
    creds = service_account.Credentials.from_service_account_file(
        SERVICE_ACCOUNT_FILE, scopes=SCOPES
    )
    drive_service = build('drive', 'v3', credentials=creds)

    folder_name = "Upload Your Resume (File Responses)"  # ✅ correct name
    parent_folder_name = f"Application Form for {job_title} (File Responses)"
    save_folder = f"{job_title}/resumes"

    # Get parent folder ID
    parent_id = get_folder_id_by_name(drive_service, parent_folder_name)

    # Get target folder ID
    folder_id = get_folder_id_by_name(drive_service, folder_name, parent_id)

    os.makedirs(save_folder, exist_ok=True)

    # List all PDFs in folder
    query = f"'{folder_id}' in parents and mimeType='application/pdf'"
    results = drive_service.files().list(q=query, fields="files(id, name)").execute()
    files = results.get('files', [])

    if not files:
        print(f"No PDF files found in folder '{folder_name}'.")
        return

    for file in files:
        file_id = file['id']
        file_name = file['name']
        file_path = os.path.join(save_folder, file_name)

        request = drive_service.files().get_media(fileId=file_id)
        fh = io.FileIO(file_path, 'wb')
        downloader = MediaIoBaseDownload(fh, request)
        done = False
        while not done:
            status, done = downloader.next_chunk()
            if status:
                print(f"Downloading {file_name}: {int(status.progress() * 100)}%")
        print(f"✅ File downloaded: {file_path}")

# # Usage
# download_resumes("AI engineer Trainee")
