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
    data_root = Path(os.getenv("LOCALAPPDATA", str(Path.home())))
    default_path = data_root / "WarungVoiceOrder" / "asr_metrics.jsonl"
    return Path(os.getenv("ASR_TELEMETRY_PATH", str(default_path)))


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
