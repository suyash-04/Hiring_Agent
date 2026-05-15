import os 
from src.workflows.jd_workflow import JDWorkflow
from src.workflows.forms_workflow import FormsWorkflow
from src.workflows.response_collection import ResponseWorkflow
from src.workflows.resume_evaluation import Evaluator
from src.workflows.email_workflow import GmailAgent
from src.workflows.get_candidates import InterviewCandidates
from src.workflows.download_resumes import download_resumes
from src.workflows.jd_improvise_workflow import JDImproWorkflow
from src.workflows.fb_post import post_to_facebook

from src.workflows.set_meetings import create_google_meet_event
from src.utility.jd_utility import prepare_final_jd
from src.utility.forms_utility import load_output , store_data , load_file


from src.config.form_config import get_scopes
def ensure_dir(path: str):
    os.makedirs(path, exist_ok=True)



def orchestrate(title: str,
                requirements : any=None,
                company_name :str =None,
                create_jd : bool = False,
                create_form :bool = False,
                count_responses :bool= False,
                jd_improvise : bool = False,
                proceed: bool= False,
                send_interview :bool = False,
                get_details : bool =False,
                post_fb: bool = False):
    ensure_dir(title)
    credential_file = "credentials.json"
    service_account_file = "service_account.json"

    if create_jd:
        jd_create = JDWorkflow()
        output = jd_create.run(title, requirements, company_name)

    output = load_output(title)
    
    if post_fb:
        success = post_to_facebook(output['jd'])
        return success

    if create_form:
        form_create = FormsWorkflow(get_scopes() , credential_file , title)
        form_link = form_create.run_workflow(title, output['jd'])
        prepare_final_jd(title , form_link)
    
    output = load_output(title)
    
    if count_responses:
            collector = ResponseWorkflow(get_scopes(), service_account_file , title)
            responses, total = collector.run()
         

            # if (total == 0):
            #     # improvise_jd = JDImproWorkflow()
            #     # improvise_jd.run(title ,requirements, company_name , output['jd'])
            #     print("No Response")
            
            # else:
            #     ensure_dir(f"{title}/response")
            #     store_data(responses , f"{title}/response/response.json")
            #     proceed = True
            print(f"Total is : {total}")
            return int(total)

    if jd_improvise:
        improvise_jd = JDImproWorkflow()
        improvise_jd.run(title ,requirements, company_name , output['jd'])
    
    if proceed:
        download_resumes(title)
        evaluator = Evaluator(title)
        evaluator.run()
        gmail_agent = GmailAgent(title)
        gmail_agent.run(interview= False)



    if send_interview:
        candidates = InterviewCandidates(title)
        email_list = candidates.run()

        # Create Google Meet event
        create_google_meet_event(title)
            
        # Send emails
        gmail_agent = GmailAgent(title)
        gmail_agent.run(interview=True) 
        return email_list     
         
    if get_details:
        candidates = load_file(f"{title}/candidates/emails.json")
        meeting_details = load_file(f"{title}/interview/meet_details.json")
        return {
            "candidates": candidates,
            "meeting_details": meeting_details
        }
         

if __name__ == "__main__":
    title = "AI Engineer Intern"
    requirements = {
        "Experience": "Fresher or 1 year experience",
        "Skills": ["Python", "Machine Learning", "Deep Learning", "NLP", "Computer Vision"],
        "Education": "B.Tech in Computer Science or related field",
        "Location": "Remote",
        "Job Type": "Full-time",
        "Salary": "Competitive, based on experience and skills"
    }
    company_name = "ABC infotech"
    # orchestrate(title , requirements= {"skill":"python"} , company_name= "ABC" , proceed= True)
    orchestrate(title="AI Engineer Intern",
    requirements={
        "skill": "python"
    }, 
    company_name= "ABC", send_interview= True)