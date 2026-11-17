import unittest
from unittest.mock import patch

import numpy as np
from fastapi.testclient import TestClient

import app


class StreamingEndpointTests(unittest.TestCase):
    def test_updates_transcript_during_speech_and_finalizes_on_stop(self):
        client = TestClient(app.app)
        audio = np.zeros(24_000, dtype="<i2").tobytes()
        with patch("app.transcribe", return_value=("dua bakso", 0.12)):
            with client.websocket_connect("/ws/transcribe") as websocket:
                websocket.send_bytes(audio)
                partial = websocket.receive_json()
                self.assertEqual(partial["type"], "partial")
                self.assertEqual(partial["text"], "dua bakso")
                self.assertEqual(partial["audio_seconds"], 1.5)

                websocket.send_json({"type": "stop"})
                final = websocket.receive_json()
                self.assertEqual(final["type"], "final")
                self.assertEqual(final["order"], [{"item": "bakso", "quantity": 2}])
                self.assertGreaterEqual(final["update_latency_seconds"], 0)


if __name__ == "__main__":
    unittest.main()
