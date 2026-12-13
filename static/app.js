const recordButton = document.querySelector("#record-button");
const clearButton = document.querySelector("#clear-button");
const transcriptElement = document.querySelector("#transcript");
const statusElement = document.querySelector("#status");
const messageElement = document.querySelector("#message");
const orderList = document.querySelector("#order-list");
const menuItemsElement = document.querySelector("#menu-items");
const latencyElement = document.querySelector("#latency");
const audioTimeElement = document.querySelector("#audio-time");
const referenceElement = document.querySelector("#reference-transcript");
const evaluationMessage = document.querySelector("#evaluation-message");
const saveEvaluationButton = document.querySelector("#save-evaluation");
const exportMetricsButton = document.querySelector("#export-metrics");

let stream;
let audioContext;
let source;
let worklet;
let socket;
let queuedSamples = [];
let queuedLength = 0;
let isRecording = false;
let resolveWorkletFlush;
let sessionId;
let chunkSequence = 0;
let lastRenderedChunkId = 0;
let sessionLatenciesSeconds = [];
let finalResult;
let evaluationSaved = false;
let evaluationSaving = false;

async function loadMenu() {
  const response = await fetch("/api/menu");
  if (!response.ok) throw new Error(`Menu request failed (${response.status}).`);
  const menu = await response.json();
  if (!Array.isArray(menu.items)) throw new Error("Menu response is invalid.");
  menuItemsElement.textContent = menu.items.join(" · ");
}

loadMenu().catch((error) => {
  menuItemsElement.textContent = "Menu unavailable.";
  messageElement.textContent = `Could not load menu: ${error.message}`;
});

function setStatus(label, state) {
  statusElement.className = `status-pill ${state || ""}`;
  statusElement.innerHTML = `<span></span> ${label}`;
}

function renderOrder(items) {
  orderList.replaceChildren();
  if (!items.length) {
    const empty = document.createElement("li");
    empty.className = "empty-order";
    empty.textContent = "Waiting for recognized menu items";
    orderList.append(empty);
    return;
  }
  for (const entry of items) {
    const row = document.createElement("li");
    row.className = "order-row";
    const name = document.createElement("span");
    name.textContent = entry.item;
    const quantity = document.createElement("strong");
    quantity.textContent = `× ${entry.quantity}`;
    row.append(name, quantity);
    orderList.append(row);
  }
}

function renderTranscriptBubbles(segments, partial = "", isFinal = false) {
  const intentLabels = {
    add: "ADD",
    remove_all: "REMOVE ALL",
    set_exact: "SET EXACT",
    decrement: "DECREMENT",
  };
  transcriptElement.replaceChildren();

  for (const segment of segments) {
    const intent = Object.hasOwn(intentLabels, segment.intent)
      ? segment.intent
      : "add";
    const bubble = document.createElement("span");
    bubble.className = `transcript-bubble intent-${intent}`;
    const label = document.createElement("span");
    label.className = "transcript-intent";
    label.textContent = intentLabels[intent];
    const phrase = document.createElement("span");
    phrase.className = "transcript-phrase";
    phrase.textContent = segment.text;
    bubble.append(label, phrase);
    transcriptElement.append(bubble);
  }

  if (partial) {
    const bubble = document.createElement("span");
    bubble.className = "transcript-bubble transcript-partial";
    const label = document.createElement("span");
    label.className = "transcript-intent";
    label.textContent = "LISTENING / PARTIAL";
    const phrase = document.createElement("span");
    phrase.className = "transcript-phrase";
    phrase.textContent = partial;
    bubble.append(label, phrase);
    transcriptElement.append(bubble);
  }

  if (transcriptElement.childElementCount === 0) {
    const placeholder = document.createElement("span");
    placeholder.className = "transcript-placeholder";
    placeholder.textContent = isFinal
      ? "No menu items recognized."
      : "Your order phrases will appear here as you speak.";
    transcriptElement.append(placeholder);
  }
}

function transmitQueuedSamples() {
  if (!socket || socket.readyState !== WebSocket.OPEN || queuedLength === 0) return;
  const merged = new Float32Array(queuedLength);
  let offset = 0;
  for (const block of queuedSamples) {
    merged.set(block, offset);
    offset += block.length;
  }
  const pcm = new Int16Array(merged.length);
  for (let index = 0; index < merged.length; index++) {
    const sample = Math.max(-1, Math.min(1, merged[index]));
    pcm[index] = sample < 0 ? sample * 32768 : sample * 32767;
  }
  const chunkId = ++chunkSequence;
  socket.send(JSON.stringify({ type: "audio_chunk", chunk_id: chunkId }));
  socket.send(pcm.buffer);
  queuedSamples = [];
  queuedLength = 0;
}

async function loadAudioWorklet(context) {
  if (!context.audioWorklet) {
    throw new Error("This browser does not support AudioWorklet.");
  }

  const moduleUrl = new URL("/static/pcm-worklet.js", location.href);
  let response;
  try {
    response = await fetch(moduleUrl, { cache: "no-store" });
  } catch (error) {
    throw new Error(`Could not fetch audio worklet ${moduleUrl.href}: ${error.message}`);
  }
  if (!response.ok) {
    throw new Error(
      `Audio worklet request failed with HTTP ${response.status} at ${moduleUrl.href}.`,
    );
  }

  const contentType = response.headers.get("content-type") || "(missing)";
  if (!/^(text|application)\/(javascript|ecmascript)/i.test(contentType)) {
    throw new Error(
      `Audio worklet returned unsupported content type "${contentType}" at ${moduleUrl.href}.`,
    );
  }

  try {
    await context.audioWorklet.addModule(moduleUrl.href);
  } catch (error) {
    throw new Error(
      `Browser rejected audio worklet ${moduleUrl.href} (${contentType}): ${error.message}`,
    );
  }
}

async function startRecording() {
  try {
    sessionId = crypto.randomUUID
      ? crypto.randomUUID()
      : `${Date.now()}-${Math.random().toString(16).slice(2)}`;
    chunkSequence = 0;
    lastRenderedChunkId = 0;
    sessionLatenciesSeconds = [];
    finalResult = null;
    evaluationSaved = false;
    evaluationSaving = false;
    saveEvaluationButton.disabled = false;
    evaluationMessage.textContent = "";
    queuedSamples = [];
    queuedLength = 0;
    setStatus("Connecting", "working");
    messageElement.textContent = "Loading the local speech model may take a moment on first use.";
    stream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true, channelCount: 1 },
    });
    audioContext = new AudioContext({ sampleRate: 16000 });
    await loadAudioWorklet(audioContext);
    source = audioContext.createMediaStreamSource(stream);
    worklet = new AudioWorkletNode(audioContext, "pcm-capture");
    socket = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws/transcribe`);
    socket.binaryType = "arraybuffer";
    socket.onmessage = (event) => {
      const result = JSON.parse(event.data);
      if (
        result.type !== "final" &&
        Number.isInteger(result.chunk_id) &&
        result.chunk_id < lastRenderedChunkId
      ) {
        return;
      }
      if (Number.isInteger(result.chunk_id)) {
        lastRenderedChunkId = result.chunk_id;
      }
      if (result.type === "error") {
        messageElement.textContent = `Recognition error: ${result.message}`;
        setStatus("Error", "error");
        return;
      }
      renderTranscriptBubbles(
        result.segments || [],
        result.partial || "",
        result.type === "final",
      );
      audioTimeElement.textContent = `${result.audio_seconds.toFixed(1)} s`;
      renderOrder(result.order);
      if (result.type === "final") {
        finalResult = result;
        recordButton.disabled = false;
        setStatus("Idle", "done");
        messageElement.textContent = "Review the transcript and confirm the draft order with your customer.";
      }
      requestAnimationFrame(() => {
        const receivedAtMs = result.latest_audio_chunk_received_at_ms;
        if (result.type === "partial" && Number.isFinite(receivedAtMs)) {
          const latencySeconds = Math.max(0, (Date.now() - receivedAtMs) / 1000);
          latencyElement.textContent =
            `${(latencySeconds * 1000).toFixed(0)} ms (${latencySeconds.toFixed(2)} s)`;
          sessionLatenciesSeconds.push(latencySeconds);
        }
        if (result.type === "final") {
          if (referenceElement.value.trim()) {
            saveEvaluation().catch((error) => {
              evaluationMessage.textContent = `Could not save metrics: ${error.message}`;
            });
          } else {
            evaluationMessage.textContent = "Enter a reference transcript to calculate WER.";
          }
        }
      });
    };
    socket.onerror = () => {
      messageElement.textContent = "Could not connect to the local recognition server.";
      setStatus("Connection error", "error");
    };
    socket.onclose = () => {
      if (isRecording) finishRecording(false);
      else recordButton.disabled = false;
    };
    await new Promise((resolve, reject) => {
      socket.addEventListener("open", resolve, { once: true });
      socket.addEventListener("error", reject, { once: true });
    });
    worklet.port.onmessage = (event) => {
      if (event.data && event.data.type === "flushed") {
        const resolve = resolveWorkletFlush;
        resolveWorkletFlush = null;
        if (resolve) resolve();
        return;
      }
      queuedSamples.push(event.data);
      queuedLength += event.data.length;
      if (queuedLength >= 12000) transmitQueuedSamples();
    };
    source.connect(worklet);
    worklet.connect(audioContext.destination);
    isRecording = true;
    recordButton.textContent = "Stop and review order";
    recordButton.classList.add("recording");
    clearButton.disabled = true;
    setStatus("Listening", "listening");
    messageElement.textContent = "Listening locally. Speak naturally in Indonesian.";
  } catch (error) {
    await finishRecording(false);
    setStatus("Microphone unavailable", "error");
    messageElement.textContent = `Could not start microphone capture: ${error.message}`;
  }
}

async function finishRecording(sendStop = true) {
  const wasRecording = isRecording;
  const awaitingFinal = sendStop && wasRecording;
  isRecording = false;
  recordButton.disabled = true;
  if (source) {
    source.disconnect();
    source = null;
  }
  if (stream) {
    stream.getTracks().forEach((track) => track.stop());
    stream = null;
  }
  if (worklet) {
    const activeWorklet = worklet;
    if (wasRecording) {
      await new Promise((resolve) => {
        resolveWorkletFlush = resolve;
        activeWorklet.port.postMessage({ type: "flush" });
      });
    }
    activeWorklet.port.onmessage = null;
    activeWorklet.disconnect();
    worklet = null;
  }
  if (audioContext) {
    await audioContext.close();
    audioContext = null;
  }
  if (socket && socket.readyState === WebSocket.OPEN) {
    transmitQueuedSamples();
    if (sendStop && wasRecording) {
      setStatus("Finalizing", "working");
      socket.send(JSON.stringify({ type: "stop" }));
    } else {
      socket.close();
    }
  }
  recordButton.textContent = "Start taking order";
  recordButton.classList.remove("recording");
  recordButton.disabled = awaitingFinal;
  clearButton.disabled = false;
}

async function saveEvaluation() {
  if (evaluationSaved || evaluationSaving) return;
  if (!finalResult) throw new Error("Stop recording before saving evaluation metrics.");
  if (!referenceElement.value.trim()) {
    throw new Error("Enter a reference transcript before saving metrics.");
  }
  evaluationSaving = true;
  saveEvaluationButton.disabled = true;
  try {
    const response = await fetch("/api/telemetry", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        session_id: sessionId,
        reference: referenceElement.value.trim(),
        hypothesis: finalResult.asr_text || finalResult.text,
        chunk_latencies_seconds: sessionLatenciesSeconds,
      }),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Telemetry request failed.");
    evaluationMessage.textContent = `Saved · WER ${(result.wer * 100).toFixed(1)}%`;
    evaluationSaved = true;
  } catch (error) {
    saveEvaluationButton.disabled = false;
    throw error;
  } finally {
    evaluationSaving = false;
  }
}

recordButton.addEventListener("click", () => {
  if (isRecording) finishRecording();
  else startRecording();
});

saveEvaluationButton.addEventListener("click", () => {
  if (evaluationSaved) return;
  saveEvaluation().catch((error) => {
    evaluationMessage.textContent = `Could not save metrics: ${error.message}`;
  });
});

exportMetricsButton.addEventListener("click", async () => {
  try {
    const response = await fetch("/api/telemetry/export");
    if (!response.ok) {
      const result = await response.json();
      throw new Error(result.detail || "Telemetry export failed.");
    }
    const url = URL.createObjectURL(await response.blob());
    const link = document.createElement("a");
    link.href = url;
    link.download = "warung-asr-metrics.jsonl";
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 0);
    evaluationMessage.textContent = "Telemetry exported.";
  } catch (error) {
    evaluationMessage.textContent = `Could not export metrics: ${error.message}`;
  }
});

clearButton.addEventListener("click", () => {
  renderTranscriptBubbles([], "");
  renderOrder([]);
  audioTimeElement.textContent = "0.0 s";
  latencyElement.textContent = "—";
  messageElement.textContent = "Allow microphone access when prompted. Audio is processed locally.";
  setStatus("Idle", "");
  clearButton.disabled = true;
});
