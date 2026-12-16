# Pydantic models define the JSON shapes this API accepts and returns.
# Think of them as TypeScript interfaces / request-response DTOs:
# FastAPI validates data against them and generates the Swagger docs from them.
from pydantic import BaseModel


# One sentence-ish chunk of the transcript with its position in the audio.
# start_time / end_time are in seconds (floats), not milliseconds.
class TranscriptSegment(BaseModel):
    start_time: float
    end_time: float
    text: str


# The complete transcription returned by POST /transcribe, and by
# GET /jobs/{job_id} inside its "result" field once a job completes.
class TranscriptResponse(BaseModel):
    lecture_id: str
    full_text: str
    segments: list[TranscriptSegment]


# What POST /jobs sends back immediately: the new job's id and its
# initial status ("queued"). The client then polls GET /jobs/{job_id}.
class JobCreateResponse(BaseModel):
    job_id: str
    status: str


# What GET /jobs/{job_id} returns while/after a background job runs.
# "status" moves queued -> processing -> completed | failed.
# "result" is filled on success; "error" is filled on failure.
class JobStatusResponse(BaseModel):
    job_id: str
    status: str
    result: TranscriptResponse | None = None
    error: str | None = None
