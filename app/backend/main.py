# app/main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from fastapi.requests import Request

from fastapi.templating import Jinja2Templates
import os


from app.backend.routers.job_routes import router as job_router

app = FastAPI(title="Hiring Workflow API")


# Include routers
app.include_router(job_router, prefix="/api")


# @app.get("/", response_class=HTMLResponse)
# def home(request: Request):
#     return templates.TemplateResponse("index.html", {"request": request})

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)