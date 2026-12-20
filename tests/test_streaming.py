import sys
import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np
from fastapi.testclient import TestClient

import app
from order_parser import MENU_ITEMS, ORDER_MODIFIERS


class TranscriptionConfigTests(unittest.TestCase):
    def test_live_model_loads_with_int8_compute(self):
        whisper_model = Mock()
        with patch("app._models", {}):
            with patch.dict(
                sys.modules,
                {"faster_whisper": SimpleNamespace(WhisperModel=whisper_model)},
            ):
                model = app.load_model()

        self.assertIs(model, whisper_model.return_value)
        whisper_model.assert_called_once()
        self.assertEqual(
            whisper_model.call_args.kwargs["compute_type"],
            "int8",
        )
        self.assertTrue(whisper_model.call_args.kwargs["local_files_only"])

    def test_load_model_falls_back_to_download_when_not_cached_locally(self):
        downloaded_model = object()
        whisper_model = Mock(
            side_effect=[FileNotFoundError("not cached"), downloaded_model]
        )
        with patch("app._models", {}):
            with patch.dict(
                sys.modules,
                {"faster_whisper": SimpleNamespace(WhisperModel=whisper_model)},
            ):
                model = app.load_model()

        self.assertIs(model, downloaded_model)
        self.assertEqual(whisper_model.call_count, 2)
        self.assertTrue(whisper_model.call_args_list[0].kwargs["local_files_only"])
        self.assertNotIn("local_files_only", whisper_model.call_args_list[1].kwargs)

    def test_uses_indonesian_vad_and_menu_derived_prompts(self):
        model = Mock()
        model.transcribe.return_value = ([SimpleNamespace(text="bakso")], None)
        audio = np.zeros(16_000, dtype=np.float32)

        with patch("app.load_model", return_value=model) as load_model:
            text, _ = app.transcribe(audio)

        self.assertEqual(text, "bakso")
        load_model.assert_called_once_with(final=False)
        options = model.transcribe.call_args.kwargs
        self.assertEqual(options["language"], "id")
        self.assertEqual(options["beam_size"], 1)
        self.assertEqual(options["best_of"], 1)
        self.assertTrue(options["vad_filter"])
        self.assertFalse(options["condition_on_previous_text"])
        self.assertTrue(options["without_timestamps"])
        self.assertTrue(all(item in options["hotwords"] for item in MENU_ITEMS))
        self.assertTrue(all(item in options["hotwords"] for item in ORDER_MODIFIERS))
        self.assertTrue(all(item in options["initial_prompt"] for item in MENU_ITEMS))

    def test_transcribe_strips_prompt_echo_and_keeps_real_orders(self):
        cases = [
            (app.ASR_INITIAL_PROMPT, ""),
            ("Kata pesanan, kata pesanan, jauh,", "jauh,"),
            (
                "Pesanan warung dalam bahasa Indonesia. Dua nasi goreng dan satu es teh.",
                "Dua nasi goreng dan satu es teh.",
            ),
            (
                "Dua nasi goreng, satu es teh. Kata pesanan.",
                "Dua nasi goreng, satu es teh.",
            ),
            (
                "nasi goreng, mie goreng, ayam geprek",
                "nasi goreng, mie goreng, ayam geprek",
            ),
            (
                "es teh, teh tawar, kopi, air mineral",
                "es teh, teh tawar, kopi, air mineral",
            ),
            ("dua nasi goreng dan satu es teh", "dua nasi goreng dan satu es teh"),
        ]
        model = Mock()
        model.transcribe.side_effect = [
            ([SimpleNamespace(text=text)], None) for text, _ in cases
        ]
        audio = np.zeros(16_000, dtype=np.float32)

        with patch("app.load_model", return_value=model):
            for text, expected in cases:
                with self.subTest(text=text):
                    self.assertEqual(app.transcribe(audio)[0], expected)


class StreamingEndpointTests(unittest.TestCase):
    def test_menu_endpoint_uses_the_canonical_menu(self):
        response = TestClient(app.app).get("/api/menu")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["items"], MENU_ITEMS)

    def test_updates_transcript_during_speech_and_finalizes_on_stop(self):
        client = TestClient(app.app)
        audio = np.zeros(24_000, dtype="<i2").tobytes()
        with patch("app.detect_speech_activity", return_value=(True, False)):
            with patch(
                "app.transcribe",
                side_effect=[("dua bakso", 0.12), ("bakso 3 aja", 0.2)],
            ) as transcribe:
                with client.websocket_connect("/ws/transcribe") as websocket:
                    websocket.send_bytes(audio)
                    partial = websocket.receive_json()
                    self.assertEqual(partial["type"], "partial")
                    self.assertEqual(partial["text"], "2 bakso")
                    self.assertEqual(partial["segments"], [])
                    self.assertEqual(partial["partial"], "2 bakso")
                    self.assertEqual(partial["audio_seconds"], 1.5)

                    websocket.send_json({"type": "stop"})
                    final = websocket.receive_json()
                    self.assertEqual(final["type"], "final")
                    self.assertEqual(final["text"], "bakso 3 aja")
                    self.assertEqual(
                        final["segments"],
                        [{"text": "bakso 3 aja", "intent": "set_exact"}],
                    )
                    self.assertEqual(final["partial"], "")
                    self.assertEqual(
                        final["order"], [{"item": "bakso", "quantity": 3}]
                    )
                    self.assertGreaterEqual(final["update_latency_seconds"], 0)
                    self.assertEqual(transcribe.call_count, 2)
                    self.assertFalse(transcribe.call_args_list[0].args[1])
                    self.assertTrue(transcribe.call_args_list[1].args[1])

    def test_partial_updates_are_live_and_cart_actions_commit_once_after_pause(self):
        client = TestClient(app.app)
        audio = np.zeros(12_000, dtype="<i2").tobytes()
        speech_states = [(True, False), (True, False), (True, True)]
        transcripts = [
            ("dua bakso", 0.1),
            ("dua bakso", 0.1),
            ("dua bakso", 0.1),
            ("dua bakso", 0.2),
        ]
        with patch("app.detect_speech_activity", side_effect=speech_states):
            with patch("app.transcribe", side_effect=transcripts) as transcribe:
                with client.websocket_connect("/ws/transcribe") as websocket:
                    for chunk_id in range(1, 4):
                        websocket.send_json(
                            {"type": "audio_chunk", "chunk_id": chunk_id}
                        )
                        websocket.send_bytes(audio)
                        partial = websocket.receive_json()
                        self.assertEqual(partial["type"], "partial")
                        self.assertEqual(partial["chunk_id"], chunk_id)
                        if chunk_id < 3:
                            self.assertEqual(partial["order"], [])
                        else:
                            self.assertEqual(
                                partial["segments"],
                                [{"text": "2 bakso", "intent": "add"}],
                            )
                            self.assertEqual(
                                partial["order"],
                                [{"item": "bakso", "quantity": 2}],
                            )

                    websocket.send_json({"type": "stop"})
                    final = websocket.receive_json()
                    self.assertEqual(
                        final["order"], [{"item": "bakso", "quantity": 2}]
                    )
                    self.assertEqual(transcribe.call_count, 4)

    def test_slow_inference_skips_stale_snapshots_and_caps_audio_at_five_seconds(self):
        client = TestClient(app.app)
        audio = np.zeros(12_000, dtype="<i2").tobytes()
        inference_started = threading.Event()
        release_inference = threading.Event()
        input_sizes = []

        def delayed_transcribe(samples, final=False):
            input_sizes.append(samples.size)
            if not final and len(input_sizes) == 1:
                inference_started.set()
                release_inference.wait(timeout=3)
            return "dua bakso", 0.1

        with patch("app.detect_speech_activity", return_value=(True, False)):
            with patch("app.transcribe", side_effect=delayed_transcribe):
                with client.websocket_connect("/ws/transcribe") as websocket:
                    websocket.send_json({"type": "audio_chunk", "chunk_id": 1})
                    websocket.send_bytes(audio)
                    self.assertTrue(inference_started.wait(timeout=2))

                    for chunk_id in range(2, 9):
                        websocket.send_json(
                            {"type": "audio_chunk", "chunk_id": chunk_id}
                        )
                        websocket.send_bytes(audio)
                    time.sleep(0.1)
                    release_inference.set()

                    first = websocket.receive_json()
                    self.assertEqual(first["type"], "partial")
                    self.assertEqual(first["chunk_id"], 1)
                    self.assertEqual(first["partial"], "2 bakso")

                    latest = websocket.receive_json()
                    self.assertEqual(latest["type"], "partial")
                    self.assertEqual(latest["chunk_id"], 8)
                    self.assertEqual(
                        latest["order"], [{"item": "bakso", "quantity": 2}]
                    )

                    websocket.send_json({"type": "stop"})
                    websocket.receive_json()

        self.assertEqual(input_sizes[:2], [12_000, app.LIVE_WINDOW_SAMPLES])
        self.assertEqual(input_sizes[2], 8 * 12_000)

    def test_asr_failure_reports_error_and_closes_session(self):
        client = TestClient(app.app)
        audio = np.zeros(24_000, dtype="<i2").tobytes()
        with patch("app.detect_speech_activity", return_value=(True, False)):
            with patch(
                "app.transcribe", side_effect=RuntimeError("model unavailable")
            ):
                with patch("app.logger.exception"):
                    with client.websocket_connect("/ws/transcribe") as websocket:
                        websocket.send_bytes(audio)
                        error = websocket.receive_json()

        self.assertEqual(error["type"], "error")
        self.assertEqual(error["message"], "model unavailable")

    def test_silence_only_update_marks_has_speech_false(self):
        client = TestClient(app.app)
        audio = np.zeros(12_000, dtype="<i2").tobytes()
        with patch("app.detect_speech_activity", return_value=(False, False)):
            with patch("app.transcribe", return_value=("", 0.05)) as transcribe:
                with client.websocket_connect("/ws/transcribe") as websocket:
                    websocket.send_json({"type": "audio_chunk", "chunk_id": 1})
                    websocket.send_bytes(audio)
                    silence_update = websocket.receive_json()
                    self.assertEqual(silence_update["type"], "partial")
                    self.assertFalse(silence_update["has_speech"])
                    self.assertEqual(silence_update["order"], [])

                    websocket.send_json({"type": "stop"})
                    final = websocket.receive_json()
                    self.assertEqual(final["type"], "final")
                    self.assertEqual(transcribe.call_count, 1)

    def test_stop_during_vad_skips_live_transcription_and_runs_final(self):
        client = TestClient(app.app)
        audio = np.zeros(12_000, dtype="<i2").tobytes()
        vad_started = threading.Event()
        release_vad = threading.Event()

        def blocking_vad(_audio):
            vad_started.set()
            release_vad.wait(timeout=3)
            return True, False

        with patch("app.detect_speech_activity", side_effect=blocking_vad):
            with patch("app.transcribe", return_value=("dua bakso", 0.1)) as transcribe:
                with client.websocket_connect("/ws/transcribe") as websocket:
                    websocket.send_json({"type": "audio_chunk", "chunk_id": 1})
                    websocket.send_bytes(audio)
                    self.assertTrue(vad_started.wait(timeout=2))
                    websocket.send_json({"type": "stop"})
                    time.sleep(0.05)
                    release_vad.set()
                    final = websocket.receive_json()

        self.assertEqual(final["type"], "final")
        self.assertEqual(transcribe.call_count, 1)
        self.assertTrue(transcribe.call_args.args[1])

    def test_odd_length_pcm_frame_returns_error_message(self):
        client = TestClient(app.app)
        with client.websocket_connect("/ws/transcribe") as websocket:
            websocket.send_bytes(b"\x00\x01\x02")
            error = websocket.receive_json()

        self.assertEqual(error["type"], "error")
        self.assertIn("PCM", error["message"])


if __name__ == "__main__":
    unittest.main()
