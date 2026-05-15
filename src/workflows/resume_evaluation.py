from langchain_community.document_loaders import PyPDFLoader
from src.config.evaluation_config import EvaluationSchema
from src.utility.jd_utility import get_llms
from src.utility.resume_utility import get_resume_evaluation_prompt , load_pdfs_from_folder
from src.utility.forms_utility import load_output , store_data
import os
import time

class Evaluator:
    def __init__(self,title):
        self.llm , self.evaluator_llm = get_llms(EvaluationSchema)
        self.resume_lists= {"resume_list":[]}
        self.evaluations = {"evaluations": []}
        self.title = title
    
    def get_resumes(self):
        output = load_output(self.title)
        folder_path = f"{output['title']}/resumes"
        resumes = load_pdfs_from_folder(folder_path)
        self.resume_lists['resume_list'] = resumes
        print(f"Resumes Retrieved :{len(self.resume_lists['resume_list'])}")
    
    def resume_evaluation(self):
        output = load_output(self.title)
        jd = output['jd']
        print(f"Evaluation Started for {len(self.resume_lists['resume_list'])} resumes")
        for i, resume in enumerate(self.resume_lists['resume_list']):
            print(f"Processing resume {i+1}...")
            
            # Simple retry logic with exponential backoff for 429s
            max_retries = 3
            retry_delay = 15
            for attempt in range(max_retries):
                try:
                    prompt = get_resume_evaluation_prompt(jd , resume)
                    evaluation = self.evaluator_llm.invoke(prompt)
                    self.evaluations['evaluations'].append(evaluation)
                    print(f"✅ Resume {i+1} evaluated successfully")
                    break 
                except Exception as e:
                    if "429" in str(e) or "RESOURCE_EXHAUSTED" in str(e):
                        if attempt < max_retries - 1:
                            print(f"⚠️ Rate limit hit. Retrying in {retry_delay}s... (Attempt {attempt + 1}/{max_retries})")
                            time.sleep(retry_delay)
                            retry_delay *= 2  # Exponential backoff
                            continue
                    print(f"❌ Error evaluating resume {i+1}: {str(e)}")
                    raise e
            
            time.sleep(5) # Base delay between resumes
        print("Evaluation completed")

    def store_evaluation(self):
        output = load_output(self.title)
        os.makedirs(f"{output['title']}/evaluations" , exist_ok= True)
        file_path = f"{output['title']}/evaluations/evaluations.json" 
        store_data(self.evaluations , file_path)
    
    def run(self):
        self.get_resumes()
        self.resume_evaluation()
        self.store_evaluation()
    
if __name__ == "__main__":
    evaluator = Evaluator(title= "AI Engineer Intern")
    evaluator.run()


    
