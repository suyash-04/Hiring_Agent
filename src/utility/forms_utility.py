import json
import re
 

def load_output(title):
    file_path = f"{title}/outputs/final_jd.json"
    with open(file_path, 'r') as file:
        data = json.load(file)
    return data

def store_data(data ,file_path):  
    with open(file_path, 'w') as file:
        json.dump(data, file, indent=4)
    print(f"Responses saved to {file_path}")


def load_file(filepath):
    with open(filepath , "r") as file:
        data = json.load(file)
    return data 



def format_job_description_for_google_forms(job_description: str) -> str:
    """
    Converts a Markdown-like job description into clean plain text for Google Forms,
    preserving line breaks and spacing, removing symbols like *, **, _.
    """
    text = job_description.strip()

    # Remove bold/italic markers
    text = re.sub(r'\*\*(.*?)\*\*', r'\1', text)
    text = re.sub(r'_(.*?)_', r'\1', text)

    # Replace list markers (*) with bullet or indentation
    text = re.sub(r'^\s*\*\s+', '• ', text, flags=re.MULTILINE)

    # Ensure multiple line breaks are preserved as single empty lines
    text = re.sub(r'\n\s*\n', '\n\n', text)

    return text


