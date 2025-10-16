from langchain_community.document_loaders import PyPDFLoader
from src.config.evaluation_config import EvaluationSchema
from src.utility.jd_utility import get_llms
from src.utility.resume_utility import get_resume_evaluation_prompt , load_pdfs_from_folder
from src.utility.forms_utility import load_output , store_data
import os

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
        print("Evaluation Started")
        for resume in self.resume_lists['resume_list']:
            prompt = get_resume_evaluation_prompt(jd , resume)
            evaluation = self.evaluator_llm.invoke(prompt)
            self.evaluations['evaluations'].append(evaluation)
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
    
# if __name__ == "__main__":
#     evaluator = Evaluator()
#     evaluator.run()


    
