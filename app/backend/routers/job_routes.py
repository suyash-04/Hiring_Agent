from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from typing import Optional , Dict , Any
from app.backend.utils.orchestrator import run_orchestrator
from src.utility.forms_utility import load_output


router = APIRouter()

class JobRequest(BaseModel):
    title: str
    requirements: Optional[Dict[str, Any]] = None
    company_name: Optional[str] = None

@router.post("/create_job")
def create_job(req :JobRequest):
# def create_job(title , requirements, company_name):
    result = run_orchestrator(req.title, req.requirements , req.company_name,create_jd=True,create_form= True)
    # result = run_orchestrator(title, requirements , company_name , create_jd= True)
    if result["status"] == "error":
        raise HTTPException(status_code=500, detail=result["message"])
    return result

@router.get("/job_output")
def job_output(title: str):
    try:
        output = load_output(title)
        output = output['jd']
        return {"status": "ok", "output": output}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/count_responses")
def count_responses(req: JobRequest):
    try:
    
        # This should always return an integer (total responses)
        result = run_orchestrator(
            req.title,
            req.requirements,
            req.company_name,
            count_responses=True
        )
        print("Total _responses from route" ,result)
        # Handle dict case if run_orchestrator returns {'✅ Total Responses': 1}
        total_responses = result.get('output', 0)

        # Ensure integer
        total_responses = int(total_responses) if isinstance(total_responses, (int, float, str)) and str(total_responses).isdigit() else 0

        return {
            "status": "ok",
            "output": {"response_count": total_responses}
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/proceed")
def proceed(req: JobRequest):
        result = run_orchestrator(
            req.title,
            req.requirements,
            req.company_name,
            proceed= True
        )
        if result["status"] == "error":
                raise HTTPException(status_code=500, detail=result["message"])
        return result

@router.post("/jd_improvise")
def proceed(req: JobRequest):
        result = run_orchestrator(
            req.title,
            req.requirements,
            req.company_name,
            jd_improvise= True
        )
        if result["status"] == "error":
                raise HTTPException(status_code=500, detail=result["message"])
        return result


@router.post("/send_interview")
def send_interview(req: JobRequest):
        result = run_orchestrator(
            req.title,
            req.requirements,
            req.company_name,
            send_interview= True
        )
        print(result)
        if result["status"] == "error":
                raise HTTPException(status_code=500, detail=result["message"])
        return result


@router.post("/get_details")
def get_details(req :JobRequest):
    try:
        result = run_orchestrator(
            req.title,
            req.requirements,
            req.company_name,
            get_details= True
        )
        if result["status"] == "error":
                raise HTTPException(status_code=500, detail=result["message"])
        return result['details']
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))