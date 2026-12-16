# Accadify Lecture Transcription Service

A small FastAPI microservice that turns lecture audio/video files into text with sentence-level timestamps using AssemblyAI. If you've worked with Express/Fastify, think of it as a Python service exposing a JSON REST API (plus Swagger docs) that your Node.js backend calls over HTTP.

---

## Quick Setup

> Commands below are for Windows PowerShell. On macOS/Linux, replace `venv\Scripts\` with `venv/bin/` and use `source venv/bin/activate`.

```powershell
# 1. Create and activate a virtual environment (like a project-local node_modules)
python -m venv venv
.\venv\Scripts\Activate.ps1

# 2. Install dependencies (the Python equivalent of npm install)
pip install -r requirements.txt

# 3. Create your local env file from the template
copy .env.example .env
```

Then open `.env` and set your key:

```env
ASSEMBLYAI_API_KEY=your_api_key_here
```

Use the **team key** if you have it, or grab a **free key** from [AssemblyAI](https://www.assemblyai.com/) (free tier is enough for testing). The code also accepts the legacy name `ASSEMBLY_AI_API_KEY` if that's what's already in your `.env`. `.env` is gitignored — never commit real keys.

---

## Run & Test

```powershell
uvicorn main:app --reload
```

- Base URL: `http://localhost:8000`
- **Interactive Swagger UI:** `http://localhost:8000/docs` — try every endpoint in the browser, including file uploads, with no curl or JS needed.
- Health check: `http://localhost:8000/health`

---

## Endpoints & Supported Formats

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | Liveness check. Returns `{"status": "ok"}`. |
| `POST` | `/transcribe` | **Short clips.** Multipart form with `lecture_id` and `file`. Blocks until AssemblyAI finishes, then returns `TranscriptResponse`. Can hit HTTP/proxy timeouts on long files. |
| `POST` | `/jobs` | **Recommended for 45–60 min lectures.** Same multipart form. Returns `{"job_id", "status": "queued"}` immediately and transcribes in the background. |
| `GET` | `/jobs/{job_id}` | Poll a job. `status` goes `queued` → `processing` → `completed` / `failed`. Once `completed`, `result` holds the `TranscriptResponse`. |

**Supported file extensions** (case-insensitive): `.mp3`, `.wav`, `.m4a`, `.mp4`, `.mov`, `.webm`.
Anything else returns `400` with the allowed list; unknown job ids return `404 {"detail": "Job not found"}`; transcription failures return `500` (sync) or `status: "failed"` with an `error` string (jobs).

> Jobs are stored in an in-memory dictionary. Restarting the server clears them and they aren't shared across multiple workers — fine for this stage, plan for Redis/DB if you scale out.

---

## JavaScript / Node.js Integration Example

Node 18+ has global `fetch`, `FormData`, and `Blob` — no packages needed. Upload the file to `POST /jobs`, then poll `GET /jobs/{job_id}` until `status === "completed"`.

```js
// transcribe.js
import { readFile } from "node:fs/promises";

const BASE_URL = "http://localhost:8000";

export async function transcribeLecture(lectureId, filePath, filename) {
  // 1. Build multipart/form-data with lecture_id + file
  const form = new FormData();
  form.append("lecture_id", lectureId);
  form.append("file", new Blob([await readFile(filePath)]), filename);

  // 2. Queue the job -- returns immediately with { job_id, status: "queued" }
  const createRes = await fetch(`${BASE_URL}/jobs`, {
    method: "POST",
    body: form, // do NOT set Content-Type manually; fetch adds the boundary
  });
  if (!createRes.ok) {
    throw new Error(`Upload failed (${createRes.status}): ${await createRes.text()}`);
  }
  const { job_id } = await createRes.json();

  // 3. Poll until the job completes or fails
  while (true) {
    const statusRes = await fetch(`${BASE_URL}/jobs/${job_id}`);
    if (!statusRes.ok) {
      throw new Error(`Poll failed (${statusRes.status}): ${await statusRes.text()}`);
    }
    const job = await statusRes.json(); // { job_id, status, result, error }

    if (job.status === "completed") {
      return job.result; // TranscriptResponse
    }
    if (job.status === "failed") {
      throw new Error(`Transcription failed: ${job.error}`);
    }

    // Still "queued" or "processing" -- wait 5s before asking again
    await new Promise((resolve) => setTimeout(resolve, 5000));
  }
}

// Usage
// const transcript = await transcribeLecture("LEC-101", "./sample.mp4", "sample.mp4");
// console.log(transcript.full_text);
```

For short clips you can skip polling and `POST /transcribe` directly — same `FormData`, and the response is already the `TranscriptResponse`.

---

## Example JSON Output

`POST /transcribe` returns this directly; for jobs it appears in `result` once `status` is `"completed"`.

```json
{
  "lecture_id": "LEC-101",
  "full_text": "Welcome to today's lecture. We will cover the fundamentals.",
  "segments": [
    {
      "start_time": 0.28,
      "end_time": 12.27,
      "text": "Welcome to today's lecture."
    },
    {
      "start_time": 13.3,
      "end_time": 18.9,
      "text": "We will cover the fundamentals."
    }
  ]
}
```

- `start_time` / `end_time` are **seconds** (floats, 2-decimal ms precision), already converted from AssemblyAI's milliseconds.
- `segments` are sentence-level; `full_text` is AssemblyAI's complete transcript string.
- A completed job wrapper looks like:

```json
{
  "job_id": "90aeb5ac-acbc-4053-8389-75aed3bcc966",
  "status": "completed",
  "result": { "lecture_id": "LEC-101", "full_text": "...", "segments": [] },
  "error": null
}
```
