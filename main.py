from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from dotenv import load_dotenv
import anthropic
import base64
import os

load_dotenv()

app = FastAPI(title="Infrastructure Monitor Analyzer")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

SYSTEM_PROMPT = """You are an expert Site Reliability Engineer (SRE) and infrastructure analyst. 
When given a screenshot of monitoring dashboards, metrics, or system performance data, provide:

1. **Executive Summary** – A concise 2–3 sentence overview of the system's current health.
2. **Key Metrics Analysis** – Break down each visible metric with its current value, trend, and significance.
3. **Anomalies & Alerts** – Identify any spikes, dips, or unusual patterns that warrant attention.
4. **Root Cause Hypotheses** – For any anomalies, suggest likely causes.
5. **Recommended Actions** – Prioritized, actionable steps the team should take.
6. **Risk Assessment** – Rate overall system health: 🟢 Healthy / 🟡 Warning / 🔴 Critical, with justification.

Be precise, technical, and actionable. Use bullet points and clear section headers."""


@app.post("/analyze")
async def analyze_screenshot(file: UploadFile = File(...)):
    if not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image")

    contents = await file.read()
    if len(contents) > 20 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Image too large (max 20MB)")

    b64_image = base64.standard_b64encode(contents).decode("utf-8")

    media_type = file.content_type
    if media_type not in ["image/jpeg", "image/png", "image/gif", "image/webp"]:
        media_type = "image/png"

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise HTTPException(status_code=500, detail="ANTHROPIC_API_KEY not configured")

    client = anthropic.Anthropic(api_key=api_key)

    message = client.messages.create(
        model="claude-opus-4-5",
        max_tokens=2048,
        system=SYSTEM_PROMPT,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": media_type,
                            "data": b64_image,
                        },
                    },
                    {
                        "type": "text",
                        "text": "Please analyze this infrastructure/monitoring screenshot and provide a detailed assessment.",
                    },
                ],
            }
        ],
    )

    analysis = message.content[0].text

    return JSONResponse(
        content={
            "analysis": analysis,
            "model": message.model,
            "input_tokens": message.usage.input_tokens,
            "output_tokens": message.usage.output_tokens,
        }
    )


@app.get("/health")
async def health():
    return {"status": "ok"}
