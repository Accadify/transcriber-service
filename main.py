import os
import shutil
import tempfile

from fastapi import FastAPI, File, Form, HTTPException, UploadFile

from schemas import TranscriptResponse
from transcriber import transcribe_file

app = FastAPI(title="Lecture Transcription Service")

ALLOWED_EXTENSIONS = {".mp3", ".wav", ".m4a", ".mp4", ".mov", ".webm"}


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/transcribe", response_model=TranscriptResponse)
def transcribe(
    lecture_id: str = Form(...),
    file: UploadFile = File(...),
) -> TranscriptResponse:
    filename = file.filename or ""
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

    temp_path = ""
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as tmp:
            temp_path = tmp.name
            shutil.copyfileobj(file.file, tmp)

        full_text, segments = transcribe_file(temp_path)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e
    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)

    return TranscriptResponse(
        lecture_id=lecture_id,
        full_text=full_text,
        segments=segments,
    )
