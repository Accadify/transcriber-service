# Thin wrapper around the AssemblyAI Python SDK.
# main.py only calls transcribe_file(); everything AssemblyAI-specific lives here.
import os

import assemblyai as aai
from dotenv import load_dotenv

from schemas import TranscriptSegment

# Read variables from the local .env file into the process environment.
load_dotenv()

# Set the API key once, at import time. We check the documented name first and
# fall back to ASSEMBLY_AI_API_KEY for older .env files. Fail fast if neither exists.
aai.settings.api_key = os.getenv("ASSEMBLYAI_API_KEY") or os.getenv("ASSEMBLY_AI_API_KEY")
if not aai.settings.api_key:
    raise ValueError(
        "ASSEMBLYAI_API_KEY is not set. Add it to .env, e.g. ASSEMBLYAI_API_KEY=your_key"
    )


def transcribe_file(file_path: str) -> tuple[str, list[TranscriptSegment]]:
    """Transcribe a local audio/video file with AssemblyAI (English).

    Blocks until AssemblyAI finishes. Returns (full_text, segments) where each
    segment's start/end are converted from milliseconds (AssemblyAI's unit) to
    seconds to match TranscriptSegment.
    """
    # language_code="en" forces English transcription.
    config = aai.TranscriptionConfig(language_code="en")
    # Uploads the file, starts the transcript job, and polls until it finishes.
    transcript = aai.Transcriber().transcribe(file_path, config=config)

    # AssemblyAI returns a Transcript object even on failure, with status "error".
    if transcript.status == aai.TranscriptStatus.error:
        raise RuntimeError(f"Transcription failed: {transcript.error}")

    # get_sentences() returns sentence-level items with start/end in milliseconds.
    segments = [
        TranscriptSegment(
            start_time=float(sentence.start) / 1000,  # ms -> seconds
            end_time=float(sentence.end) / 1000,      # ms -> seconds
            text=sentence.text,
        )
        for sentence in transcript.get_sentences()
    ]

    return transcript.text or "", segments
