import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import app
import asr_telemetry


class TelemetryTests(unittest.TestCase):
    def test_records_wer_and_chunk_latency_as_jsonl(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "metrics.jsonl"
            record = asr_telemetry.record_evaluation(
                "session-1",
                "bakso nasi goreng",
                "bakso goreng",
                [0.2, 0.4],
                path=path,
            )

            stored = json.loads(path.read_text(encoding="utf-8").strip())

        self.assertAlmostEqual(record["wer"], 1 / 3)
        self.assertEqual(stored["session_id"], "session-1")
        self.assertEqual(stored["reference"], "bakso nasi goreng")
        self.assertEqual(stored["chunk_latencies_seconds"], [0.2, 0.4])
        self.assertAlmostEqual(stored["mean_chunk_latency_seconds"], 0.3)

    def test_wer_ignores_case_punctuation_and_extra_whitespace(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "metrics.jsonl"
            record = asr_telemetry.record_evaluation(
                "session-norm",
                "dua bakso nasi goreng",
                "Dua bakso,  nasi goreng!",
                [0.25],
                path=path,
            )

        self.assertEqual(record["wer"], 0.0)

    def test_rejects_invalid_chunk_latency(self):
        with self.assertRaisesRegex(ValueError, "finite, non-negative"):
            asr_telemetry.record_evaluation(
                "session-1",
                "bakso",
                "bakso",
                [-0.1],
            )

    def test_api_logs_and_exports_evaluation_record(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "metrics.jsonl"
            with patch("asr_telemetry.telemetry_path", return_value=path):
                with patch("app.telemetry_path", return_value=path):
                    client = TestClient(app.app)
                    response = client.post(
                        "/api/telemetry",
                        json={
                            "session_id": "session-2",
                            "reference": "dua bakso",
                            "hypothesis": "dua bakso",
                            "chunk_latencies_seconds": [0.8],
                        },
                    )
                    exported = client.get("/api/telemetry/export")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["wer"], 0)
        self.assertEqual(exported.status_code, 200)
        self.assertEqual(
            json.loads(exported.text)["session_id"],
            "session-2",
        )

    def test_get_telemetry_returns_empty_when_missing_and_lists_records(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "metrics.jsonl"
            with patch("asr_telemetry.telemetry_path", return_value=path):
                with patch("app.telemetry_path", return_value=path):
                    client = TestClient(app.app)
                    empty_resp = client.get("/api/telemetry")
                    self.assertEqual(empty_resp.status_code, 200)
                    self.assertEqual(empty_resp.json()["records"], [])
                    self.assertEqual(empty_resp.json()["summary"]["count"], 0)
                    self.assertIsNone(empty_resp.json()["summary"]["mean_wer"])

                    client.post(
                        "/api/telemetry",
                        json={
                            "session_id": "session-a",
                            "reference": "dua bakso",
                            "hypothesis": "dua bakso",
                            "chunk_latencies_seconds": [0.4, 0.6],
                        },
                    )
                    client.post(
                        "/api/telemetry",
                        json={
                            "session_id": "session-b",
                            "reference": "dua bakso",
                            "hypothesis": "tiga bakso",
                            "chunk_latencies_seconds": [1.0],
                        },
                    )
                    populated = client.get("/api/telemetry")

        self.assertEqual(populated.status_code, 200)
        body = populated.json()
        self.assertEqual(body["summary"]["count"], 2)
        self.assertAlmostEqual(body["summary"]["mean_wer"], 0.25)
        self.assertAlmostEqual(body["summary"]["mean_chunk_latency_seconds"], 0.75)
        self.assertEqual(len(body["records"]), 2)

    def test_telemetry_path_uses_xdg_data_home_on_linux(self):
        with patch.dict(
            "os.environ",
            {"XDG_DATA_HOME": "/tmp/custom-xdg-data"},
            clear=True,
        ):
            resolved = asr_telemetry.telemetry_path()
        self.assertEqual(
            resolved,
            Path("/tmp/custom-xdg-data/WarungVoiceOrder/asr_metrics.jsonl"),
        )

    def test_benchmarks_endpoint_reads_json_and_marks_pending_final_model(self):
        with tempfile.TemporaryDirectory() as directory:
            bench_dir = Path(directory)
            sample_report = {
                "model": "base",
                "samples": 8,
                "wer": 0.3252,
                "cer": 0.1122,
                "substitutions": 35,
                "deletions": 1,
                "insertions": 4,
                "mean_inference_seconds": 0.6,
                "rtf": 0.06,
            }
            (bench_dir / "fleurs-base.json").write_text(
                json.dumps(sample_report), encoding="utf-8"
            )
            with patch("app.benchmarks_dir", return_value=bench_dir):
                client = TestClient(app.app)
                response = client.get("/api/benchmarks")

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(len(body["models"]), 1)
        self.assertEqual(body["models"][0]["model"], "base")
        self.assertEqual(body["pending"][0]["model"], app.FINAL_MODEL_NAME)
        self.assertEqual(body["config"]["fuzzy_threshold"], 85)

    def test_benchmarks_endpoint_clears_pending_when_final_model_is_measured(self):
        with tempfile.TemporaryDirectory() as directory:
            bench_dir = Path(directory)
            final_report = {
                "model": app.FINAL_MODEL_NAME,
                "samples": 8,
                "wer": 0.065,
                "cer": 0.0107,
                "substitutions": 6,
                "deletions": 2,
                "insertions": 0,
                "mean_inference_seconds": 4.931,
                "rtf": 0.4921,
            }
            (bench_dir / "fleurs-medium-id.json").write_text(
                json.dumps(final_report), encoding="utf-8"
            )
            with patch("app.benchmarks_dir", return_value=bench_dir):
                client = TestClient(app.app)
                response = client.get("/api/benchmarks")

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(len(body["models"]), 1)
        self.assertEqual(body["models"][0]["model"], app.FINAL_MODEL_NAME)
        self.assertEqual(body["pending"], [])

    def test_benchmarks_endpoint_ignores_non_wer_benchmark_files(self):
        with tempfile.TemporaryDirectory() as directory:
            bench_dir = Path(directory)
            (bench_dir / "fleurs-base.json").write_text(
                json.dumps(
                    {
                        "model": "base",
                        "samples": 8,
                        "wer": 0.3252,
                        "cer": 0.1122,
                        "substitutions": 35,
                        "deletions": 1,
                        "insertions": 4,
                        "mean_inference_seconds": 0.601,
                        "rtf": 0.06,
                    }
                ),
                encoding="utf-8",
            )
            (bench_dir / "live-window-latency.json").write_text(
                json.dumps(
                    {
                        "benchmark_type": "live_window_latency",
                        "model": "base",
                        "speech_window_count": 20,
                    }
                ),
                encoding="utf-8",
            )
            with patch("app.benchmarks_dir", return_value=bench_dir):
                client = TestClient(app.app)
                response = client.get("/api/benchmarks")

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(len(body["models"]), 1)
        self.assertEqual(body["models"][0]["model"], "base")

    def test_load_evaluations_skips_corrupted_jsonl_lines(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "metrics.jsonl"
            path.write_text(
                '{"session_id":"ok","wer":0.2,"mean_chunk_latency_seconds":0.5}\n'
                "{truncated-json\n"
                '"not-a-dict"\n',
                encoding="utf-8",
            )
            loaded = asr_telemetry.load_evaluations(path)

        self.assertEqual(loaded["summary"]["count"], 1)
        self.assertAlmostEqual(loaded["summary"]["mean_wer"], 0.2)
        self.assertAlmostEqual(loaded["summary"]["mean_chunk_latency_seconds"], 0.5)
        self.assertEqual(loaded["records"][0]["session_id"], "ok")


if __name__ == "__main__":
    unittest.main()
