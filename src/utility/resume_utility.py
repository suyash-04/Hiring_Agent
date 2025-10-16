import os
from langchain_community.document_loaders import PyPDFLoader
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload
import io
import re

from src.config.form_config import get_scopes, get_service_account

def get_resume_evaluation_prompt(jd: str, resume:str) -> str:
    with open(os.path.join("src", "prompts", "resume","resume_evaluate.txt"), "r") as f:
        resume_evaluate_prompt = f.read()
    resume_evaluate_prompt = resume_evaluate_prompt.format(jd=jd , resume = resume)

    return resume_evaluate_prompt



def load_pdfs_from_folder(folder_path: str):
    """
    Loads all PDF files in the given folder into a list of documents.

    Args:
        folder_path (str): Path to the folder containing PDF files.

    Returns:
        List: A list of all loaded documents.
    """
    all_docs = []

    # Iterate over all files in the folder
    for filename in os.listdir(folder_path):
        if filename.lower().endswith(".pdf"):
            file_path = os.path.join(folder_path, filename)
            loader = PyPDFLoader(file_path)
            docs = loader.load()
            resume = "\n".join([d.page_content for d in docs])
            all_docs.append(resume)  # add all pages of this PDF to the list

    return all_docs



def download_resume_from_link(drive_link, title):
    """
    Download a file from Google Drive using a share link and save it under {title}/resumes.
    
    Args:
        drive_link (str): Full Google Drive file link from form responses
        title (str): Job title to create folder path
    """
    # Extract file ID from the link
    match = re.search(r'/d/([a-zA-Z0-9_-]+)|id=([a-zA-Z0-9_-]+)', drive_link)
    if not match:
        print(f"❌ Could not extract file ID from link: {drive_link}")
        return
    file_id = match.group(1) if match.group(1) else match.group(2)

    # Authenticate
    creds = service_account.Credentials.from_service_account_file(
        get_service_account(), scopes=get_scopes()
    )
    drive_service = build('drive', 'v3', credentials=creds)

    # Get file metadata to know the name
    file = drive_service.files().get(fileId=file_id, fields="name").execute()
    file_name = file['name']

    # Create folder path: {title}/resumes
    save_folder = os.path.join(title, "resumes")
    os.makedirs(save_folder, exist_ok=True)
    file_path = os.path.join(save_folder, file_name)

    # Download the file
    request = drive_service.files().get_media(fileId=file_id)
    fh = io.FileIO(file_path, 'wb')
    downloader = MediaIoBaseDownload(fh, request)
    done = False
    while not done:
        status, done = downloader.next_chunk()
        if status:
            print(f"Downloading {file_name}: {int(status.progress() * 100)}%")

    print(f"✅ File downloaded: {file_path}")
    return file_path
