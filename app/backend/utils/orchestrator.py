from src.pipeline.orchestrator1 import orchestrate
from src.utility.forms_utility import load_output
def run_orchestrator(title: str,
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
    """Wrapper for orchestrate() to handle exceptions and output."""
    result = {"status": "ok"}
    try:
        output = orchestrate(
            title=title,
            requirements=requirements,
            company_name=company_name,
            create_jd=create_jd,
            create_form=create_form,
            count_responses=count_responses,
            jd_improvise= jd_improvise,
            proceed=proceed,
            send_interview=send_interview,
            get_details=get_details,
            post_fb=post_fb
        )
        if count_responses:
            result["output"] = output
        
        if send_interview:
            result['email_list'] = output
        if get_details:
            result['details'] = output
        if post_fb:
            result['posted'] = output
    except Exception as e:
        result = {"status": "error", "message": str(e)}
    return result