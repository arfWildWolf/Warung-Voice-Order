"""Measure local Whisper WER and inference time on a fetched evaluation manifest."""

import argparse
import csv
import time
from pathlib import Path

import numpy as np
import soundfile as sf
from faster_whisper import WhisperModel
from jiwer import wer


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, default=Path("data/fleurs-id/references.csv"))
    parser.add_argument("--model", default="base")
    args = parser.parse_args()
    if not args.manifest.is_file():
        parser.error(f"Manifest not found: {args.manifest}; run scripts/fetch_fleurs.py first")

    model = WhisperModel(args.model, device="cpu", compute_type="int8")
    references, hypotheses, durations = [], [], []
    with args.manifest.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            audio, sample_rate = sf.read(args.manifest.parent / row["audio_path"], dtype="float32")
            if audio.ndim > 1:
                audio = audio.mean(axis=1)
            if sample_rate != 16_000:
                raise ValueError(f"Expected 16 kHz audio, got {sample_rate} Hz")
            started = time.perf_counter()
            segments, _ = model.transcribe(
                np.asarray(audio), language="id", beam_size=1, vad_filter=True
            )
            hypothesis = " ".join(segment.text.strip() for segment in segments).strip()
            durations.append(time.perf_counter() - started)
            references.append(row["reference"])
            hypotheses.append(hypothesis)
            print(f"REF: {row['reference']}\nHYP: {hypothesis}\n")

    print(f"Samples: {len(references)}")
    print(f"WER: {wer(references, hypotheses):.3f}")
    print(f"Mean inference time: {np.mean(durations):.2f} s")


if __name__ == "__main__":
    main()
