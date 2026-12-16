import os

import assemblyai as aai
from dotenv import load_dotenv

from schemas import TranscriptSegment

load_dotenv()

aai.settings.api_key = os.getenv("ASSEMBLYAI_API_KEY") or os.getenv("ASSEMBLY_AI_API_KEY")
if not aai.settings.api_key:
    raise ValueError(
        "ASSEMBLYAI_API_KEY is not set. Add it to .env, e.g. ASSEMBLYAI_API_KEY=your_key"
    )


def transcribe_file(file_path: str) -> tuple[str, list[TranscriptSegment]]:
    config = aai.TranscriptionConfig(language_code="en")
    transcript = aai.Transcriber().transcribe(file_path, config=config)

    if transcript.status == aai.TranscriptStatus.error:
        raise RuntimeError(f"Transcription failed: {transcript.error}")

    segments = [
        TranscriptSegment(
            start_time=float(sentence.start) / 1000,
            end_time=float(sentence.end) / 1000,
            text=sentence.text,
        )
        for sentence in transcript.get_sentences()
    ]

    return transcript.text or "", segments
