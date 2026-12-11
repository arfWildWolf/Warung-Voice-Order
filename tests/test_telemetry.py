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


if __name__ == "__main__":
    unittest.main()
