from src.workflows.response_collection import ResponseWorkflow
from src.config.form_config import get_scopes
from src.utility.run_file import run_python_file
from src.utility.forms_utility import store_data
import argparse
import os

class Response_Status():
    def __init__(self,title):
        self.title = title
    
    def run(self):
        workflow = ResponseWorkflow(get_scopes(), "service_account.json", self.title)
        responses , total_responses = workflow.run()
        data ={}
        print(total_responses)
        if (total_responses == 0):
            run_python_file("src/workflows/jd_improvise_workflow.py", use_module= True,params=["--title",f"{self.title}"])

        else:
            os.makedirs(f"{self.title}/response", exist_ok= True)
            store_data(responses , f"{self.title}/response/response.json")

# if __name__ == "__main__":
#     # parser = argparse.ArgumentParser(description="Run Response Collection Workflow")
#     # parser.add_argument("--title", required=True, help="Job title to process responses for")
#     # args = parser.parse_args()
#     # title = args.title
#     title= "AI engineer trainee"
#     print(f"📋 Running Response Collection for title: {title}")
#     status = Response_Status(title)
#     status.run()