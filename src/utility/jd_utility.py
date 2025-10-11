
import os


from langchain_google_genai import ChatGoogleGenerativeAI
from src.config.jd_config  import JDStatus 
from dotenv import load_dotenv

load_dotenv()

llm = ChatGoogleGenerativeAI(model="gemini-2.5-flash", temperature=0.3)

def get_llms():
    llm = ChatGoogleGenerativeAI(model="gemini-2.5-flash", temperature=0.3)
    evaluator_llm = llm.with_structured_output(JDStatus)
    return llm , evaluator_llm


def get_jd_generate_prompt(title: str, requirements: dict , previous_jd : str = None , previous_feedback : str = None) -> str:
    with open(os.path.join("src", "prompts", "jd","jd_generation.txt"), "r") as f:
        jd_generate_prompt = f.read()
    jd_generate_prompt = jd_generate_prompt.format(title=title, requirements=requirements, previous_jd=previous_jd if previous_jd else "N/A", previous_feedback=previous_feedback if previous_feedback else "N/A")

    return jd_generate_prompt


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

