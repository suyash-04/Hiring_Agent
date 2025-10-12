from src.workflows.response_collection import ResponseWorkflow
from src.config.form_config import get_scopes
from src.utility.run_file import run_python_file
if __name__ == "__main__":
    workflow = ResponseWorkflow(get_scopes(), "credentials.json")
    total_responses = workflow.run()
    print(total_responses)
    if (total_responses == 0):
        file_path ="src/workflows/jd_improvise_workflow.py"
        run_python_file(file_path , use_module= True)

    else:
        print("No need to run ")
