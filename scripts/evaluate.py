"""Measure local Whisper WER, CER, S/D/I, inference time, and RTF on a fetched evaluation manifest."""

import argparse
import csv
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import jiwer
import numpy as np
import soundfile as sf
from faster_whisper import WhisperModel


WER_TRANSFORMS = jiwer.Compose(
    [
        jiwer.ToLowerCase(),
        jiwer.RemovePunctuation(),
        jiwer.RemoveMultipleSpaces(),
        jiwer.Strip(),
        jiwer.ReduceToListOfListOfWords(),
    ]
)

CER_TRANSFORMS = jiwer.Compose(
    [
        jiwer.ToLowerCase(),
        jiwer.RemovePunctuation(),
        jiwer.RemoveMultipleSpaces(),
        jiwer.Strip(),
        jiwer.ReduceToListOfListOfChars(),
    ]
)


def build_menu_prompt() -> tuple[str, str]:
    repo_root = str(Path(__file__).resolve().parent.parent)
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)
    from order_parser import MENU_ITEMS, ORDER_MODIFIERS

    hotwords = ", ".join((*MENU_ITEMS, *ORDER_MODIFIERS))
    initial_prompt = (
        "Pesanan warung dalam bahasa Indonesia. Menu: "
        + ", ".join(MENU_ITEMS)
        + ". Kata pesanan: "
        + ", ".join(ORDER_MODIFIERS)
        + "."
    )
    return hotwords, initial_prompt


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--manifest", type=Path, default=Path("data/fleurs-id/references.csv")
    )
    parser.add_argument("--model", default="base")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--compute-type", default="int8")
    parser.add_argument("--menu-prompt", action="store_true")
    parser.add_argument("--local-files-only", action="store_true")
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args()
    if not args.manifest.is_file():
        parser.error(
            f"Manifest not found: {args.manifest}; run scripts/fetch_fleurs.py first"
        )

    transcribe_kwargs = {
        "language": "id",
        "beam_size": 1,
        "best_of": 1,
        "vad_filter": True,
        "condition_on_previous_text": False,
        "without_timestamps": True,
    }
    if args.menu_prompt:
        hotwords, initial_prompt = build_menu_prompt()
        transcribe_kwargs["hotwords"] = hotwords
        transcribe_kwargs["initial_prompt"] = initial_prompt

    model = WhisperModel(
        args.model,
        device=args.device,
        compute_type=args.compute_type,
        local_files_only=args.local_files_only,
    )
    references, hypotheses, durations, audio_durations, records = [], [], [], [], []
    with args.manifest.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            audio, sample_rate = sf.read(
                args.manifest.parent / row["audio_path"], dtype="float32"
            )
            if audio.ndim > 1:
                audio = audio.mean(axis=1)
            if sample_rate != 16_000:
                raise ValueError(f"Expected 16 kHz audio, got {sample_rate} Hz")
            audio_seconds = float(len(audio) / sample_rate)
            started = time.perf_counter()
            segments, _ = model.transcribe(np.asarray(audio), **transcribe_kwargs)
            hypothesis = " ".join(segment.text.strip() for segment in segments).strip()
            elapsed = time.perf_counter() - started
            sample_rtf = elapsed / audio_seconds if audio_seconds > 0 else 0.0

            word_out = jiwer.process_words(
                row["reference"],
                hypothesis,
                reference_transform=WER_TRANSFORMS,
                hypothesis_transform=WER_TRANSFORMS,
            )
            char_out = jiwer.process_characters(
                row["reference"],
                hypothesis,
                reference_transform=CER_TRANSFORMS,
                hypothesis_transform=CER_TRANSFORMS,
            )

            durations.append(elapsed)
            audio_durations.append(audio_seconds)
            references.append(row["reference"])
            hypotheses.append(hypothesis)
            records.append(
                {
                    "audio_path": row["audio_path"],
                    "audio_seconds": round(audio_seconds, 3),
                    "inference_seconds": round(elapsed, 3),
                    "rtf": round(sample_rtf, 4),
                    "reference": row["reference"],
                    "hypothesis": hypothesis,
                    "wer": round(float(word_out.wer), 4),
                    "cer": round(float(char_out.cer), 4),
                    "substitutions": int(word_out.substitutions),
                    "deletions": int(word_out.deletions),
                    "insertions": int(word_out.insertions),
                    "hits": int(word_out.hits),
                }
            )
            print(
                f"[{row['audio_path']}] {audio_seconds:.2f}s -> {elapsed:.2f}s (RTF {sample_rtf:.3f}) "
                f"WER={word_out.wer:.3f} CER={char_out.cer:.3f}\n"
                f"REF: {row['reference']}\nHYP: {hypothesis}\n"
            )

    if not references:
        parser.error(f"Manifest contains no evaluation rows: {args.manifest}")

    corpus_words = jiwer.process_words(
        references,
        hypotheses,
        reference_transform=WER_TRANSFORMS,
        hypothesis_transform=WER_TRANSFORMS,
    )
    corpus_chars = jiwer.process_characters(
        references,
        hypotheses,
        reference_transform=CER_TRANSFORMS,
        hypothesis_transform=CER_TRANSFORMS,
    )
    total_audio_seconds = float(sum(audio_durations))
    total_inference_seconds = float(sum(durations))
    mean_inference_seconds = float(np.mean(durations)) if durations else 0.0
    corpus_rtf = (
        total_inference_seconds / total_audio_seconds
        if total_audio_seconds > 0
        else 0.0
    )
    mean_sample_rtf = (
        float(np.mean([entry["rtf"] for entry in records])) if records else 0.0
    )

    summary = {
        "model": args.model,
        "device": args.device,
        "compute_type": args.compute_type,
        "manifest": str(args.manifest),
        "menu_prompt": bool(args.menu_prompt),
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "samples": len(references),
        "total_audio_seconds": round(total_audio_seconds, 3),
        "total_inference_seconds": round(total_inference_seconds, 3),
        "mean_inference_seconds": round(mean_inference_seconds, 3),
        "rtf": round(corpus_rtf, 4),
        "mean_sample_rtf": round(mean_sample_rtf, 4),
        "wer": round(float(corpus_words.wer), 4),
        "cer": round(float(corpus_chars.cer), 4),
        "substitutions": int(corpus_words.substitutions),
        "deletions": int(corpus_words.deletions),
        "insertions": int(corpus_words.insertions),
        "hits": int(corpus_words.hits),
        "reference_words": int(
            corpus_words.hits + corpus_words.substitutions + corpus_words.deletions
        ),
        "records": records,
    }

    print(f"Model: {summary['model']}")
    print(f"Samples: {summary['samples']}")
    print(
        f"WER: {summary['wer']:.4f} "
        f"(S={summary['substitutions']}, D={summary['deletions']}, I={summary['insertions']}, "
        f"N={summary['reference_words']})"
    )
    print(f"CER: {summary['cer']:.4f}")
    print(f"Mean inference time: {summary['mean_inference_seconds']:.2f} s")
    print(f"Total audio: {summary['total_audio_seconds']:.2f} s | Corpus RTF: {summary['rtf']:.4f}")

    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(
            json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        print(f"Saved JSON report to {args.json_out}")


if __name__ == "__main__":
    main()
