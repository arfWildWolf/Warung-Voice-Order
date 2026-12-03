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

## Technical guide

These notes describe the current implementation. Editable diagrams live in `docs/assets/puml/`. Rendered PNGs live in `docs/assets/diagrams/`.

### Runtime architecture

The browser captures mono audio at 16 kHz. `static/pcm-worklet.js` posts frames to `static/app.js`.
The frontend groups 12,000 samples into signed 16-bit PCM WebSocket chunks. Each chunk represents about 0.75 seconds.
`app.py` retains the full recording for final refinement. A separate live ring caps at five seconds.

Each WebSocket session runs one latest-snapshot worker. New chunks update the ring during VAD or Whisper inference.
The worker discards stale snapshots. It processes the newest ring state instead of queuing old audio.
Silero VAD detects speech and trailing silence. A pause over 0.6 seconds commits the phrase.
A full five-second ring also commits the phrase. Both events reset the active ring.

The live pass defaults to multilingual `base`. The final pass defaults to `cahya/faster-whisper-medium-id`.
`ASR_LIVE_MODEL` and `ASR_FINAL_MODEL` select separate models. `ASR_MODEL` supplies their shared fallback.
`ASR_DEVICE` selects the device and defaults to `cpu`. Model loading uses `int8`.
Both passes use local `faster-whisper` with `language="id"`, `beam_size=1`, and `best_of=1`.
They also use `vad_filter=True`, `condition_on_previous_text=False`, and `without_timestamps=True`.
Menu items and order modifiers populate `hotwords` and `initial_prompt`.

The live hypothesis is normalized and grounded against `MENU_ITEMS`. Only canonical menu mentions are emitted.
The parser handles Indonesian number words, common enclitics, joined item spellings, and supported commands.
RapidFuzz checks windows of one to four tokens. A match needs a score of at least 80.
Unmatched chatter does not create cart entries.

The backend sends committed `segments` with an `intent` and phrase `text`. It sends active hypotheses separately in `partial`.
Customer order renders committed segments as intent-colored bubbles. A dashed `LISTENING / PARTIAL` bubble shows active text.
Order draft updates from committed text, not every changing hypothesis. Stop triggers final local inference.
The final pass replaces live bubbles and cart data with refined results.

### Cart and command semantics

`parse_order()` processes grounded menu mentions in transcript order:

- **ADD** adds the stated quantity. It defaults to one.
- **SET_EXACT** overwrites quantity when `aja` or `doang` follows the quantity.
- **DECREMENT** subtracts quantity when `kurang` precedes it. Zero or negative results remove the item.
- **REMOVE_ALL** removes an item when associated with `gajadi`, `batal`, or `cancel`.

The bubble segmenter groups items with assigned quantities and nearby commands. Commas and semicolons separate display clauses.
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
It rejects number and command tokens as menu candidates. Scores must reach 80.
Overlaps resolve by score and length. Results remain in transcript order.
`snap_transcript()` emits canonical names plus valid quantities and commands.
`transcript_segments()` returns phrase text and an intent for UI styling.

### Evaluation telemetry

The server provides `latest_audio_chunk_received_at_ms`. The browser updates transcript and order DOM before measuring.
At the next animation frame, it subtracts the server timestamp from `Date.now()`.
The UI displays milliseconds and seconds. Evaluation requests include those measurements.

The Evaluation telemetry panel accepts a reference transcript. `/api/telemetry` compares it with the final raw hypothesis.
`jiwer.wer` calculates WER. The endpoint rejects negative or non-finite latencies.
It appends each JSON record to a local JSONL file.
The default path is `%LOCALAPPDATA%\WarungVoiceOrder\asr_metrics.jsonl`.
The user's home directory is the fallback when `LOCALAPPDATA` is unavailable.
`ASR_TELEMETRY_PATH` overrides the path. `/api/telemetry/export` returns the file.
A thread lock protects appends inside the server process.

FLEURS utilities support offline evaluation only. They are not part of live inference.
`scripts/fetch_fleurs.py` downloads a dataset split and writes audio plus a CSV manifest.
`scripts/evaluate.py` loads a local faster-whisper model and reports WER and mean inference time.
Follow the dataset's attribution and license requirements.

### File, class, and function reference

#### Python application and parser

- **`app.py`**
  - `EvaluationPayload` validates the telemetry request fields and latency list.
  - `load_model(final=False)` lazily constructs and caches the selected `WhisperModel`.
  - `transcribe(audio, final=False)` runs Indonesian VAD-filtered decoding. It joins returned segment text.
  - `detect_speech_activity(audio)` runs faster-whisper's Silero VAD. It reports speech and trailing-pause status.
  - `home()` serves `static/index.html`. `menu()` returns the canonical menu.
  - `save_telemetry(payload)` persists metrics in a worker thread. It maps validation errors to HTTP 422.
  - `export_telemetry()` serves local JSONL. It returns HTTP 404 when no metrics exist.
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
  - `_WRITE_LOCK` serializes writes inside the process.
  - `telemetry_path()` resolves the default path or `ASR_TELEMETRY_PATH`.
  - `record_evaluation()` validates inputs and calculates WER and mean latency.
  - It creates the output directory and appends one UTF-8 JSONL record.

#### Browser and command-line modules

- **`static/index.html`** defines the transcript container, status, latency, and recording controls.
  It also defines evaluation controls, the Order draft list, and the menu reference.
- **`static/app.js`**
- `loadMenu()` requests the local menu endpoint. `setStatus()` updates the listening indicator.
- `renderOrder()` safely replaces the draft list. `renderTranscriptBubbles()` builds intent-labeled cards.
- `renderTranscriptBubbles()` also appends the active partial card.
- `transmitQueuedSamples()` converts Float32 frames to signed int16 PCM. It sends chunk metadata and audio.
- `loadAudioWorklet()` checks browser support, fetch status, and JavaScript MIME type.
  It includes the URL and response type in module errors.
- `startRecording()` requests microphone access, loads the worklet, and opens the WebSocket.
  It renders partial/final messages and suppresses stale responses.
- `finishRecording()` flushes pending frames and closes audio resources. It can request final refinement.
- `saveEvaluation()` posts the reference, final hypothesis, and chunk latencies.
  Button handlers control capture, metrics, export, and clear actions.
- **`static/pcm-worklet.js`** defines `PcmCaptureProcessor`.
  Its constructor handles stop-flush messages. `process(inputs)` copies frames and keeps processing active.
- **`static/styles.css`** styles the page layout, responsive panels, status indicators, order rows, transcript bubbles, intent colors, and active partial state.
- **`scripts/fetch_fleurs.py`** exposes `main()`. It validates sample count and streams the Indonesian FLEURS test split.
  It saves WAV files and writes `references.csv`.
- **`scripts/evaluate.py`** exposes `main()`. It validates the manifest and loads an int8 CPU model.
  It transcribes 16 kHz samples and reports corpus WER and mean inference time.
- **`requirements.txt`** declares FastAPI/Uvicorn, faster-whisper, RapidFuzz, NumPy, datasets, soundfile, and jiwer.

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
left to right direction
skinparam componentStyle rectangle
skinparam packageStyle rectangle

actor "Warung vendor" as Vendor

node "Local workstation" as Workstation {
  package "Browser UI" {
    component "Microphone" as Mic
    component "AudioWorklet\nPCM capture" as Capture
    component "Live transcript\nbubbles and order draft" as UI
    component "Evaluation\ncontrols" as EvalUI
  }

  package "Local Python service" {
    component "FastAPI\nHTTP + WebSocket" as API
    component "Bounded audio ring\n+ latest-only worker" as Ring
    component "Silero VAD" as VAD
    component "faster-whisper\nlive + final models" as Whisper
    component "Lexical grounder\nRapidFuzz + normalizer" as Grounder
    component "Cart state parser\nADD / SET / DECREMENT / REMOVE" as Cart
    component "Evaluation telemetry\nWER + chunk latency" as Telemetry
  }

  folder "Local model cache" as Models
  database "Local JSONL metrics" as Metrics
}

Vendor --> Mic : speaks
Mic --> Capture : audio frames
Capture --> API : PCM WebSocket chunks
API --> Ring
Ring --> VAD : latest <= 5 s window
VAD --> Whisper : speech / pause decision
Whisper --> Grounder : Indonesian hypothesis
Grounder --> Cart : canonical menu phrases
Cart --> API : committed order
API --> UI : partial, bubbles, cart JSON
UI --> Vendor : live feedback
EvalUI --> API : reference + metrics
API --> Telemetry
Telemetry --> Metrics : append JSONL
Whisper --> Models : load cached weights

note bottom of Workstation
Audio inference and cart processing run on this workstation.
No live speech-recognition API is called.
end note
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

actor Vendor
participant "Browser microphone" as Mic
participant "AudioWorklet" as Worklet
participant "Frontend UI" as UI
participant "FastAPI WebSocket" as WS
participant "Bounded ring + worker" as Worker
participant "Silero VAD" as VAD
participant "Local Whisper" as ASR
participant "Menu snapper" as Snap
participant "Cart parser" as Cart

Vendor -> Mic : Speak Indonesian order
Mic -> Worklet : PCM frames
loop While recording (about 0.75 s chunks)
  Worklet -> UI : Float32 audio block
  UI -> WS : chunk id + int16 PCM
  WS -> Worker : append, cap ring at 5 s
  Worker -> VAD : latest ring snapshot
  alt Speech active
    VAD --> Worker : speech, no pause
    Worker -> ASR : local base, int8, beam 1
    ASR --> Worker : partial hypothesis
    Worker -> Snap : normalize + RapidFuzz snap
    Snap --> Worker : committed phrases + active text
    Worker --> UI : partial bubble + latest cart
    UI --> Vendor : render partial bubble
  else Pause > 0.6 s or window full
    VAD --> Worker : pause / commit boundary
    Worker -> ASR : transcribe latest snapshot
    ASR --> Worker : hypothesis
    Worker -> Snap : normalize + snap menu phrases
    Snap --> Cart : committed command segments
    Cart --> Worker : deterministic cart JSON
    Worker --> UI : locked bubbles + cart
    UI --> Vendor : render committed order
  end
end

Vendor -> UI : Stop recording
UI -> Worklet : flush pending frames
Worklet --> UI : flushed
UI -> WS : final PCM chunk + stop
WS -> Worker : finalize full recorded clip
Worker -> ASR : local medium Indonesian model
ASR --> Worker : refined final transcript
Worker -> Snap : snap and segment final transcript
Snap -> Cart : final order commands
Cart --> Worker : final cart JSON
Worker --> UI : final bubbles + transcript + cart
UI --> Vendor : final review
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

start
:Capture microphone frames;
:Accumulate about 0.75 s;
:Send chunk id and int16 PCM;
:Append to full-session audio;
:Append to active live ring;
note right
Ring capacity is five seconds.
The worker keeps no stale inference queue.
end note

if (Inference worker busy?) then (yes)
  :Keep only newest ring state;
else (no)
  :Snapshot latest ring;
  :Run Silero VAD;
  if (Speech present?) then (yes)
    :Run local faster-whisper;
    :language=id, int8, beam_size=1;
    :condition_on_previous_text=False;
    :vad_filter=True, without_timestamps=True;
    :Normalize case, punctuation, quantities,\nand Indonesian enclitics;
    :Search 1-4 token windows with RapidFuzz;
    if (Best menu score >= 80?) then (yes)
      :Emit canonical menu item;
    else (no)
      :Discard ungrounded chatter;
    endif
    if (Pause > 0.6 s or ring reaches 5 s?) then (yes)
      :Commit phrase segments;
      :Reset active ring;
      :Route command intent;
      if (Cancellation?) then (REMOVE_ALL);
      elseif (kurang + quantity?) then (DECREMENT);
      elseif (quantity + aja / doang?) then (SET_EXACT);
      else (ADD);
      endif
      :Render locked bubbles and cart;
    else (no)
      :Render partial bubble only;
    endif
  else (no)
    :Flush/reset silence-only ring;
  endif
endif

if (User stops recording?) then (yes)
  :Transcribe full recorded clip with final model;
  :Snap, segment, parse, and render final result;
else (no)
  :Continue receiving audio;
endif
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

state "Session lifecycle" as Session {
  [*] --> Idle
  Idle --> Listening : Start capture
  Listening --> Flushing : VAD pause > 0.6 s
  Listening --> Flushing : Ring reaches 5 s
  Listening --> Flushing : Stop requested
  Flushing --> Committed : Snap + parse command
  Committed --> Listening : More audio remains
  Committed --> Idle : Final full-clip pass sent
}

state "Order item transitions" as OrderItem {
  [*] --> Added : ADD item, default quantity 1
  Added --> Added : ADD more quantity
  Added --> SetExact : quantity + aja / doang
  Added --> Decremented : kurang + quantity
  SetExact --> SetExact : overwrite quantity
  Decremented --> Decremented : subtract quantity
  Decremented --> Cancelled : remaining quantity <= 0
  Added --> Cancelled : gajadi / batal / cancel + item
  SetExact --> Cancelled : gajadi / batal / cancel + item
  Decremented --> Cancelled : gajadi / batal / cancel + item
  Cancelled --> Added : item ordered again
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
allowmixing
skinparam packageStyle rectangle
skinparam classAttributeIconSize 0

package "app.py" {
  class EvaluationPayload {
    +session_id: str
    +reference: str
    +hypothesis: str
    +chunk_latencies_seconds: list[float]
  }
  component "FastAPI routes and functions\nload_model / transcribe\nVAD / HTTP routes / transcribe_stream" as FastAPIApplication
}

package "order_parser.py" {
  class MenuMention <<NamedTuple>> {
    +start: int
    +end: int
    +item: str
    +score: float
    +inline_quantity: int?
  }
  component "Module functions\nnormalize / snap / segment / parse\nRapidFuzz mention and quantity helpers" as MenuGrounding
}

package "asr_telemetry.py" {
  component "Module functions\ntelemetry_path / record_evaluation" as Telemetry
}

package "Browser: static/app.js" {
  component "Browser functions\nloadMenu / renderOrder / renderTranscriptBubbles\ncapture / WebSocket / telemetry handlers" as BrowserUI
}

package "Browser: static/pcm-worklet.js" {
  class PcmCaptureProcessor {
    +constructor()
    +process(inputs)
  }
}

FastAPIApplication ..> MenuGrounding : snap / segment / parse
FastAPIApplication ..> Telemetry : record / export
BrowserUI ..> PcmCaptureProcessor : receives PCM blocks
BrowserUI ..> FastAPIApplication : HTTP + WebSocket JSON
EvaluationPayload ..> Telemetry : validated request data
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
left to right direction

actor Vendor
node "Same workstation" as Local {
  node "Browser (localhost)" as Browser {
    artifact "Microphone capture" as Mic
    artifact "AudioWorklet + UI" as UI
  }

  node "Python process (127.0.0.1:8000)" as Server {
    artifact "FastAPI HTTP / WebSocket" as API
    artifact "Silero VAD" as VAD
    artifact "faster-whisper inference" as Whisper
    artifact "RapidFuzz + cart parser" as Parser
  }

  folder "Local model cache" as Cache
  database "LocalAppData JSONL telemetry" as Metrics
  folder "Optional local FLEURS evaluation data" as EvalData
}

cloud "Public model / dataset hosting\nbootstrap only" as Hosting

Vendor --> Mic
Mic --> UI : PCM stays on device
UI --> API : localhost WebSocket
API --> VAD
VAD --> Whisper : speech windows
Whisper --> Parser : local hypotheses
Parser --> UI : grounded phrases + cart
API --> Metrics : WER + measured latency
Hosting --> Cache : first-run model download
Hosting --> EvalData : optional dataset fetch

note bottom of Server
No remote speech-recognition endpoint is called.
After model bootstrap, live recognition and order parsing
execute locally. Dataset fetch is optional evaluation only.
end note
@enduml
```

</details>

### Screenshot placeholders

Add locally captured UI screenshots under `docs/assets/screenshots/`. See [README_SCREENSHOTS.md](docs/assets/screenshots/README_SCREENSHOTS.md) for suggested filenames.

![Customer Order bubbles and Order draft screenshot placeholder](docs/assets/screenshots/main_ui.png)

![Listening partial bubble screenshot placeholder](docs/assets/screenshots/listening_partial.png)
