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

Open `http://127.0.0.1:8000`, allow microphone access, and speak an order in Indonesian. Audio is sent continuously; the app refreshes its transcript about every 1.5 seconds and performs a final update when recording stops. The order list is a draft, not an automatic transaction.

The menu parser handles common cancellation phrases, recognizes a limited set of observed Whisper renderings, and uses conservative spelling/consonant-similarity matching for additional menu-name errors. No finite matcher can cover every possible pronunciation or transcription error; review the transcript and confirm the draft with the customer, especially when the match is uncertain.

The default model is the multilingual `base` Whisper model. To select another faster-whisper model, set `ASR_MODEL` before starting the server, for example:

```powershell
$env:ASR_MODEL = "small"
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

The interface uses system fonts and does not request third-party web resources.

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
