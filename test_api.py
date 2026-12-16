import os
import time

import assemblyai as aai
from dotenv import load_dotenv

AUDIO_FILE = "sample.mp4"

load_dotenv()

aai.settings.api_key = os.getenv("ASSEMBLYAI_API_KEY") or os.getenv("ASSEMBLY_AI_API_KEY")
if not aai.settings.api_key:
    raise RuntimeError(
        "ASSEMBLYAI_API_KEY is not set. Add it to .env, e.g. ASSEMBLYAI_API_KEY=your_key"
    )


def main() -> None:
    if not os.path.exists(AUDIO_FILE):
        raise FileNotFoundError(f"Audio file not found: {AUDIO_FILE}")

    started = time.perf_counter()

    transcriber = aai.Transcriber()
    config = aai.TranscriptionConfig(language_code="en")
    transcript = transcriber.transcribe(AUDIO_FILE, config=config)

    if transcript.status == aai.TranscriptStatus.error:
        raise RuntimeError(f"Transcription failed: {transcript.error}")

    for sentence in transcript.get_sentences():
        start = sentence.start / 1000
        end = sentence.end / 1000
        print(f"[{start:.2f} -> {end:.2f}] {sentence.text}")

    print("\nFull text:")
    print(transcript.text)

    elapsed = time.perf_counter() - started
    print(f"\nTotal time: {elapsed:.2f}s")


if __name__ == "__main__":
    main()
