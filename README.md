# Warung Voice Order

A real-time Indonesian voice-ordering prototype for small food-stall vendors. It streams microphone audio from the browser to a local Python server, runs Whisper locally, updates a live transcript, and drafts recognized menu items for the vendor to confirm.

## Requirements

- Python 3.10+
- A microphone and a modern browser
- Internet access on first run to install dependencies and automatically fetch the Whisper model
- CPU is supported; inference runs on CPU with int8 quantization by default

The application does not send audio to a cloud speech-recognition service. The downloaded open-source model runs on the same machine as the app. The first inference downloads the model automatically through faster-whisper. On subsequent runs, `load_model()` tries `local_files_only=True` first to load cached weights without a Hub model check; for `cahya/faster-whisper-medium-id`, export `HF_HUB_OFFLINE=1` before starting Uvicorn or `scripts/evaluate.py` to also skip the lightweight metadata check on its fallback `openai/whisper-tiny` tokenizer. Zero audio ever leaves the machine.

## Run the app

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000`, allow microphone access, and speak an order in Indonesian. Audio streams in roughly 0.75-second PCM chunks. A latest-buffer-only worker transcribes a five-second live window. Chunks that arrive during an inference wait for the next pass, which always starts from the newest audio. Silero VAD commits the current transcript after more than 0.6 seconds of silence, or when the window fills, then resets the active buffer. The final model still reprocesses the full clip when recording stops. The order list is a draft, not an automatic transaction.

The live pass uses the multilingual `base` Whisper model for responsive partial transcripts. When recording stops, a medium Indonesian model reprocesses the full clip. Both passes use Silero VAD, Indonesian decoding, menu-derived hotwords, and a menu-derived initial prompt. Model inference remains local.

The transcript snapper uses the exact menu list and fuzzy matching to discard unrecognized speech. The cart parser supports additions, exact-quantity updates, decrements, and cancellations. Review the cleaned transcript and confirm the draft with the customer.

Set `ASR_LIVE_MODEL` and `ASR_FINAL_MODEL` before starting the server to select other faster-whisper-compatible models. For example:

```powershell
$env:ASR_LIVE_MODEL = "base"
$env:ASR_FINAL_MODEL = "cahya/faster-whisper-medium-id"
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

The interface uses a three-view Bento Grid workspace (**Live Order**, **Evaluation & Benchmarks**, and **System & Guide**) with an **EN / ID** language toggle, a **Light / Dark** theme toggle, and manual Order Draft controls (`+`, `-`, remove, tap-to-add menu keys, and **Confirm order**). It bundles self-hosted fonts locally under `static/fonts/` and does not request third-party web resources.

Open **Evaluation & Benchmarks** to enter a reference transcript for the latest live session, inspect saved WER and chunk latency runs, and review offline FLEURS benchmarks. After a recording stops, the app calculates normalized WER against the final raw ASR hypothesis and records latency of speech-bearing partial updates from latest server chunk receipt through transcript rendering. Silence-only VAD updates (`has_speech: false`) and the final pass are not counted. Records are stored locally as JSONL at `%LOCALAPPDATA%\WarungVoiceOrder\asr_metrics.jsonl` on Windows, or `$XDG_DATA_HOME/WarungVoiceOrder/asr_metrics.jsonl` (`~/.local/share/WarungVoiceOrder/asr_metrics.jsonl` by default) on Linux/macOS. Use **Export JSONL** to download the records. Set `ASR_TELEMETRY_PATH` to choose another local path.

## Fetch evaluation audio through the dataset API

The evaluation set is fetched programmatically from the public Indonesian split of Google FLEURS on Hugging Face. No manual audio download is required:

```powershell
python scripts/fetch_fleurs.py --count 8
```

Read the FLEURS dataset card and follow its attribution/license requirements before redistributing or including samples in a report. The dataset is for offline technical evaluation; it is not used for live ASR inference.

## Technical evaluation

Run a local WER, CER, S/D/I, inference-time, and RTF evaluation on the fetched samples:

```powershell
python scripts/evaluate.py --manifest data/fleurs-id/references.csv --model base --json-out benchmarks/fleurs-base.json
```

Pass `--menu-prompt` to include the warung menu hotwords and initial prompt, or `--local-files-only` (with `HF_HUB_OFFLINE=1` set for models that fall back to `openai/whisper-tiny`'s tokenizer) to evaluate already-cached models without network metadata checks.

To reproduce the live streaming window timing benchmark (mirroring `app.py`'s `if has_speech:` VAD + Whisper `base` branch with menu prompts active):

```powershell
python scripts/bench_live_windows.py --manifest data/fleurs-id/references.csv --clip-count 4 --repeats 3 --json-out benchmarks/live-window-latency.json
```

For the project's required environmental comparison, record a clean-speech baseline, then repeat with a controlled noise condition (for example, a second speaker or vendor-stall ambience played at a documented volume and distance). Report WER, mean inference time, and the app's displayed audio duration and latency for each condition. Preserve the same reference transcripts and model for both conditions.

## User testing

Recruit at least five real food-stall vendors or people who regularly take orders, and ask them to use the application on realistic sample orders. With consent, record task completion, ease of use, transcript/order corrections, and feedback. Do not invent user-test data. Compare the observed order errors and latency with the technical results in the report.

## Tests

```powershell
python -m unittest discover -s tests -v
```

## Technical guide

These notes describe the current implementation. Editable diagrams live in `docs/assets/puml/`. Rendered PNGs live in `docs/assets/diagrams/`.

### Runtime architecture

The browser opens an `AudioContext` at the microphone's native sample rate and `static/pcm-worklet.js` downsamples mono frames to 16 kHz Float32 (plus RMS level metering) before posting them to `static/app.js`, avoiding fixed-16 kHz `AudioContext` mismatches on 48 kHz microphones (such as Firefox).
The frontend groups 12,000 samples into signed 16-bit PCM WebSocket chunks. Each chunk represents about 0.75 seconds.
`app.py` retains the full recording for final refinement. A separate live ring caps at five seconds.

Each WebSocket session runs one latest-snapshot worker. New chunks update the ring during VAD or Whisper inference.
The worker sends the result of the pass it just finished, then takes the newest ring state instead of queuing old snapshots.
Silero VAD detects speech and trailing silence. A pause over 0.6 seconds commits the phrase.
A full five-second ring also commits the phrase. Both events reset the active ring.

The live pass defaults to multilingual `base`. The final pass defaults to `cahya/faster-whisper-medium-id`.
`ASR_LIVE_MODEL` and `ASR_FINAL_MODEL` select separate models. `ASR_MODEL` supplies their shared fallback.
`ASR_DEVICE` selects the device and defaults to `cpu`. Model loading uses `int8`.
Both passes use local `faster-whisper` with `language="id"`, `beam_size=1`, and `best_of=1`.
They also use `vad_filter=True`, `condition_on_previous_text=False`, and `without_timestamps=True`.
Menu items and order modifiers populate `hotwords` and `initial_prompt`.
`transcribe()` strips prompt echoes such as `Kata pesanan` or `Pesanan warung dalam bahasa Indonesia` and keeps the rest of the hypothesis. Menu names said in menu order are not treated as echoes.

The live hypothesis is normalized and grounded against `MENU_ITEMS`. Committed segments emit only canonical menu mentions and valid order commands.
The parser handles Indonesian number words, common enclitics, joined item spellings, and supported commands.
RapidFuzz checks windows of one to four tokens. A fuzzy match needs a score of at least 85. Speech aliases must match exactly.
Unmatched chatter does not create cart entries.

The backend sends committed `segments` with an `intent` and phrase `text`. It sends active hypotheses separately in `partial` (using `snap_transcript(live_text)` and falling back to the raw trimmed `live_text` when no menu item has been grounded yet).
Customer order renders committed segments as intent-colored bubbles. A dashed `LISTENING / PARTIAL` bubble shows active text.
Order draft updates from committed text, not every changing hypothesis. Stop triggers final local inference.
The final pass replaces live bubbles and cart data with refined results.

### Cart and command semantics

`parse_order()` processes grounded menu mentions in transcript order:

- **ADD** adds the stated quantity. It defaults to one.
- **SET_EXACT** overwrites quantity when `aja` or `doang` sits next to the quantity, as in `dua nasi goreng aja` or `dua aja nasi goreng`.
- **DECREMENT** subtracts quantity when `kurang` precedes the quantity after the dish name, as in `bakso kurang dua`. Before the dish name, `kurang` must sit directly before the quantity or the dish (`kurang satu bakso`, `kurang bakso`), so taste requests like `kurang pedas` do not decrement the next dish. Zero or negative results remove the item.
- **REMOVE_ALL** removes an item when associated with `gajadi`, `batal`, or `cancel`.

The bubble segmenter groups items with assigned quantities and nearby commands. Commas and semicolons separate clauses for both the bubbles and the cart.
Bubble styles show parser intent. They do not implement a separate cart.
The cart returned by `parse_order()` remains authoritative.

The server recomputes the cart from cumulative committed text. Diagram item states describe parser outcomes, not persisted objects.
Clear empties Customer order bubbles and the Order draft. UI text uses `textContent`.
Transcript content therefore remains text rather than interpreted markup.

### Normalization and menu grounding

`MENU_ITEMS` in `order_parser.py` is the canonical menu list. `/api/menu`, Whisper prompts, and fuzzy matching share it.
`_normalize_tokens()` lowercases input and strips punctuation. It converts configured Indonesian number words to digits.
It maps `se` and `seporsi` to one. It also removes `-nya`, `-ya`, `-dong`, and `-deh` when a stem remains.

`_menu_mentions()` compares compact one- to four-token windows with canonical names and speech aliases.
It rejects number and command tokens as menu candidates. Fuzzy scores must reach 85. Aliases need an exact match.
Overlaps resolve by score and length. Results remain in transcript order.
`snap_transcript()` emits canonical names plus valid quantities and commands.
`transcript_segments()` returns phrase text and an intent for UI styling.

### Evaluation telemetry

The server provides `latest_audio_chunk_received_at_ms`. The browser updates transcript and order DOM before measuring.
At the next animation frame, it subtracts the server timestamp from `Date.now()`.
The UI displays milliseconds and seconds. Only speech-bearing partial updates (`has_speech: true`) are measured, so silence-only VAD updates (`has_speech: false`) and the slower final pass do not skew chunk latency. Evaluation requests include those measurements.

The **Score latest live session** panel accepts a reference transcript. `POST /api/telemetry` compares it with the final raw hypothesis, `GET /api/telemetry` returns saved records and summary aggregates, and `GET /api/benchmarks` exposes local FLEURS JSON reports for the **Evaluation & Benchmarks** view.
`compute_wer()` calls `jiwer.wer` after both texts are lowercased and stripped of punctuation and extra spaces. The endpoint rejects negative or non-finite latencies.
It appends each JSON record to a local JSONL file.
The default path is `%LOCALAPPDATA%\WarungVoiceOrder\asr_metrics.jsonl` on Windows, or `$XDG_DATA_HOME/WarungVoiceOrder/asr_metrics.jsonl` (defaulting to `~/.local/share/WarungVoiceOrder/asr_metrics.jsonl`) when `LOCALAPPDATA` is unset.
`ASR_TELEMETRY_PATH` overrides the path. `GET /api/telemetry/export` returns the file.
A thread lock protects reads and appends inside the server process.

FLEURS utilities support offline evaluation only. They are not part of live inference.
`scripts/fetch_fleurs.py` downloads a dataset split and writes audio plus a CSV manifest.
`scripts/evaluate.py` loads a local faster-whisper model with aligned decoding flags (`beam_size=1`, `best_of=1`, `vad_filter=True`, `condition_on_previous_text=False`, `without_timestamps=True`, optional `--menu-prompt`) and reports normalized WER, S/D/I counts, CER, mean inference time, and RTF, with optional `--json-out` export.
Follow the dataset's attribution and license requirements.

### File, class, and function reference

#### Python application and parser

- **`app.py`**
  - `EvaluationPayload` validates the telemetry request fields and latency list.
  - `load_model(final=False)` lazily constructs and caches the selected `WhisperModel`, trying `local_files_only=True` first to load cached weights before falling back to a first-run download (export `HF_HUB_OFFLINE=1` to also skip fallback tokenizer metadata checks for `cahya/faster-whisper-medium-id`).
  - `transcribe(audio, final=False)` runs Indonesian VAD-filtered decoding. It joins returned segment text and strips prompt echoes.
  - `detect_speech_activity(audio)` runs faster-whisper's Silero VAD. It reports speech and trailing-pause status.
  - `home()` serves `static/index.html`. `menu()` returns the canonical menu.
  - `benchmarks_dir()` resolves `ASR_BENCHMARKS_DIR` or `benchmarks/`. `get_benchmarks()` (`GET /api/benchmarks`) reads cached offline WER/CER/RTF benchmark JSON reports (ignoring non-WER timing logs like `live-window-latency.json`) and marks an unbenchmarked default final model as pending download.
  - `list_telemetry()` (`GET /api/telemetry`) returns saved JSONL evaluation records and summary metrics.
  - `save_telemetry(payload)` (`POST /api/telemetry`) persists metrics in a worker thread. It maps validation errors to HTTP 422.
  - `export_telemetry()` (`GET /api/telemetry/export`) serves local JSONL. It returns HTTP 404 when no metrics exist.
  - `transcribe_stream(websocket)` receives chunk metadata and PCM. It tracks full-session and bounded live audio.
  - Nested `append_live_chunk()` caps the ring. `discard_live_chunks_through()` removes committed samples.
  - Nested `send_update()` serializes segments, partial text, cart, latency, and chunk metadata.
  - Nested `inference_worker()` runs VAD and local inference. It handles commits, resets, and final refinement.
  - Disconnect cleanup cancels an unfinished worker and awaits its task.
- **`order_parser.py`**
  - `MENU_ITEMS`, `ORDER_MODIFIERS`, `NUMBER_WORDS`, and `SPEECH_ALIASES` define the canonical vocabulary.
  - `_CANCELLATION_WORDS`, `_CANCELLATION_PAIRS`, `_VALID_COMMAND_WORDS`, and `_CONNECTORS` define parser rules.
  - Compact menu and alias maps support joined-word matching.
  - `MenuMention` stores offsets, canonical item, fuzzy score, and optional inline quantity.
  - `_strip_enclitic()` removes supported suffixes. `_normalize_tokens()` normalizes text, numbers, and suffixes.
  - `normalize_transcript()` exposes normalized tokens. `_menu_mentions()` finds scored menu windows and resolves overlaps.
  - `snap_transcript()` emits grounded names and supported commands. `_quantity_tokens()` locates quantities.
  - `_cancellation_start()` and `_has_cancellation()` detect cancellation wording.
  - `_prefix_cancels_item()` and `_trailing_cancels_item()` select the cancellation target.
  - `_assign_quantities()` associates quantities with mentions. It accounts for command markers and connectors.
  - `_transcript_clause_segments()` builds menu phrases and intents. `transcript_segments()` splits display clauses.
  - `parse_order()` applies cart intents. It returns positive quantities as `{"item": ..., "quantity": ...}` records.
- **`asr_telemetry.py`**
  - `_WRITE_LOCK` serializes reads and appends inside the process.
  - `compute_wer()` calculates normalized WER via `jiwer.wer` (lowercase, no punctuation, collapsed spaces).
  - `telemetry_path()` resolves `ASR_TELEMETRY_PATH`, `%LOCALAPPDATA%\WarungVoiceOrder\asr_metrics.jsonl`, or XDG `$XDG_DATA_HOME/WarungVoiceOrder/asr_metrics.jsonl` (`~/.local/share/...`).
  - `load_evaluations()` reads saved JSONL records and computes summary count, mean WER, and mean chunk latency.
  - `record_evaluation()` validates inputs and calculates WER and mean latency.
  - It creates the output directory and appends one UTF-8 JSONL record.

#### Browser and command-line modules

- **`static/index.html`** defines the three-view Bento Grid shell (**Live Order**, **Evaluation & Benchmarks**, and **System & Guide**), EN/ID language switch, Light/Dark color-scheme toggle, transcript bubbles container, manual Order Draft controls, evaluation telemetry tile, and canonical menu quick-add chips.
- **`static/app.js`**
  - `applySchemeMeta()` and `toggleColorScheme()` manage two-state Light/Dark preference via `<meta name="color-scheme">` and `localStorage`.
  - `setActiveView()` switches between the three Bento views; `applyTranslations()` toggles EN/ID UI strings.
  - `loadMenu()`, `loadBenchmarks()`, and `loadTelemetry()` populate menu chips, FLEURS benchmark tables/bars, runtime config, and saved telemetry runs.
  - `setStatus()` and `updateLevelMeter()` update the listening indicator and live RMS meter.
  - `renderOrder()`, `adjustOrderItem()`, and `removeOrderItem()` manage the Order Draft, manual `+`/`-`/`×` adjustments, and confirmed order tickets.
  - `renderTranscriptBubbles()` builds intent-labeled cards and appends the active partial card.
  - `transmitQueuedSamples()` converts 16 kHz Float32 frames to signed int16 PCM and sends chunk metadata and audio.
  - `loadAudioWorklet()` checks browser support, fetch status, and JavaScript MIME type, including URL and content type in module errors.
  - `startRecording()` opens a native-rate `AudioContext`, loads the resampling worklet, opens the WebSocket, ignores out-of-order partials, and excludes silence-only updates (`has_speech: false`) from `sessionLatenciesSeconds`.
  - `finishRecording()` stops microphone tracks, drains the AudioWorklet queue (`flush`), closes `AudioContext`, transmits the last queued PCM chunk, disables `Clear` and Order Draft controls while `Finalizing`, and sends `{"type": "stop"}` to request final refinement.
  - `saveEvaluation()`, `exportTelemetryJsonl()`, and `resetSession()` handle telemetry persistence, JSONL download, and full session state resets.
- **`static/pcm-worklet.js`** defines `PcmCaptureProcessor`.
  - Its constructor reads `targetSampleRate` (16,000 Hz) and handles `flush` messages. `downsample()` converts native-rate microphone blocks to 16 kHz Float32; `process(inputs)` computes RMS and posts downsampled frames.
- **`static/styles.css`** styles the Bento Grid layout, self-hosted local variable fonts (`static/fonts/`), `light-dark()` + `prefers-color-scheme` theme tokens, container-query responsive tables, intent-colored transcript cards, kitchen-ticket order draft controls, 5×2 POS menu keys, and forced-colors / reduced-motion support.
- **`scripts/fetch_fleurs.py`** exposes `main()`. It validates sample count and streams the Indonesian FLEURS test split, saving WAV files and `references.csv`.
- **`scripts/evaluate.py`** exposes `main()` and `build_menu_prompt()`. It loads an int8 local model with aligned decoding flags and reports normalized WER, CER, S/D/I counts, mean inference time, and RTF, with optional `--menu-prompt`, `--local-files-only`, and `--json-out`.
- **`scripts/bench_live_windows.py`** benchmarks progressive live streaming windows (`0.75 s` to `4.50 s`) using `app.py`'s exact `if has_speech:` Silero VAD + Whisper `base` branch with menu prompts active, recording speech-bearing and silence-skip timings separately to JSON.
- **`requirements.txt`** declares FastAPI/Uvicorn, faster-whisper, RapidFuzz, NumPy, datasets, soundfile, jiwer, and httpx.

#### Tests

- `tests/test_order_parser.py` contains `ParseOrderTests`.
  Cases cover quantities, normalization, fuzzy matching, phrase intents, chatter, and cancellation.
- `tests/test_streaming.py` contains `TranscriptionConfigTests` and `StreamingEndpointTests`.
  Cases cover model options, live/final passes, partials, VAD commits, buffer limits, latest-only inference, and errors.
- `tests/test_telemetry.py` contains `TelemetryTests`.
  Cases cover JSONL, WER, latency validation, and HTTP save/export routes.

### Local PlantUML assets

The six PNG diagrams below were rendered locally from adjacent `.puml` sources.
Run `.\scripts\render_plantuml.ps1` to regenerate them.
The script uses an installed `plantuml` command when available.
Otherwise, it requires Java and downloads PlantUML 1.2023.13 into the temporary directory.
Set `$env:PLANTUML_JAR` to use an existing jar. Rendering sends no source to a diagram service.

#### 1. System context and component architecture

![System Context and Component Architecture](docs/assets/diagrams/01_system_context_component.png)

<details>
<summary>PlantUML source</summary>

```plantuml
@startuml
title System Context and Component Architecture
!pragma layout smetana
top to bottom direction
skinparam componentStyle rectangle
skinparam packageStyle rectangle
skinparam packageTitleAlignment center
skinparam shadowing false
skinparam dpi 150
skinparam nodesep 52
skinparam ranksep 54
skinparam defaultFontSize 12

actor "Warung vendor" as Vendor

package "Local workstation (zero audio leaves device)" as Workstation {
  package "Browser UI (localhost)" as Browser {
    component "Microphone" as Mic
    component "AudioWorklet\npcm-capture\n(native -> 16 kHz)" as Worklet
    component "app.js Bento UI\n0.75 s PCM chunks,\nbubbles, draft, eval" as JS
  }

  package "FastAPI local service (127.0.0.1:8000)" as Service {
    component "HTTP & WebSocket\n/ws/transcribe\n/api/menu, /api/telemetry,\n/api/benchmarks" as API
    component "Latest-snapshot worker\n5 s live ring +\nfull clip buffer" as Worker
    component "asr_telemetry.py\nnormalized WER +\nXDG JSONL store" as Telemetry
    component "benchmarks_dir()\nFLEURS JSON loader" as BenchLoader
    component "order_parser.py\nMENU_ITEMS, fuzzy >= 85,\naliases, segments, cart" as Parser
    component "faster-whisper (int8)\nbase (live)\nmedium-id (final)" as ASR
    component "Silero VAD\n0.6 s pause boundary\n(bundled ONNX)" as VAD
  }

  package "Local storage" as Storage {
    folder "Model cache\n(faster-whisper)" as Models
    database "Metrics JSONL\n(XDG / LocalAppData)" as Metrics
    folder "Benchmarks JSON\n(benchmarks/*.json)" as Bench
  }
}

Vendor -down-> Mic : speaks\nIndonesian
Mic -right-> Worklet : native\nPCM
Worklet -right-> JS : 16 kHz\nFloat32 + RMS

JS <--> API : PCM chunks + REST\npartial, final, menu, benchmarks & telemetry JSON

API -down-> Worker : append ring & clip\n(WS stream)
Worker ..> API : partial / final JSON
API -down-> Parser : /api/menu
API -down-> Telemetry : save / list / export
API -down-> BenchLoader : list reports

Worker -down-> Parser : snap / segment\n/ parse
Worker -down-> ASR : speech /\nfull clip
Worker -down-> VAD : <= 5 s\nsnapshot
Parser .right.> ASR : menu hotwords\n& initial_prompt

ASR -down-> Models : load cached int8\nweights
Telemetry <--> Metrics : read / append
BenchLoader -down-> Bench : read JSON

legend bottom
  All audio capture, VAD, Whisper decoding, grounding, and telemetry run locally on this workstation.
  load_model() tries local_files_only=True first; export HF_HUB_OFFLINE=1 to skip fallback tokenizer checks for medium-id.
endlegend
@enduml
```

</details>

#### 2. Real-time sequence

![Real-Time Streaming, Commit, and Final Refinement](docs/assets/diagrams/02_realtime_sequence.png)

<details>
<summary>PlantUML source</summary>

```plantuml
@startuml
title Real-Time Streaming, Commit, and Final Refinement
autonumber
skinparam shadowing false
skinparam dpi 150
skinparam maxMessageSize 220

actor Vendor
participant "Browser\n(AudioWorklet + app.js)" as UI
participant "FastAPI\nWebSocket" as WS
participant "Inference\nworker" as Worker
participant "Silero VAD" as VAD
participant "Whisper base\n(live)" as Live
participant "Order parser" as Parser
participant "Whisper medium-id\n(final)" as Final

Vendor -> UI : speaks Indonesian order

loop while recording, every 12,000 samples (0.75 s @ 16 kHz)
  UI -> WS : chunk id + int16 PCM (resampled from native rate)
  WS -> WS : append to full recording and 5 s ring
  WS -> Worker : start worker if idle
end

group latest snapshot worker (non-starving: emits finished pass before taking newer ring)
  Worker -> VAD : ring snapshot (<= 5 s)
  VAD --> Worker : has_speech? pause > 0.6 s?
  alt no speech in ring
    Worker -> Worker : commit pending live_text, clear ring
    Worker -> Parser : snap + segment + parse committed_text
    Parser --> Worker : segments + cart
    Worker --> WS : partial (has_speech=false)
    WS --> UI : silence update (excluded from latency)
  else speech found
    Worker -> Live : transcribe snapshot (int8, beam=1, best_of=1, menu prompts)
    Live --> Worker : raw partial_text
    alt pause > 0.6 s or ring holds 5 s
      Worker -> Worker : commit text, clear live_text & ring
    else
      Worker -> Worker : keep as active live_text
    end
    Worker -> Parser : snap(display), snap(live) or raw live_text,\nsegment + parse committed_text
    Parser --> Worker : partial + segments + cart
    Worker --> WS : partial (has_speech=true, bubbles, cart)
    WS --> UI : partial JSON (latency measured on rAF)
    UI --> Vendor : updated bubbles & draft
  end
end

Vendor -> UI : click Stop recording
UI -> UI : drain worklet queue (flush) + close AudioContext
UI -> WS : last queued PCM chunk + {"type": "stop"}
WS -> Worker : stop_requested = True
Worker -> Final : transcribe full recording (cahya/faster-whisper-medium-id)
Final --> Worker : final raw transcript
Worker -> Parser : snap + segment + parse final transcript
Parser --> Worker : final segments + cart
Worker --> WS : final (with raw asr_text)
WS --> UI : final JSON (enables Save metrics & Clear)
UI --> Vendor : review, adjust, or confirm order draft
@enduml
```

</details>

#### 3. Audio pipeline activity

![Audio, Grounding, and Cart Activity Flow](docs/assets/diagrams/03_audio_pipeline_activity.png)

<details>
<summary>PlantUML source</summary>

```plantuml
@startuml
title Audio, Grounding, and Cart Activity Flow
skinparam shadowing false
skinparam dpi 150
skinparam defaultFontSize 12

start
:Capture native-rate microphone frames;
:Resample to 16 kHz mono Float32 in AudioWorklet;

repeat
  :Accumulate ~0.75 s (12,000 samples) & send chunk_id + int16 PCM;
  :Append to full recording and 5 s live ring;
  note right
    Ring caps at 80,000 samples (5 s).
    No stale inference queue is kept.
  end note

  if (Inference worker busy?) then (yes)
    :Keep newest ring state for next pass;
  else (no)
    repeat
      :Snapshot latest ring;
      :Run Silero VAD (0.6 s pause boundary);
      if (Speech present?) then (yes)
        :Run local faster-whisper base (int8)\nlanguage=id, beam_size=1, best_of=1,\nvad_filter=True, condition_on_previous_text=False,\nwithout_timestamps=True, menu hotwords & prompt;
        if (Pause > 0.6 s or ring >= 5 s?) then (yes)
          :Append hypothesis to committed_text;\nclear live_text & reset ring;
        else (no)
          :Keep hypothesis as active live_text;
        endif
        :Normalize case, punctuation, number words,\nand enclitics (-nya, -ya, -dong, -deh);
        :Ground 1-4 token windows:\nRapidFuzz >= 85, exact SPEECH_ALIASES, st/st<N>;
        :Compute committed segments & cart\n(REMOVE_ALL / DECREMENT / SET_EXACT / ADD)\n+ partial = snap(live_text) or raw live_text;
        :Emit completed partial update (non-starving,\nhas_speech=true) & render UI;
      else (no)
        :Commit any pending live_text & clear ring;
        :Emit silence update (has_speech=false,\nexcluded from live latency);
      endif
    repeat while (Newer chunk arrived during pass?) is (yes)
    ->no;
  endif
repeat while (Recording continues?) is (yes)
->Stop clicked;

:Drain worklet queue, send final PCM chunk & stop signal;
:Transcribe full recorded clip with final model\n(cahya/faster-whisper-medium-id, int8);
:Snap, segment, parse, and emit final JSON\n(replaces live bubbles & Order Draft);
stop
@enduml
```

</details>

#### 4. Session and order-item state machines

![Session and Order Item State Machines](docs/assets/diagrams/04_state_machines.png)

<details>
<summary>PlantUML source</summary>

```plantuml
@startuml
title Session and Order Item State Machines
!pragma layout smetana
skinparam shadowing false
skinparam dpi 150
skinparam nodesep 95
skinparam ranksep 68
skinparam defaultFontSize 12

state "Session lifecycle (browser client + FastAPI WebSocket worker)" as Session {
  [*] --> Idle
  Idle -down-> Connecting : Click Start
  Connecting -up-> Idle : Mic / WS error
  Connecting -down-> Listening : Mic + WS open
  Listening -down-> Committed : Pause > 0.6 s,\n5 s ring, or\nsilence flush
  Committed -right-> Listening : Emit partial,\ncontinue
  Listening -right-> Finalizing : Click Stop\n(drain + stop)
  Listening -up-> Idle : WS close / error
  Finalizing : medium-id full-clip pass
  Finalizing -up-> Idle : final JSON\nor error
}

state "Order item state (per parse_order() pass)" as OrderItem {
  [*] --> Absent
  Absent -down-> Active : ADD /\nSET_EXACT
  Active --> Active : ADD (+qty) /\nSET_EXACT (=qty) /\nDECREMENT (> 0)
  Active -up-> Absent : REMOVE_ALL /\nDECREMENT (<= 0)
}
@enduml
```

</details>

#### 5. Class and module dependencies

![Classes, Modules, and Dependency Direction](docs/assets/diagrams/05_class_module_diagram.png)

<details>
<summary>PlantUML source</summary>

```plantuml
@startuml
title Classes, Modules, and Dependency Direction
!pragma layout smetana
set namespaceSeparator none
allowmixing
skinparam shadowing false
skinparam dpi 150
skinparam packageStyle rectangle
skinparam packageTitleAlignment right
skinparam classAttributeIconSize 0
skinparam nodesep 170
skinparam ranksep 78
skinparam defaultFontSize 12

package "Browser: static/app.js" {
  component "Browser UI functions\nloadMenu / loadBenchmarks / loadTelemetry\nrenderOrder / renderTranscriptBubbles\ncapture / WebSocket / telemetry handlers" as BrowserUI
}

package "Browser: static/pcm-worklet.js" {
  class PcmCaptureProcessor {
    +constructor(options)
    +downsample(input)
    +process(inputs)
  }
}

package "app.py" {
  class EvaluationPayload {
    +session_id: str
    +reference: str
    +hypothesis: str
    +chunk_latencies_seconds: list[float]
  }
  component "FastAPI routes & worker\nload_model / transcribe / VAD\n/api/menu, /api/benchmarks,\n/api/telemetry, /ws/transcribe" as FastAPIApplication
}

package "order_parser.py" {
  class MenuMention <<NamedTuple>> {
    +start: int
    +end: int
    +item: str
    +score: float
    +inline_quantity: int?
  }
  component "Parser functions\nnormalize / snap / segment / parse\nRapidFuzz >= 85, aliases & quantity helpers" as MenuGrounding
}

package "asr_telemetry.py" {
  component "Telemetry functions\ncompute_wer / telemetry_path\nload_evaluations / record_evaluation" as Telemetry
}

BrowserUI ..right..> PcmCaptureProcessor : loads &\nflush /\nPCM+RMS
BrowserUI ..down..> FastAPIApplication : HTTP + WS\nJSON
FastAPIApplication ..down..> EvaluationPayload : validates\nPOST body
FastAPIApplication ..down..> MenuGrounding : menu / snap /\nsegment / parse
FastAPIApplication ..right..> Telemetry : save / list\n/ export
MenuGrounding ..down..> MenuMention : builds /\nselects
@enduml
```

</details>

#### 6. Local deployment and speech-recognition boundary

![Local Deployment and Speech-Recognition Data Boundary](docs/assets/diagrams/06_local_deployment.png)

<details>
<summary>PlantUML source</summary>

```plantuml
@startuml
title Local Deployment and Speech-Recognition Data Boundary
!pragma layout smetana
top to bottom direction
skinparam shadowing false
skinparam dpi 150
skinparam packageStyle rectangle
skinparam packageTitleAlignment center
skinparam nodesep 78
skinparam ranksep 64
skinparam defaultFontSize 12

actor "Warung vendor" as Vendor

node "Same local workstation (zero audio leaves device)" as Local {
  package "Browser (localhost)" as Browser {
    artifact "Microphone capture" as Mic
    artifact "AudioWorklet + Bento UI\n(native -> 16 kHz PCM)" as UI
  }

  package "Python process (127.0.0.1:8000)" as Server {
    artifact "FastAPI HTTP / WebSocket" as API
    artifact "faster-whisper int8" as Whisper
    artifact "Silero VAD (bundled ONNX)" as VAD
    artifact "RapidFuzz + cart parser" as Parser
  }

  package "Local filesystem" as FS {
    folder "Model cache\n(faster-whisper)" as Cache
    folder "Offline eval audio\n(data/fleurs-id/)" as FleursData
    folder "Benchmarks JSON\n(benchmarks/*.json)" as BenchJSON
    database "JSONL telemetry\n(XDG / LocalAppData)" as Metrics
  }
}

cloud "Hugging Face Hub\n(bootstrap / optional eval)" as Hosting

Vendor -down-> Mic : speaks\nIndonesian
Mic -right-> UI : native\naudio
UI <--> API : localhost WebSocket + REST

API -down-> Whisper : speech / full clip
API -down-> VAD : <= 5 s ring
API -down-> Parser : /api/menu, snap,\nsegment, parse
Parser ..> API : grounded phrases\n& cart

Cache -up-> Whisper : load int8\nweights
Cache -[hidden]right-> BenchJSON
BenchJSON -[hidden]right-> Metrics
API -down-> BenchJSON : read JSON\nreports
API <--> Metrics : read / append\nJSONL
FleursData .up.> BenchJSON : evaluate.py &\nbench_live_windows.py

Hosting -up-> Cache : first-run fetch\n(skip w/ HF_HUB_OFFLINE=1)
Hosting -up-> FleursData : optional\nfetch_fleurs.py

legend bottom
  No external speech-recognition API is called. All live audio, VAD, ASR, and parsing execute locally.
  load_model() checks local cache first; set HF_HUB_OFFLINE=1 to avoid fallback tokenizer metadata checks for medium-id.
endlegend
@enduml
```

</details>

### Application screenshots

Locally captured UI screenshots live under `docs/assets/screenshots/`. See [README_SCREENSHOTS.md](docs/assets/screenshots/README_SCREENSHOTS.md) for capture notes.

![Live Order view showing intent-colored transcript bubbles and Order draft](docs/assets/screenshots/main_ui.png)

![Listening state with live RMS meter and dashed partial transcript bubble](docs/assets/screenshots/listening_partial.png)

![Evaluation and Benchmarks view displaying FLEURS model comparison and telemetry log](docs/assets/screenshots/evaluation_telemetry.png)
