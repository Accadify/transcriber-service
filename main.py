# FastAPI entrypoint for the transcription microservice.
# Two ways to transcribe: POST /transcribe (blocks until done, fine for short
# clips) and POST /jobs + GET /jobs/{job_id} (background job, recommended for
# 45-60 minute lectures so the HTTP request does not time out).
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

# Only these file extensions are accepted (compared case-insensitively).
ALLOWED_EXTENSIONS = {".mp3", ".wav", ".m4a", ".mp4", ".mov", ".webm"}

# In-memory job store: {job_id: {"status", "result", "error"}}.
# NOTE: process-local, so jobs are lost on restart and not shared across workers.
jobs: dict[str, dict] = {}


def _validate_extension(filename: str) -> str:
    """Return the lowercase extension, or raise HTTP 400 if it is not allowed."""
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
    """Write the uploaded file to a temp file on disk and return its path.

    delete=False keeps the file after the 'with' block closes; the caller is
    responsible for deleting it (all callers do so in a finally block).
    """
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        shutil.copyfileobj(file.file, tmp)
        return tmp.name


def run_transcription_job(job_id: str, lecture_id: str, temp_path: str) -> None:
    """Background worker for POST /jobs: transcribe, store the result, clean up.

    Runs after the HTTP response has already been sent to the client.
    """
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
        # Store the error so GET /jobs/{job_id} can report it, rather than crashing.
        jobs[job_id]["error"] = str(e)
        jobs[job_id]["status"] = "failed"
    finally:
        # Always remove the temp upload, whether transcription succeeded or failed.
        if os.path.exists(temp_path):
            os.remove(temp_path)


@app.get("/health")
def health() -> dict[str, str]:
    """Simple liveness check -> {"status": "ok"}."""
    return {"status": "ok"}


# Synchronous route (def, not async def): FastAPI runs it in a worker thread,
# so the blocking AssemblyAI call does not freeze the event loop.
@app.post("/transcribe", response_model=TranscriptResponse)
def transcribe(
    lecture_id: str = Form(...),
    file: UploadFile = File(...),
) -> TranscriptResponse:
    """Transcribe a short clip synchronously and return the full transcript."""
    # 1. Reject unsupported extensions before touching disk.
    extension = _validate_extension(file.filename or "")
    # 2. Save the multipart upload to a temp file (AssemblyAI needs a file path).
    temp_path = _save_upload(file, extension)

    try:
        # 3. Call AssemblyAI (blocking).
        full_text, segments = transcribe_file(temp_path)
    except Exception as e:
        # 4. Surface transcription failures as HTTP 500 with the error message.
        raise HTTPException(status_code=500, detail=str(e)) from e
    finally:
        # 5. Always clean up the temp file, even on error.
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
    """Queue a transcription job and respond immediately (202-style flow with 200).

    The client gets {"job_id", "status": "queued"} right away and then polls
    GET /jobs/{job_id} until status is "completed" or "failed".
    """
    # Same validation and temp-file handling as /transcribe.
    extension = _validate_extension(file.filename or "")
    temp_path = _save_upload(file, extension)

    # Register the job as queued, then hand the slow work to a background task.
    job_id = str(uuid.uuid4())
    jobs[job_id] = {"status": "queued", "result": None, "error": None}
    background_tasks.add_task(run_transcription_job, job_id, lecture_id, temp_path)

    return JobCreateResponse(job_id=job_id, status="queued")


@app.get("/jobs/{job_id}", response_model=JobStatusResponse)
def get_job(job_id: str) -> JobStatusResponse:
    """Poll a job's status and, once completed, its TranscriptResponse."""
    job = jobs.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")

    return JobStatusResponse(job_id=job_id, **job)
