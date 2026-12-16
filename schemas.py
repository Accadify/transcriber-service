from pydantic import BaseModel


class TranscriptSegment(BaseModel):
    start_time: float
    end_time: float
    text: str


class TranscriptResponse(BaseModel):
    lecture_id: str
    full_text: str
    segments: list[TranscriptSegment]
