import os
from langchain.document_loaders import PyPDFLoader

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