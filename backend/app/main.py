"""
main.py — FastAPI entry point for Iqra University Timetable Scheduler.
Stack: Python + FastAPI + Uvicorn + NumPy + Pandas + ReportLab + PyJWT
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import APPROVED_ALGORITHMS, CORS_ORIGINS
from app.routers import admin, auth, campus, curriculum, exams, public, teachers, timetable

app = FastAPI(
    title="Iqra University Timetable Scheduler API",
    description="Official REST API powered strictly by CMC 381L approved AI algorithms.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(public.router)
app.include_router(timetable.router)
app.include_router(teachers.router)
app.include_router(curriculum.router)
app.include_router(exams.router)
app.include_router(campus.router)
app.include_router(admin.router)


@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "service": "Iqra University Timetable Portal API",
        "approved_algorithms": list(APPROVED_ALGORITHMS.keys()),
    }
