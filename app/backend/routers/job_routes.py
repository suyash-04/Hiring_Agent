from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
import json
from typing import Optional, Dict, Any, List, Union
from starlette.concurrency import run_in_threadpool
from app.backend.utils.orchestrator import run_orchestrator
from src.utility.forms_utility import load_output

router = APIRouter()

class JobRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=100)
    requirements: Optional[Union[Dict[str, Any], str]] = None
    company_name: Optional[str] = Field(None, min_length=2, max_length=100)
    thread_id: Optional[str] = None

@router.get("/threads")
async def get_threads(request: Request):
    db = request.app.state.db
    threads = await run_in_threadpool(db.get_all_threads)
    return {"status": "ok", "threads": threads}

@router.get("/thread/{thread_id}")
async def get_thread_details(thread_id: str, request: Request):
    db = request.app.state.db
    thread = await run_in_threadpool(db.get_thread, thread_id)
    if not thread:
        raise HTTPException(status_code=404, detail="Thread not found")

    data = await run_in_threadpool(db.get_all_thread_data, thread_id)
    return {"status": "ok", "thread": thread, "data": data}

@router.delete("/thread/{thread_id}")
async def delete_thread(thread_id: str, request: Request):
    db = request.app.state.db
    await run_in_threadpool(db.delete_thread, thread_id)
    return {"status": "ok", "message": "Thread deleted successfully"}

@router.post("/create_job")
async def create_job(req: JobRequest, request: Request):
    db = request.app.state.db

    # Generate or use existing thread_id
    thread_id = req.thread_id or db.generate_thread_id()

    # Store initial thread info
    if not req.thread_id:
        await run_in_threadpool(
            db.create_thread, 
            thread_id, 
            title=req.title, 
            job_title=req.title, 
            company_name=req.company_name
        )

    # Save requirements to database
    if req.requirements:
        requirements_json = json.dumps(req.requirements)
        await run_in_threadpool(db.save_thread_data, thread_id, "requirements", requirements_json)

    # Run orchestrator in a thread pool to avoid blocking the event loop
    result = await run_in_threadpool(
        run_orchestrator, 
        req.title, 
        req.requirements, 
        req.company_name, 
        create_jd=True, 
        create_form=True
    )

    if result["status"] == "error":
        raise HTTPException(status_code=500, detail=result["message"])

    # Save JD to database
    try:
        output = await run_in_threadpool(load_output, req.title)
        await run_in_threadpool(db.save_thread_data, thread_id, "jd", output['jd'])
        result["thread_id"] = thread_id
    except Exception as e:
        print(f"Error saving JD to database: {e}")
        pass

    return result

@router.get("/job_output")
async def job_output(title: str, thread_id: Optional[str] = None, request: Request = None):
    if thread_id and request:
        db = request.app.state.db
        jd = await run_in_threadpool(db.get_thread_data, thread_id, "jd")
        if jd:
            return {"status": "ok", "output": jd}

    try:
        output = await run_in_threadpool(load_output, title)
        jd_text = output['jd']
        return {"status": "ok", "output": jd_text}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/count_responses")
async def count_responses(req: JobRequest, request: Request):
    try:
        result = await run_in_threadpool(
            run_orchestrator,
            req.title,
            req.requirements,
            req.company_name,
            count_responses=True
        )

        total_responses = result.get('output', 0)
        total_responses = int(total_responses) if isinstance(total_responses, (int, float, str)) and str(total_responses).isdigit() else 0

        # Save response count to database if thread_id exists
        if req.thread_id:
            db = request.app.state.db
            await run_in_threadpool(db.save_thread_data, req.thread_id, "response_count", str(total_responses))

        return {
            "status": "ok",
            "output": {"response_count": total_responses}
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/proceed")
async def proceed(req: JobRequest, request: Request):
    result = await run_in_threadpool(
        run_orchestrator,
        req.title,
        req.requirements,
        req.company_name,
        proceed=True
    )
    if result["status"] == "error":
        raise HTTPException(status_code=500, detail=result["message"])

    if req.thread_id:
        db = request.app.state.db
        await run_in_threadpool(db.save_thread_data, req.thread_id, "stage", "EVALUATION")

    return result

@router.post("/jd_improvise")
async def improvise_jd(req: JobRequest, request: Request):
    result = await run_in_threadpool(
        run_orchestrator,
        req.title,
        req.requirements,
        req.company_name,
        jd_improvise=True
    )
    if result["status"] == "error":
        raise HTTPException(status_code=500, detail=result["message"])

    # Update JD in database
    try:
        output = await run_in_threadpool(load_output, req.title)
        if req.thread_id:
            db = request.app.state.db
            await run_in_threadpool(db.save_thread_data, req.thread_id, "jd", output['jd'])
    except Exception as e:
        print(f"Error updating JD: {e}")
        pass

    return result

@router.post("/post_fb")
async def post_fb(req: JobRequest, request: Request):
    result = await run_in_threadpool(
        run_orchestrator,
        req.title,
        req.requirements,
        req.company_name,
        post_fb=True
    )
    if result["status"] == "error":
        raise HTTPException(status_code=500, detail=result["message"])
    return result

@router.post("/send_interview")
async def send_interview(req: JobRequest, request: Request):
    result = await run_in_threadpool(
        run_orchestrator,
        req.title,
        req.requirements,
        req.company_name,
        send_interview=True
    )

    if result["status"] == "error":
        raise HTTPException(status_code=500, detail=result["message"])

    if req.thread_id:
        db = request.app.state.db
        await run_in_threadpool(db.save_thread_data, req.thread_id, "stage", "INTERVIEW")

    return result

@router.post("/get_details")
async def get_details(req: JobRequest, request: Request):
    try:
        result = await run_in_threadpool(
            run_orchestrator,
            req.title,
            req.requirements,
            req.company_name,
            get_details=True
        )
        if result["status"] == "error":
            raise HTTPException(status_code=500, detail=result["message"])

        details = result.get('details', {})
        if req.thread_id:
            db = request.app.state.db
            candidates_json = json.dumps(details.get('candidates', []))
            meeting_json = json.dumps(details.get('meeting_details', {}))
            await run_in_threadpool(db.save_thread_data, req.thread_id, "candidates", candidates_json)
            await run_in_threadpool(db.save_thread_data, req.thread_id, "meeting_details", meeting_json)

        return details
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))