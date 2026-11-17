const recordButton = document.querySelector("#record-button");
const clearButton = document.querySelector("#clear-button");
const transcriptElement = document.querySelector("#transcript");
const statusElement = document.querySelector("#status");
const messageElement = document.querySelector("#message");
const orderList = document.querySelector("#order-list");
const latencyElement = document.querySelector("#latency");
const audioTimeElement = document.querySelector("#audio-time");

let stream;
let audioContext;
let source;
let worklet;
let socket;
let queuedSamples = [];
let queuedLength = 0;
let isRecording = false;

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
  socket.send(pcm.buffer);
  queuedSamples = [];
  queuedLength = 0;
}

async function startRecording() {
  try {
    setStatus("Connecting", "working");
    messageElement.textContent = "Loading the local speech model may take a moment on first use.";
    stream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true, channelCount: 1 },
    });
    audioContext = new AudioContext({ sampleRate: 16000 });
    await audioContext.audioWorklet.addModule("/static/pcm-worklet.js");
    source = audioContext.createMediaStreamSource(stream);
    worklet = new AudioWorkletNode(audioContext, "pcm-capture");
    socket = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws/transcribe`);
    socket.binaryType = "arraybuffer";
    socket.onmessage = (event) => {
      const result = JSON.parse(event.data);
      if (result.type === "error") {
        messageElement.textContent = `Recognition error: ${result.message}`;
        setStatus("Error", "error");
        return;
      }
      if (result.text) {
        transcriptElement.textContent = result.text;
        transcriptElement.classList.remove("placeholder");
      }
      audioTimeElement.textContent = `${result.audio_seconds.toFixed(1)} s`;
      latencyElement.textContent = `${result.update_latency_seconds.toFixed(2)} s`;
      renderOrder(result.order);
      if (result.type === "final") {
        setStatus("Order captured", "done");
        messageElement.textContent = "Review the transcript and confirm the draft order with your customer.";
      }
    };
    socket.onerror = () => {
      messageElement.textContent = "Could not connect to the local recognition server.";
      setStatus("Connection error", "error");
    };
    socket.onclose = () => {
      if (isRecording) finishRecording(false);
    };
    await new Promise((resolve, reject) => {
      socket.addEventListener("open", resolve, { once: true });
      socket.addEventListener("error", reject, { once: true });
    });
    worklet.port.onmessage = (event) => {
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
  isRecording = false;
  if (worklet) {
    worklet.port.onmessage = null;
    worklet.disconnect();
    worklet = null;
  }
  if (source) {
    source.disconnect();
    source = null;
  }
  if (stream) {
    stream.getTracks().forEach((track) => track.stop());
    stream = null;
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
  clearButton.disabled = false;
}

recordButton.addEventListener("click", () => {
  if (isRecording) finishRecording();
  else startRecording();
});

clearButton.addEventListener("click", () => {
  transcriptElement.textContent = "Your Indonesian transcript will appear here as you speak.";
  renderOrder([]);
  audioTimeElement.textContent = "0.0 s";
  latencyElement.textContent = "—";
  messageElement.textContent = "Allow microphone access when prompted. Audio is processed locally.";
  setStatus("Ready", "");
  clearButton.disabled = true;
});
