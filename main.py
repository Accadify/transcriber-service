import os
import shutil
import tempfile
import uuid

from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, UploadFile

from schemas import (
    JobCreateResponse,
    JobStatusResponse,
    TranscriptResponse,
)
from transcriber import transcribe_file

app = FastAPI(title="Lecture Transcription Service")

ALLOWED_EXTENSIONS = {".mp3", ".wav", ".m4a", ".mp4", ".mov", ".webm"}

jobs: dict[str, dict] = {}


def _validate_extension(filename: str) -> str:
    extension = os.path.splitext(filename)[1].lower()
    if extension not in ALLOWED_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_EXTENSIONS))
        raise HTTPException(
            status_code=400,
            detail=(
                f"Unsupported file type '{extension or filename}'. "
                f"Allowed extensions: {allowed}."
            ),
        )
    return extension


def _save_upload(file: UploadFile, suffix: str) -> str:
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        shutil.copyfileobj(file.file, tmp)
        return tmp.name


def run_transcription_job(job_id: str, lecture_id: str, temp_path: str) -> None:
    jobs[job_id]["status"] = "processing"
    try:
        full_text, segments = transcribe_file(temp_path)
        jobs[job_id]["result"] = TranscriptResponse(
            lecture_id=lecture_id,
            full_text=full_text,
            segments=segments,
        )
        jobs[job_id]["status"] = "completed"
    except Exception as e:
        jobs[job_id]["error"] = str(e)
        jobs[job_id]["status"] = "failed"
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/transcribe", response_model=TranscriptResponse)
def transcribe(
    lecture_id: str = Form(...),
    file: UploadFile = File(...),
) -> TranscriptResponse:
    extension = _validate_extension(file.filename or "")
    temp_path = _save_upload(file, extension)

    try:
        full_text, segments = transcribe_file(temp_path)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)

    return TranscriptResponse(
        lecture_id=lecture_id,
        full_text=full_text,
        segments=segments,
    )


@app.post("/jobs", response_model=JobCreateResponse)
def create_job(
    background_tasks: BackgroundTasks,
    lecture_id: str = Form(...),
    file: UploadFile = File(...),
) -> JobCreateResponse:
    extension = _validate_extension(file.filename or "")
    temp_path = _save_upload(file, extension)

    job_id = str(uuid.uuid4())
    jobs[job_id] = {"status": "queued", "result": None, "error": None}
    background_tasks.add_task(run_transcription_job, job_id, lecture_id, temp_path)

    return JobCreateResponse(job_id=job_id, status="queued")


@app.get("/jobs/{job_id}", response_model=JobStatusResponse)
def get_job(job_id: str) -> JobStatusResponse:
    job = jobs.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")

    return JobStatusResponse(job_id=job_id, **job)
