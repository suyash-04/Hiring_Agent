
import os
from src.utility.forms_utility import store_data , load_output

from langchain_google_genai import ChatGoogleGenerativeAI
from src.config.jd_config  import JDStatus 
from dotenv import load_dotenv

load_dotenv()


def get_llms(schema):
    llm = ChatGoogleGenerativeAI(model="gemini-2.5-flash", temperature=0.3)
    structured_llm = llm.with_structured_output(schema)
    return llm , structured_llm


def get_jd_generate_prompt(title: str, requirements: dict , company_name :str , previous_jd : str = None , previous_feedback : str = None) -> str:
    with open(os.path.join("src", "prompts", "jd","jd_generation.txt"), "r") as f:
        jd_generate_prompt = f.read()
    jd_generate_prompt = jd_generate_prompt.format(title=title, requirements=requirements, company_name= company_name, previous_jd=previous_jd if previous_jd else "N/A", previous_feedback=previous_feedback if previous_feedback else "N/A")

    return jd_generate_prompt

def get_jd_improvise_prompt(jd: str, requirements: dict , company_name :str , previous_jd : str = None , previous_feedback : str = None) -> str:
    with open(os.path.join("src", "prompts", "jd","jd_improvise.txt"), "r") as f:
        jd_improvise_prompt = f.read()
    jd_improvise_prompt = jd_improvise_prompt.format(jd=jd , requirements=requirements, company_name= company_name, previous_jd=previous_jd if previous_jd else "N/A", previous_feedback=previous_feedback if previous_feedback else "N/A")

    return jd_improvise_prompt

def get_jd_evaluation_prompt(requirements: dict , job_description : str) -> str:
    with open(os.path.join("src", "prompts", "jd","jd_evaluation.txt"), "r") as f:
        jd_evaluation_prompt = f.read()
    jd_evaluation_prompt = jd_evaluation_prompt.format(requirements=requirements, jd=job_description)

    return jd_evaluation_prompt

def get_jd_feedback_prompt(requirements: dict , job_description : str ) -> str:
    with open(os.path.join("src", "prompts", "jd","jd_feedback.txt"), "r") as f:
        jd_feedback_prompt = f.read()
    jd_feedback_prompt = jd_feedback_prompt.format(requirements=requirements, jd=job_description)

    return jd_feedback_prompt

def prepare_final_jd(title, link):
    link_text = f"\n\nApply at: [Click here to apply]({link})"
    output = load_output(title)
    final_jd = output['jd'] + link_text
    output['jd'] = final_jd
    store_data(output , f"{title}/outputs/final_jd.json")