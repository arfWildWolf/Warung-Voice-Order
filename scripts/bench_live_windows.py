"""Measure live streaming window latency using app.py's exact VAD + Whisper branch."""

import argparse
import csv
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import soundfile as sf

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def summarize_timings(values: list[float]) -> dict[str, float | None]:
    if not values:
        return {"mean": None, "median": None, "p95": None, "min": None, "max": None}
    arr = np.asarray(values, dtype=np.float64)
    return {
        "mean": round(float(np.mean(arr)), 4),
        "median": round(float(np.median(arr)), 4),
        "p95": round(float(np.percentile(arr, 95)), 4),
        "min": round(float(np.min(arr)), 4),
        "max": round(float(np.max(arr)), 4),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--manifest", type=Path, default=Path("data/fleurs-id/references.csv")
    )
    parser.add_argument("--clip-count", type=int, default=4)
    parser.add_argument(
        "--windows",
        default="0.75,1.5,2.25,3.0,3.75,4.5",
        help="Comma-separated progressive window durations in seconds.",
    )
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--model", default="base")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--chunk-interval", type=float, default=0.75)
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args()

    if not args.manifest.is_file():
        parser.error(
            f"Manifest not found: {args.manifest}; run scripts/fetch_fleurs.py first"
        )
    if args.clip_count < 1 or args.repeats < 1:
        parser.error("--clip-count and --repeats must be positive integers")

    window_seconds_list = [float(item.strip()) for item in args.windows.split(",") if item.strip()]
    if not window_seconds_list:
        parser.error("--windows must contain at least one positive duration")

    os.environ["ASR_LIVE_MODEL"] = args.model
    os.environ["ASR_DEVICE"] = args.device
    import app

    load_started = time.perf_counter()
    app.load_model(final=False)
    model_load_seconds = time.perf_counter() - load_started

    with args.manifest.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))[: args.clip_count]
    if not rows:
        parser.error(f"Manifest contains no evaluation rows: {args.manifest}")

    windows_report = []
    speech_window_means = []
    speech_run_totals = []
    speech_vad_totals = []
    speech_asr_totals = []
    silence_window_means = []
    silence_vad_totals = []

    for row in rows:
        audio_path = args.manifest.parent / row["audio_path"]
        audio, sample_rate = sf.read(audio_path, dtype="float32")
        if audio.ndim > 1:
            audio = audio.mean(axis=1)
        if sample_rate != app.SAMPLE_RATE:
            raise ValueError(f"Expected {app.SAMPLE_RATE} Hz audio, got {sample_rate} Hz")
        audio = np.asarray(audio, dtype=np.float32)

        for window_seconds in window_seconds_list:
            sample_limit = min(len(audio), int(round(window_seconds * app.SAMPLE_RATE)))
            window_audio = audio[:sample_limit]
            actual_window_seconds = round(len(window_audio) / app.SAMPLE_RATE, 3)

            vad_runs = []
            asr_runs = []
            total_runs = []
            has_speech_flag = False
            pause_detected_flag = False
            last_text = ""

            for _ in range(args.repeats):
                t0 = time.perf_counter()
                has_speech, pause_detected = app.detect_speech_activity(window_audio)
                t_vad = time.perf_counter() - t0
                has_speech_flag = bool(has_speech)
                pause_detected_flag = bool(pause_detected)

                if has_speech:
                    text, t_asr = app.transcribe(window_audio, final=False)
                    last_text = text
                else:
                    t_asr = 0.0

                t_total = t_vad + t_asr
                vad_runs.append(round(t_vad, 4))
                asr_runs.append(round(t_asr, 4))
                total_runs.append(round(t_total, 4))

            mean_vad = float(np.mean(vad_runs))
            mean_asr = float(np.mean(asr_runs))
            mean_total = float(np.mean(total_runs))

            entry = {
                "audio_path": row["audio_path"],
                "window_seconds": actual_window_seconds,
                "has_speech": has_speech_flag,
                "pause_detected": pause_detected_flag,
                "mean_vad_seconds": round(mean_vad, 4),
                "mean_asr_seconds": round(mean_asr, 4),
                "mean_total_seconds": round(mean_total, 4),
                "max_total_seconds": round(max(total_runs), 4),
                "vad_runs_seconds": vad_runs,
                "asr_runs_seconds": asr_runs,
                "total_runs_seconds": total_runs,
                "hypothesis_preview": last_text,
            }
            windows_report.append(entry)

            if has_speech_flag:
                speech_window_means.append(mean_total)
                speech_run_totals.extend(total_runs)
                speech_vad_totals.extend(vad_runs)
                speech_asr_totals.extend(asr_runs)
            else:
                silence_window_means.append(mean_total)
                silence_vad_totals.extend(vad_runs)

            branch = "speech" if has_speech_flag else "silence-skip"
            print(
                f"[{row['audio_path']} @ {actual_window_seconds:.2f}s | {branch}] "
                f"VAD={mean_vad:.4f}s ASR={mean_asr:.4f}s Total={mean_total:.4f}s "
                f"(runs={total_runs})"
            )

    speech_means_over_chunk = sum(
        1 for value in speech_window_means if value > args.chunk_interval
    )
    speech_runs_over_chunk = sum(
        1 for value in speech_run_totals if value > args.chunk_interval
    )

    peak_speech_window = None
    speech_entries = [item for item in windows_report if item["has_speech"]]
    if speech_entries:
        worst = max(speech_entries, key=lambda item: item["mean_total_seconds"])
        peak_speech_window = {
            "audio_path": worst["audio_path"],
            "window_seconds": worst["window_seconds"],
            "mean_total_seconds": worst["mean_total_seconds"],
            "max_total_seconds": worst["max_total_seconds"],
        }

    summary = {
        "benchmark_type": "live_window_latency",
        "model": app.LIVE_MODEL_NAME,
        "device": args.device,
        "compute_type": "int8",
        "manifest": str(args.manifest),
        "menu_prompt": True,
        "hotwords_count": len(app.MENU_ITEMS) + len(app.ORDER_MODIFIERS),
        "initial_prompt": app.ASR_INITIAL_PROMPT,
        "chunk_interval_seconds": args.chunk_interval,
        "live_window_cap_seconds": app.LIVE_WINDOW_SECONDS,
        "vad_pause_seconds": app.VAD_PAUSE_SECONDS,
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "clip_count": len(rows),
        "windows_per_clip": len(window_seconds_list),
        "total_windows": len(windows_report),
        "repeats_per_window": args.repeats,
        "model_load_seconds": round(model_load_seconds, 4),
        "speech_windows": {
            "count": len(speech_window_means),
            "runs_count": len(speech_run_totals),
            "window_mean_stats_seconds": summarize_timings(speech_window_means),
            "all_runs_stats_seconds": summarize_timings(speech_run_totals),
            "vad_runs_stats_seconds": summarize_timings(speech_vad_totals),
            "asr_runs_stats_seconds": summarize_timings(speech_asr_totals),
            "windows_over_chunk_interval": speech_means_over_chunk,
            "runs_over_chunk_interval": speech_runs_over_chunk,
            "peak_window": peak_speech_window,
        },
        "silence_windows": {
            "count": len(silence_window_means),
            "runs_count": len(silence_vad_totals),
            "vad_only_window_mean_stats_seconds": summarize_timings(silence_window_means),
            "vad_only_runs_stats_seconds": summarize_timings(silence_vad_totals),
        },
        "windows": windows_report,
    }

    print("\nSummary:")
    print(f"Model load ({summary['model']}): {summary['model_load_seconds']:.4f} s")
    print(
        f"Speech windows: {summary['speech_windows']['count']}/{summary['total_windows']} | "
        f"mean={summary['speech_windows']['window_mean_stats_seconds']['mean']} s | "
        f"median={summary['speech_windows']['window_mean_stats_seconds']['median']} s | "
        f"p95={summary['speech_windows']['window_mean_stats_seconds']['p95']} s | "
        f"max={summary['speech_windows']['window_mean_stats_seconds']['max']} s | "
        f"over {args.chunk_interval}s: {speech_means_over_chunk}/{len(speech_window_means)} "
        f"(runs: {speech_runs_over_chunk}/{len(speech_run_totals)})"
    )
    print(
        f"Silence windows (VAD-only skip): {summary['silence_windows']['count']}/{summary['total_windows']} | "
        f"mean={summary['silence_windows']['vad_only_window_mean_stats_seconds']['mean']} s | "
        f"max={summary['silence_windows']['vad_only_window_mean_stats_seconds']['max']} s"
    )

    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(
            json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        print(f"Saved live window latency JSON to {args.json_out}")


if __name__ == "__main__":
    main()
