import asyncio
import json
import logging
import os
import re
import time
from pathlib import Path

import numpy as np
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from asr_telemetry import load_evaluations, record_evaluation, telemetry_path

try:
    from starlette.websockets import WebSocketDisconnected
except ImportError:
    WebSocketDisconnected = WebSocketDisconnect

from order_parser import (
    MENU_ITEMS,
    ORDER_MODIFIERS,
    parse_order,
    snap_transcript,
    transcript_segments,
)


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

SAMPLE_RATE = 16_000
LIVE_WINDOW_SECONDS = 5
VAD_PAUSE_SECONDS = 0.6
LIVE_MODEL_NAME = os.getenv(
    "ASR_LIVE_MODEL",
    os.getenv("ASR_MODEL", "base"),
)
FINAL_MODEL_NAME = os.getenv(
    "ASR_FINAL_MODEL",
    os.getenv("ASR_MODEL", "cahya/faster-whisper-medium-id"),
)
ASR_HOTWORDS = ", ".join((*MENU_ITEMS, *ORDER_MODIFIERS))
ASR_INITIAL_PROMPT = (
    "Pesanan warung dalam bahasa Indonesia. Menu: "
    + ", ".join(MENU_ITEMS)
    + ". Kata pesanan: "
    + ", ".join(ORDER_MODIFIERS)
    + "."
)
_PROMPT_TOKENS = re.findall(r"[a-z0-9]+", ASR_INITIAL_PROMPT.casefold())
_PROMPT_HEADER_TOKENS = set(_PROMPT_TOKENS) - {
    token for phrase in (*MENU_ITEMS, *ORDER_MODIFIERS) for token in phrase.split()
}
_ECHO_PHRASES = {("pesanan", "warung"), ("kata", "pesanan")}


def _is_echo_run(run: list[str]) -> bool:
    for index in range(len(run) - 1):
        if (run[index], run[index + 1]) in _ECHO_PHRASES:
            return True
    return len(run) >= 6 and not _PROMPT_HEADER_TOKENS.isdisjoint(run)


def _prompt_echo_mask(tokens: list[str]) -> list[bool]:
    mask = [False] * len(tokens)
    for start in range(len(tokens)):
        for prompt_start in range(len(_PROMPT_TOKENS)):
            length = 0
            while (
                start + length < len(tokens)
                and prompt_start + length < len(_PROMPT_TOKENS)
                and tokens[start + length] == _PROMPT_TOKENS[prompt_start + length]
            ):
                length += 1
            if _is_echo_run(tokens[start : start + length]):
                for index in range(start, start + length):
                    mask[index] = True
    return mask


def _strip_prompt_echo(text: str) -> str:
    matches = list(re.finditer(r"[a-z0-9]+", text, re.IGNORECASE))
    mask = _prompt_echo_mask([match.group().casefold() for match in matches])
    if not any(mask):
        return text
    pieces = []
    cursor = 0
    for index, match in enumerate(matches):
        if not mask[index]:
            continue
        if index == 0 or not mask[index - 1]:
            pieces.append(text[cursor : match.start()])
        cursor = matches[index + 1].start() if index + 1 < len(matches) else len(text)
    pieces.append(text[cursor:])
    return "".join(pieces).strip()


ROOT = Path(__file__).parent
LIVE_WINDOW_SAMPLES = LIVE_WINDOW_SECONDS * SAMPLE_RATE

app = FastAPI(title="Warung Voice Order")
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
_models = {}


class EvaluationPayload(BaseModel):
    session_id: str = Field(min_length=1, max_length=128)
    reference: str = Field(min_length=1)
    hypothesis: str
    chunk_latencies_seconds: list[float] = Field(default_factory=list)


def load_model(final: bool = False):
    model_name = FINAL_MODEL_NAME if final else LIVE_MODEL_NAME
    if model_name not in _models:
        from faster_whisper import WhisperModel

        device = os.getenv("ASR_DEVICE", "cpu")
        try:
            _models[model_name] = WhisperModel(
                model_name,
                device=device,
                compute_type="int8",
                local_files_only=True,
            )
        except Exception:
            _models[model_name] = WhisperModel(
                model_name,
                device=device,
                compute_type="int8",
            )
    return _models[model_name]


def transcribe(audio: np.ndarray, final: bool = False) -> tuple[str, float]:
    model = load_model(final=final)
    started = time.perf_counter()
    segments, _ = model.transcribe(
        audio,
        language="id",
        beam_size=1,
        best_of=1,
        vad_filter=True,
        condition_on_previous_text=False,
        without_timestamps=True,
        hotwords=ASR_HOTWORDS,
        initial_prompt=ASR_INITIAL_PROMPT,
    )
    text = " ".join(segment.text.strip() for segment in segments).strip()
    text = _strip_prompt_echo(text)
    return text, time.perf_counter() - started


def detect_speech_activity(audio: np.ndarray) -> tuple[bool, bool]:
    from faster_whisper.vad import VadOptions, get_speech_timestamps

    speech = get_speech_timestamps(
        audio,
        vad_options=VadOptions(
            min_silence_duration_ms=int(VAD_PAUSE_SECONDS * 1000),
            speech_pad_ms=0,
        ),
        sampling_rate=SAMPLE_RATE,
    )
    if not speech:
        return False, False
    trailing_silence = len(audio) - speech[-1]["end"]
    return True, trailing_silence > int(VAD_PAUSE_SECONDS * SAMPLE_RATE)


@app.get("/")
async def home():
    return FileResponse(ROOT / "static" / "index.html")


def benchmarks_dir() -> Path:
    configured = os.getenv("ASR_BENCHMARKS_DIR")
    if configured:
        return Path(configured)
    return ROOT / "benchmarks"


@app.get("/api/menu")
async def menu():
    return {"items": MENU_ITEMS}


@app.get("/api/benchmarks")
async def get_benchmarks():
    directory = benchmarks_dir()
    models = []
    if directory.is_dir():
        for json_file in sorted(directory.glob("*.json")):
            try:
                data = json.loads(json_file.read_text(encoding="utf-8"))
                if isinstance(data, dict) and all(
                    key in data for key in ("model", "wer", "cer", "rtf", "samples")
                ):
                    models.append(data)
            except (OSError, json.JSONDecodeError):
                continue
    benchmarked_names = {entry.get("model") for entry in models}
    pending = []
    if FINAL_MODEL_NAME not in benchmarked_names:
        pending.append(
            {
                "model": FINAL_MODEL_NAME,
                "role": "final_default",
                "status": "pending_download",
            }
        )
    return {
        "models": models,
        "pending": pending,
        "config": {
            "live_model": LIVE_MODEL_NAME,
            "final_model": FINAL_MODEL_NAME,
            "device": os.getenv("ASR_DEVICE", "cpu"),
            "compute_type": "int8",
            "sample_rate": SAMPLE_RATE,
            "live_window_seconds": LIVE_WINDOW_SECONDS,
            "vad_pause_seconds": VAD_PAUSE_SECONDS,
            "menu_count": len(MENU_ITEMS),
            "fuzzy_threshold": 85,
        },
    }


@app.get("/api/telemetry")
async def list_telemetry():
    return await asyncio.to_thread(load_evaluations)


@app.post("/api/telemetry")
async def save_telemetry(payload: EvaluationPayload):
    try:
        return await asyncio.to_thread(
            record_evaluation,
            payload.session_id,
            payload.reference,
            payload.hypothesis,
            payload.chunk_latencies_seconds,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/telemetry/export")
async def export_telemetry():
    path = telemetry_path()
    if not path.is_file():
        raise HTTPException(status_code=404, detail="No evaluation telemetry is available.")
    return FileResponse(
        path,
        media_type="application/x-ndjson",
        filename="warung-asr-metrics.jsonl",
    )


@app.websocket("/ws/transcribe")
async def transcribe_stream(websocket: WebSocket):
    await websocket.accept()
    audio_parts: list[np.ndarray] = []
    sample_count = 0
    last_text = ""
    committed_text = ""
    live_text = ""
    live_audio_chunks: list[tuple[int, np.ndarray]] = []
    live_sample_count = 0
    last_inference_seconds = 0.0
    current_chunk_id = 0
    pending_chunk_id = None
    latest_chunk_received_at_ms = time.time() * 1000
    stop_requested = False
    worker_task: asyncio.Task[bool] | None = None

    def append_live_chunk(chunk_id: int, samples: np.ndarray) -> None:
        nonlocal live_sample_count
        live_audio_chunks.append((chunk_id, samples))
        live_sample_count += samples.size
        overflow = live_sample_count - LIVE_WINDOW_SAMPLES
        while overflow > 0 and live_audio_chunks:
            oldest_id, oldest_samples = live_audio_chunks[0]
            if overflow >= oldest_samples.size:
                live_audio_chunks.pop(0)
                live_sample_count -= oldest_samples.size
                overflow -= oldest_samples.size
            else:
                live_audio_chunks[0] = (oldest_id, oldest_samples[overflow:])
                live_sample_count -= overflow
                overflow = 0

    def discard_live_chunks_through(chunk_id: int) -> None:
        nonlocal live_audio_chunks, live_sample_count
        live_audio_chunks = [
            (entry_id, samples)
            for entry_id, samples in live_audio_chunks
            if entry_id > chunk_id
        ]
        live_sample_count = sum(samples.size for _, samples in live_audio_chunks)

    async def send_update(
        message_type: str,
        text: str,
        order_transcript: str,
        chunk_id: int,
        chunk_received_at_ms: float,
        started: float,
        asr_text: str | None = None,
        active_transcript: str = "",
        has_speech: bool = True,
    ) -> None:
        await websocket.send_json(
            {
                "type": message_type,
                "text": snap_transcript(text),
                "segments": transcript_segments(order_transcript),
                "partial": snap_transcript(active_transcript)
                or active_transcript.strip(),
                "asr_text": asr_text,
                "has_speech": has_speech,
                "inference_seconds": round(last_inference_seconds, 2),
                "update_latency_seconds": round(time.perf_counter() - started, 2),
                "audio_seconds": round(sample_count / SAMPLE_RATE, 2),
                "order": parse_order(order_transcript),
                "chunk_id": chunk_id,
                "latest_audio_chunk_received_at_ms": chunk_received_at_ms,
            }
        )

    async def inference_worker() -> bool:
        nonlocal live_text, committed_text, last_text, last_inference_seconds
        try:
            while True:
                started = time.perf_counter()
                if stop_requested:
                    if sample_count:
                        full_audio = np.concatenate(audio_parts).astype(np.float32) / 32768.0
                        last_text, last_inference_seconds = await asyncio.to_thread(
                            transcribe, full_audio, True
                        )
                    await send_update(
                        "final",
                        last_text,
                        last_text,
                        current_chunk_id,
                        latest_chunk_received_at_ms,
                        started,
                        asr_text=last_text,
                    )
                    return True

                if not live_audio_chunks:
                    return True

                snapshot_chunks = tuple(live_audio_chunks)
                snapshot_chunk_id = snapshot_chunks[-1][0]
                snapshot_received_at_ms = latest_chunk_received_at_ms
                snapshot_sample_count = sum(
                    samples.size for _, samples in snapshot_chunks
                )
                audio = (
                    np.concatenate([samples for _, samples in snapshot_chunks])
                    .astype(np.float32)
                    / 32768.0
                )
                has_speech, pause_detected = await asyncio.to_thread(
                    detect_speech_activity, audio
                )
                if stop_requested or snapshot_chunk_id != current_chunk_id:
                    continue

                if not has_speech:
                    if live_text:
                        committed_text = " ".join(
                            part for part in (committed_text, live_text) if part
                        )
                        live_text = ""
                    discard_live_chunks_through(snapshot_chunk_id)
                    if snapshot_chunk_id != current_chunk_id or stop_requested:
                        continue
                    await send_update(
                        "partial",
                        committed_text,
                        committed_text,
                        snapshot_chunk_id,
                        snapshot_received_at_ms,
                        started,
                        has_speech=False,
                    )
                    if stop_requested:
                        continue
                    return True

                partial_text, last_inference_seconds = await asyncio.to_thread(
                    transcribe, audio, False
                )
                should_commit = (
                    pause_detected or snapshot_sample_count >= LIVE_WINDOW_SAMPLES
                )
                if should_commit:
                    committed_text = " ".join(
                        part
                        for part in (committed_text, partial_text or live_text)
                        if part
                    )
                    live_text = ""
                    discard_live_chunks_through(snapshot_chunk_id)
                else:
                    live_text = partial_text or live_text

                if stop_requested:
                    continue

                display_text = " ".join(
                    part for part in (committed_text, live_text) if part
                )
                await send_update(
                    "partial",
                    display_text,
                    committed_text,
                    snapshot_chunk_id,
                    snapshot_received_at_ms,
                    started,
                    active_transcript=live_text,
                )
                if stop_requested or snapshot_chunk_id != current_chunk_id:
                    continue
                return True
        except (WebSocketDisconnect, WebSocketDisconnected):
            return False
        except Exception as exc:
            logger.exception("Local speech recognition failed")
            try:
                await websocket.send_json({"type": "error", "message": str(exc)})
                await websocket.close(code=1011)
            except (WebSocketDisconnect, WebSocketDisconnected):
                pass
            return False

    try:
        while True:
            message = await websocket.receive()
            if message.get("type") == "websocket.disconnect":
                return
            if message.get("bytes") is not None:
                raw_bytes = message["bytes"]
                if len(raw_bytes) % 2 != 0:
                    await websocket.send_json(
                        {
                            "type": "error",
                            "message": "Invalid PCM audio frame length.",
                        }
                    )
                    await websocket.close(code=1003)
                    return
                samples = np.frombuffer(raw_bytes, dtype="<i2").copy()
                if samples.size:
                    current_chunk_id = (
                        pending_chunk_id
                        if pending_chunk_id is not None
                        else current_chunk_id + 1
                    )
                    pending_chunk_id = None
                    latest_chunk_received_at_ms = time.time() * 1000
                    audio_parts.append(samples)
                    sample_count += samples.size
                    append_live_chunk(current_chunk_id, samples)
                    if worker_task is None or worker_task.done():
                        worker_task = asyncio.create_task(inference_worker())
            elif message.get("text"):
                command = json.loads(message["text"])
                if command.get("type") == "audio_chunk":
                    chunk_id = command.get("chunk_id")
                    pending_chunk_id = (
                        chunk_id
                        if isinstance(chunk_id, int)
                        and not isinstance(chunk_id, bool)
                        and chunk_id > current_chunk_id
                        else current_chunk_id + 1
                    )
                if command.get("type") == "stop":
                    stop_requested = True
                    if worker_task is None or worker_task.done():
                        worker_task = asyncio.create_task(inference_worker())
                    if not await worker_task:
                        return
                    await websocket.close()
                    return
    except (WebSocketDisconnect, WebSocketDisconnected):
        return
    except Exception:
        logger.exception("WebSocket session failed")
        raise
    finally:
        if worker_task is not None and not worker_task.done():
            worker_task.cancel()
            await asyncio.gather(worker_task, return_exceptions=True)
