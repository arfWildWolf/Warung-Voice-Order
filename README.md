# Warung Voice Order

A real-time Indonesian voice-ordering prototype for small food-stall vendors. It streams microphone audio from the browser to a local Python server, runs Whisper locally, updates a live transcript, and drafts recognized menu items for the vendor to confirm.

## Requirements

- Python 3.10+
- A microphone and a modern browser
- Internet access on first run to install dependencies and automatically fetch the Whisper model
- CPU is supported; inference runs on CPU with int8 quantization by default

The application does not send audio to a cloud speech-recognition service. The downloaded open-source model runs on the same machine as the app. The first inference downloads the model automatically through faster-whisper. After that download, model inference can run offline.

## Run the app

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000`, allow microphone access, and speak an order in Indonesian. Audio streams in roughly 0.75-second PCM chunks. A latest-buffer-only worker transcribes a five-second live window; stale inferences are discarded when newer audio arrives. Silero VAD commits the current transcript after more than 0.6 seconds of silence, or when the window fills, then resets the active buffer. The final model still reprocesses the full clip when recording stops. The order list is a draft, not an automatic transaction.

The live pass uses the multilingual `base` Whisper model for responsive partial transcripts. When recording stops, a medium Indonesian model reprocesses the full clip. Both passes use Silero VAD, Indonesian decoding, menu-derived hotwords, and a menu-derived initial prompt. Model inference remains local.

The transcript snapper uses the exact menu list and fuzzy matching to discard unrecognized speech. The cart parser supports additions, exact-quantity updates, decrements, and cancellations. Review the cleaned transcript and confirm the draft with the customer.

Set `ASR_LIVE_MODEL` and `ASR_FINAL_MODEL` before starting the server to select other faster-whisper-compatible models. For example:

```powershell
$env:ASR_LIVE_MODEL = "base"
$env:ASR_FINAL_MODEL = "cahya/faster-whisper-medium-id"
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

The interface uses system fonts and does not request third-party web resources.

Open **Evaluation telemetry** to enter a reference transcript. After a recording stops, the app calculates WER against the final raw ASR hypothesis and records latency from latest server chunk receipt through transcript rendering. Records are stored locally as JSONL at `%LOCALAPPDATA%\WarungVoiceOrder\asr_metrics.jsonl` by default. Use **Export JSONL** to download the records. Set `ASR_TELEMETRY_PATH` to choose another local path.

## Fetch evaluation audio through the dataset API

The evaluation set is fetched programmatically from the public Indonesian split of Google FLEURS on Hugging Face. No manual audio download is required:

```powershell
python scripts/fetch_fleurs.py --count 30
```

Read the FLEURS dataset card and follow its attribution/license requirements before redistributing or including samples in a report. The dataset is for offline technical evaluation; it is not used for live ASR inference.

## Technical evaluation

Run a local WER and inference-time evaluation on the fetched samples:

```powershell
python scripts/evaluate.py --manifest data/fleurs-id/references.csv --model base
```

For the project's required environmental comparison, record a clean-speech baseline, then repeat with a controlled noise condition (for example, a second speaker or vendor-stall ambience played at a documented volume and distance). Report WER, mean inference time, and the app's displayed audio/inference durations for each condition. Preserve the same reference transcripts and model for both conditions.

## User testing

Recruit at least five real food-stall vendors or people who regularly take orders, and ask them to use the application on realistic sample orders. With consent, record task completion, ease of use, transcript/order corrections, and feedback. Do not invent user-test data. Compare the observed order errors and latency with the technical results in the report.

## Tests

```powershell
python -m unittest discover -s tests -v
```
