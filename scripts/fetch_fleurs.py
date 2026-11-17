"""Fetch Indonesian evaluation audio directly from the public Hugging Face dataset."""

import argparse
import csv
from pathlib import Path

import soundfile as sf
from datasets import load_dataset


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=30)
    parser.add_argument("--output", type=Path, default=Path("data/fleurs-id"))
    args = parser.parse_args()
    if args.count < 1:
        parser.error("--count must be at least 1")

    args.output.mkdir(parents=True, exist_ok=True)
    dataset = load_dataset("google/fleurs", "id_id", split="test", streaming=True)
    manifest = args.output / "references.csv"
    saved_count = 0
    with manifest.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["audio_path", "reference", "speaker_id"])
        writer.writeheader()
        for index, example in enumerate(dataset):
            if index >= args.count:
                break
            audio = example["audio"]
            relative_path = f"sample-{index + 1:04d}.wav"
            sf.write(args.output / relative_path, audio["array"], audio["sampling_rate"])
            writer.writerow(
                {
                    "audio_path": relative_path,
                    "reference": example["transcription"],
                    "speaker_id": example.get("speaker_id", ""),
                }
            )
            saved_count += 1
    print(f"Saved {saved_count} samples and references to {args.output}")
    print("Review the dataset card and attribution/license terms before using the data in your report.")


if __name__ == "__main__":
    main()
