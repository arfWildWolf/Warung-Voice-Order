import asyncio
import json
import logging
import os
import time
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from order_parser import MENU_ITEMS, parse_order


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

SAMPLE_RATE = 16_000
UPDATE_INTERVAL_SECONDS = 1.5
MODEL_NAME = os.getenv("ASR_MODEL", "base")
ROOT = Path(__file__).parent

app = FastAPI(title="Warung Voice Order")
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
_model = None


def load_model():
    global _model
    if _model is None:
        from faster_whisper import WhisperModel

        _model = WhisperModel(
            MODEL_NAME,
            device=os.getenv("ASR_DEVICE", "cpu"),
            compute_type=os.getenv("ASR_COMPUTE_TYPE", "int8"),
        )
    return _model


def transcribe(audio: np.ndarray) -> tuple[str, float]:
    model = load_model()
    started = time.perf_counter()
    segments, _ = model.transcribe(
        audio,
        language="id",
        beam_size=1,
        vad_filter=True,
        condition_on_previous_text=False,
    )
    text = " ".join(segment.text.strip() for segment in segments).strip()
    return text, time.perf_counter() - started


@app.get("/")
async def home():
    return FileResponse(ROOT / "static" / "index.html")


@app.get("/api/menu")
async def menu():
    return {"items": MENU_ITEMS}


@app.websocket("/ws/transcribe")
async def transcribe_stream(websocket: WebSocket):
    await websocket.accept()
    audio_parts: list[np.ndarray] = []
    sample_count = 0
    last_processed_count = 0
    last_text = ""
    last_inference_seconds = 0.0

    async def process_audio(final: bool = False):
        nonlocal last_processed_count, last_text, last_inference_seconds
        if sample_count == 0 and not final:
            return
        update_started = time.perf_counter()
        if sample_count != last_processed_count:
            audio = np.concatenate(audio_parts).astype(np.float32) / 32768.0
            try:
                last_text, last_inference_seconds = await asyncio.to_thread(transcribe, audio)
            except Exception as exc:
                logger.exception("Local speech recognition failed")
                await websocket.send_json({"type": "error", "message": str(exc)})
                await websocket.close(code=1011)
                return
            last_processed_count = sample_count
        await websocket.send_json(
            {
                "type": "final" if final else "partial",
                "text": last_text,
                "inference_seconds": round(last_inference_seconds, 2),
                "update_latency_seconds": round(time.perf_counter() - update_started, 2),
                "audio_seconds": round(sample_count / SAMPLE_RATE, 2),
                "order": parse_order(last_text),
            }
        )

    try:
        while True:
            message = await websocket.receive()
            if message.get("bytes") is not None:
                samples = np.frombuffer(message["bytes"], dtype="<i2").copy()
                if samples.size:
                    audio_parts.append(samples)
                    sample_count += samples.size
                    if sample_count - last_processed_count >= int(
                        UPDATE_INTERVAL_SECONDS * SAMPLE_RATE
                    ):
                        await process_audio()
            elif message.get("text"):
                command = json.loads(message["text"])
                if command.get("type") == "stop":
                    await process_audio(final=True)
                    await websocket.close()
                    return
    except WebSocketDisconnect:
        return
    except Exception:
        logger.exception("WebSocket session failed")
        raise
