import json
import math
import os
import threading
from datetime import datetime, timezone
from pathlib import Path

import jiwer


_WRITE_LOCK = threading.Lock()
WER_TRANSFORMS = jiwer.Compose(
    [
        jiwer.ToLowerCase(),
        jiwer.RemovePunctuation(),
        jiwer.RemoveMultipleSpaces(),
        jiwer.Strip(),
        jiwer.ReduceToListOfListOfWords(),
    ]
)


def compute_wer(reference: str | list[str], hypothesis: str | list[str]) -> float:
    return jiwer.wer(
        reference,
        hypothesis,
        reference_transform=WER_TRANSFORMS,
        hypothesis_transform=WER_TRANSFORMS,
    )


def telemetry_path() -> Path:
    local_app_data = os.getenv("LOCALAPPDATA")
    if local_app_data:
        data_root = Path(local_app_data)
    else:
        xdg_data_home = os.getenv("XDG_DATA_HOME")
        data_root = (
            Path(xdg_data_home)
            if xdg_data_home
            else Path.home() / ".local" / "share"
        )
    default_path = data_root / "WarungVoiceOrder" / "asr_metrics.jsonl"
    return Path(os.getenv("ASR_TELEMETRY_PATH", str(default_path)))


def load_evaluations(path: Path | None = None) -> dict:
    source_path = path or telemetry_path()
    if not source_path.is_file():
        return {
            "records": [],
            "summary": {
                "count": 0,
                "mean_wer": None,
                "mean_chunk_latency_seconds": None,
            },
        }
    records = []
    with _WRITE_LOCK:
        with source_path.open("r", encoding="utf-8") as handle:
            for line in handle:
                stripped = line.strip()
                if not stripped:
                    continue
                try:
                    entry = json.loads(stripped)
                except json.JSONDecodeError:
                    continue
                if isinstance(entry, dict):
                    records.append(entry)
    wer_values = [
        record["wer"]
        for record in records
        if isinstance(record.get("wer"), (int, float))
        and not isinstance(record.get("wer"), bool)
    ]
    latency_values = [
        record["mean_chunk_latency_seconds"]
        for record in records
        if isinstance(record.get("mean_chunk_latency_seconds"), (int, float))
        and not isinstance(record.get("mean_chunk_latency_seconds"), bool)
    ]
    return {
        "records": records,
        "summary": {
            "count": len(records),
            "mean_wer": (
                sum(wer_values) / len(wer_values) if wer_values else None
            ),
            "mean_chunk_latency_seconds": (
                sum(latency_values) / len(latency_values)
                if latency_values
                else None
            ),
        },
    }


def record_evaluation(
    session_id: str,
    reference: str,
    hypothesis: str,
    chunk_latencies_seconds: list[float],
    path: Path | None = None,
) -> dict:
    if not reference.strip():
        raise ValueError("Reference transcript cannot be empty.")
    if any(not math.isfinite(value) or value < 0 for value in chunk_latencies_seconds):
        raise ValueError("Chunk latencies must be finite, non-negative numbers.")

    record = {
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "session_id": session_id,
        "reference": reference,
        "hypothesis": hypothesis,
        "wer": compute_wer(reference, hypothesis),
        "chunk_latencies_seconds": chunk_latencies_seconds,
        "mean_chunk_latency_seconds": (
            sum(chunk_latencies_seconds) / len(chunk_latencies_seconds)
            if chunk_latencies_seconds
            else None
        ),
    }
    output_path = path or telemetry_path()
    with _WRITE_LOCK:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with output_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record
