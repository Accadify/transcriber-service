from fastapi import FastAPI, File, Form, HTTPException, UploadFile

from schemas import TranscriptResponse, TranscriptSegment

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
    extension = filename[filename.rfind(".") :].lower() if "." in filename else ""

    if extension not in ALLOWED_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_EXTENSIONS))
        raise HTTPException(
            status_code=400,
            detail=(
                f"Unsupported file type '{extension or filename}'. "
                f"Allowed extensions: {allowed}."
            ),
        )

    return TranscriptResponse(
        lecture_id=lecture_id,
        full_text=f"Sample transcript for uploaded file '{filename}'.",
        segments=[
            TranscriptSegment(
                start_time=0.0,
                end_time=5.0,
                text="Welcome to this lecture.",
            ),
            TranscriptSegment(
                start_time=5.0,
                end_time=12.0,
                text="Today we will cover the fundamentals.",
            ),
        ],
    )
