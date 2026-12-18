const recordButton = document.querySelector("#record-button");
const recordButtonLabel = document.querySelector("#record-button-label");
const clearButton = document.querySelector("#clear-button");
const transcriptElement = document.querySelector("#transcript");
const statusElement = document.querySelector("#status");
const messageElement = document.querySelector("#message");
const orderList = document.querySelector("#order-list");
const orderTotalCount = document.querySelector("#order-total-count");
const draftTag = document.querySelector("#draft-tag");
const confirmOrderButton = document.querySelector("#confirm-order-button");
const orderFeedback = document.querySelector("#order-feedback");
const confirmedHistoryWrap = document.querySelector("#confirmed-history-wrap");
const confirmedOrdersList = document.querySelector("#confirmed-orders-list");
const menuChipsContainer = document.querySelector("#menu-chips");
const latencyElement = document.querySelector("#latency");
const audioTimeElement = document.querySelector("#audio-time");
const activeModelsShort = document.querySelector("#active-models-short");
const referenceElement = document.querySelector("#reference-transcript");
const evaluationMessage = document.querySelector("#evaluation-message");
const evalExportMessage = document.querySelector("#eval-export-message");
const saveEvaluationButton = document.querySelector("#save-evaluation");
const exportMetricsEvalButton = document.querySelector("#export-metrics-eval");
const refreshEvalButton = document.querySelector("#refresh-eval-button");
const levelMeter = document.querySelector("#level-meter");
const levelBars = Array.from(levelMeter ? levelMeter.querySelectorAll("span") : []);
const themeToggleButton = document.querySelector("#theme-toggle");
const colorSchemeMeta = document.querySelector('meta[name="color-scheme"]');
const navButtons = Array.from(document.querySelectorAll(".nav-link"));
const langButtons = Array.from(document.querySelectorAll(".lang-btn"));
const viewSections = {
  live: document.querySelector("#view-live"),
  evaluation: document.querySelector("#view-evaluation"),
  system: document.querySelector("#view-system"),
};

const kpiBenchCount = document.querySelector("#kpi-bench-count");
const kpiBenchNote = document.querySelector('[data-i18n="kpiBenchNote"]');
const kpiBestWer = document.querySelector("#kpi-best-wer");
const kpiBestWerModel = document.querySelector("#kpi-best-wer-model");
const kpiFastestTime = document.querySelector("#kpi-fastest-time");
const kpiFastestModel = document.querySelector("#kpi-fastest-model");
const kpiSessionCount = document.querySelector("#kpi-session-count");
const kpiSessionWer = document.querySelector("#kpi-session-wer");
const benchmarkTbody = document.querySelector("#benchmark-tbody");
const benchmarkBars = document.querySelector("#benchmark-bars");
const telemetryTbody = document.querySelector("#telemetry-tbody");
const runtimeConfigList = document.querySelector("#runtime-config-list");

const TRANSLATIONS = {
  en: {
    skipToMain: "Skip to main content",
    navAriaLabel: "Workspace views",
    langAriaLabel: "Interface language",
    benchCaption: "Local Whisper model benchmark comparison",
    telemetryCaption: "Saved live session evaluation records",
    brandSubtitle: "Local Indonesian ASR · On-device",
    navLive: "Live Order",
    navEval: "Evaluation & Benchmarks",
    navSystem: "System & Guide",
    themeLabel: "Theme",
    switchToLight: "Switch to light theme",
    switchToDark: "Switch to dark theme",
    onDevice100: "100% On-device · Zero cloud ASR",
    cfgLiveModel: "Live model",
    cfgFinalModel: "Final model",
    cfgDeviceCompute: "Device / Compute",
    cfgSampleRate: "Sample rate",
    cfgLiveRingVad: "Live ring / VAD",
    cfgMenuFuzzy: "Menu / Fuzzy",
    cfgItemsUnit: "items",
    liveCaptureMeta: "16 kHz PCM · 0.75 s chunks",
    customerOrderTitle: "Customer order",
    statusIdle: "Idle",
    statusConnecting: "Connecting",
    statusListening: "Listening",
    statusFinalizing: "Finalizing",
    statusError: "Error",
    statusMicUnavailable: "Mic unavailable",
    statusConnectionError: "Connection error",
    transcriptPlaceholder: "Your order phrases will appear here as you speak.",
    noMenuRecognized: "No menu items recognized.",
    startOrder: "Start taking order",
    stopOrder: "Stop and review order",
    clearBtn: "Clear",
    defaultHint: "Allow microphone access when prompted. Audio stays on this device.",
    loadingModelHint: "Loading the local speech model may take a moment on first use.",
    listeningHint: "Listening locally. Speak naturally in Indonesian.",
    reviewHint: "Review the transcript and adjust or confirm the draft order.",
    orderDraftMeta: "Kitchen ticket",
    orderDraftTitle: "Order draft",
    draftTag: "DRAFT",
    editedTag: "EDITED",
    confirmedTag: "CONFIRMED",
    orderHint: "Cart updates after a short speech pause. Adjust quantities manually or confirm before serving.",
    emptyOrder: "Waiting for recognized menu items",
    totalPortions: "Total items",
    confirmOrder: "Confirm order",
    confirmedOrdersEyebrow: "Confirmed tickets",
    acousticMetricsTitle: "Streaming telemetry",
    localCpuBadge: "Local CPU · int8",
    metricAudio: "Audio captured",
    metricLatency: "Live speech latency",
    metricPipeline: "ASR pass",
    logSessionTitle: "Score latest live session",
    werNormBadge: "Normalized WER · local JSONL",
    refLabel: "Reference transcript for WER",
    refPlaceholder: "Enter the expected Indonesian transcript",
    saveMetrics: "Save metrics",
    exportJsonl: "Export JSONL",
    menuTitle: "Warung menu",
    tapToAdd: "Tap key to add",
    kpiBenchModels: "Benchmarked models",
    kpiBenchNote: "Local FLEURS id_id (8 samples)",
    kpiBestWer: "Lowest WER",
    kpiFastest: "Fastest mean inference",
    kpiSessions: "Saved live sessions",
    noSessionsYet: "No sessions saved yet",
    benchTableMeta: "CPU int8 · beam_size=1 · vad_filter=True",
    benchTableTitle: "Offline Whisper Benchmarks on FLEURS (id_id)",
    refreshBtn: "Refresh",
    benchTableHint: "Measured on CPU with int8, beam_size=1, best_of=1, vad_filter=True, condition_on_previous_text=False. Normalization: lowercase, no punctuation, collapsed spaces.",
    colModel: "Model",
    colStatus: "Status",
    colWer: "WER",
    colCer: "CER",
    colSdi: "S / D / I",
    colMeanInf: "Mean Inf.",
    colRtf: "RTF",
    barsMeta: "Accuracy vs. CPU speed",
    barsTitle: "WER & Real-Time Factor",
    telemetryLogMeta: "Local JSONL session log",
    telemetryLogTitle: "Saved WER & Chunk Latency Runs",
    colSession: "Session",
    colTime: "Recorded",
    colReference: "Reference",
    colHypothesis: "Hypothesis",
    colLatency: "Mean Latency",
    noTelemetryRows: "No evaluation telemetry recorded yet. Complete a live order and click Save metrics.",
    archTitle: "Dual-Pass Architecture",
    step1Title: "Browser AudioWorklet",
    step1Desc: "Captures native microphone rate and resamples to 16 kHz mono float32 in-worklet for Chrome, Edge, and Firefox.",
    step2Title: "0.75 s PCM WebSocket",
    step2Desc: "Packs 12,000 samples as signed int16 PCM with monotonic chunk IDs to localhost FastAPI.",
    step3Title: "5 s Ring & Silero VAD",
    step3Desc: "Latest-snapshot worker prevents backlog; commits phrases after 0.6 s silence pause or 5 s ring cap.",
    step4Title: "Dual-Pass faster-whisper",
    step4Desc: "Fast live partials with base (int8) and full-clip refinement with cahya/faster-whisper-medium-id on Stop.",
    step5Title: "Lexical Grounder & Cart",
    step5Desc: "RapidFuzz matching (score ≥ 85) + exact aliases map Indonesian speech to deterministic cart intents.",
    step6Title: "Local JSONL Telemetry",
    step6Desc: "Computes normalized WER and speech-only chunk latency locally with zero cloud ASR calls.",
    commandsMeta: "Indonesian deterministic grammar",
    commandsTitle: "Voice Commands & Intents",
    roleLive: "Live",
    roleFinal: "Final",
    cmdAddEx: "“dua nasi goreng dan tiga es teh”",
    cmdAddDesc: "Adds stated quantity (defaults to 1, supports seporsi & enclitics -nya/-dong/-deh/-ya).",
    cmdSetEx: "“nasi goreng 3 aja” / “dua aja bakso”",
    cmdSetDesc: "Overwrites item quantity when aja or doang pairs with a number.",
    cmdDecEx: "“bakso kurang dua”",
    cmdDecDesc: "Subtracts quantity; removes item automatically if remaining ≤ 0.",
    cmdRemEx: "“gajadi nasi goreng” / “batal kopi”",
    cmdRemDesc: "Removes the item via gajadi, gak jadi, batal, cancel, or enggak usah.",
    footerText: "Warung Voice Order · Local Indonesian Speech Recognition Prototype · Zero Cloud Transcription",
    intentAdd: "ADD",
    intentRemove: "REMOVE ALL",
    intentSetExact: "SET EXACT",
    intentDecrement: "DECREMENT",
    intentPartial: "LISTENING / PARTIAL",
    statusMeasured: "Measured",
    enterRefPrompt: "Enter a reference transcript to calculate WER.",
    savedPrefix: "Saved · WER",
    exportedMsg: "Telemetry exported.",
    orderConfirmedMsg: "Order confirmed",
    werBarTitle: "Corpus WER (%) · Lower is better",
    rtfBarTitle: "Real-Time Factor · < 1.0 faster than real time",
    noBenchData: "No local benchmark JSON files found yet.",
    meanWerLabel: "Mean WER",
    kpiBenchPrefix: "Local FLEURS id_id",
    samplesUnit: "samples",
    loadingBench: "Loading benchmark data…",
    errRecognition: "Recognition error",
    errSaveMetrics: "Could not save metrics",
    errExportMetrics: "Could not export metrics",
    errWsConnect: "Could not connect to the local recognition server.",
    errMicStart: "Could not start microphone capture",
    errStopBeforeSave: "Stop recording before saving evaluation metrics.",
    errEnterRefBeforeSave: "Enter a reference transcript before saving metrics.",
    errMenuUnavailable: "Menu unavailable.",
    errLoadMenu: "Could not load menu",
    ariaDecrease: "Decrease",
    ariaIncrease: "Increase",
    ariaRemove: "Remove",
  },
  id: {
    skipToMain: "Lompat ke konten utama",
    navAriaLabel: "Tampilan ruang kerja",
    langAriaLabel: "Bahasa antarmuka",
    benchCaption: "Perbandingan tolok ukur model Whisper lokal",
    telemetryCaption: "Riwayat evaluasi sesi langsung tersimpan",
    brandSubtitle: "ASR Bahasa Indonesia Lokal · Di Perangkat",
    navLive: "Pesanan Langsung",
    navEval: "Evaluasi & Tolok Ukur",
    navSystem: "Sistem & Panduan",
    themeLabel: "Tema",
    switchToLight: "Ubah ke tema terang",
    switchToDark: "Ubah ke tema gelap",
    onDevice100: "100% Di Perangkat · Tanpa ASR Cloud",
    cfgLiveModel: "Model langsung",
    cfgFinalModel: "Model final",
    cfgDeviceCompute: "Perangkat / Komputasi",
    cfgSampleRate: "Frekuensi sampel",
    cfgLiveRingVad: "Ring / Jeda VAD",
    cfgMenuFuzzy: "Menu / Ambang fuzzy",
    cfgItemsUnit: "item",
    liveCaptureMeta: "PCM 16 kHz · chunk 0,75 dtk",
    customerOrderTitle: "Pesanan pelanggan",
    statusIdle: "Siap",
    statusConnecting: "Menghubungkan",
    statusListening: "Mendengarkan",
    statusFinalizing: "Memfinalisasi",
    statusError: "Galat",
    statusMicUnavailable: "Mikrofon tidak tersedia",
    statusConnectionError: "Koneksi gagal",
    transcriptPlaceholder: "Frasa pesanan akan muncul di sini saat Anda berbicara.",
    noMenuRecognized: "Tidak ada item menu yang dikenali.",
    startOrder: "Mulai catat pesanan",
    stopOrder: "Selesai & tinjau pesanan",
    clearBtn: "Bersihkan",
    defaultHint: "Izinkan akses mikrofon saat diminta. Audio diproses sepenuhnya di perangkat ini.",
    loadingModelHint: "Memuat model lokal bisa memerlukan beberapa detik pada penggunaan pertama.",
    listeningHint: "Mendengarkan secara lokal. Ucapkan pesanan dalam bahasa Indonesia.",
    reviewHint: "Periksa transkrip lalu sesuaikan atau konfirmasi draf pesanan.",
    orderDraftMeta: "Tiket dapur",
    orderDraftTitle: "Draf pesanan",
    draftTag: "DRAF",
    editedTag: "DIUBAH",
    confirmedTag: "TERKONFIRMASI",
    orderHint: "Keranjang diperbarui setelah jeda bicara singkat. Ubah jumlah secara manual atau konfirmasi sebelum disajikan.",
    emptyOrder: "Menunggu item menu yang dikenali",
    totalPortions: "Total porsi",
    confirmOrder: "Konfirmasi pesanan",
    confirmedOrdersEyebrow: "Tiket terkonfirmasi",
    acousticMetricsTitle: "Telemetri streaming",
    localCpuBadge: "CPU Lokal · int8",
    metricAudio: "Durasi audio",
    metricLatency: "Latensi ucapan",
    metricPipeline: "Model ASR",
    logSessionTitle: "Nilai sesi langsung terakhir",
    werNormBadge: "WER Ternormalisasi · JSONL lokal",
    refLabel: "Transkrip referensi untuk WER",
    refPlaceholder: "Masukkan transkrip bahasa Indonesia yang diharapkan",
    saveMetrics: "Simpan metrik",
    exportJsonl: "Ekspor JSONL",
    menuTitle: "Menu warung",
    tapToAdd: "Ketuk tombol untuk tambah",
    kpiBenchModels: "Model teruji",
    kpiBenchNote: "FLEURS id_id lokal (8 sampel)",
    kpiBestWer: "WER terendah",
    kpiFastest: "Inferensi tercepat",
    kpiSessions: "Sesi tersimpan",
    noSessionsYet: "Belum ada sesi tersimpan",
    benchTableMeta: "CPU int8 · beam_size=1 · vad_filter=True",
    benchTableTitle: "Tolok Ukur Whisper Lokal pada FLEURS (id_id)",
    refreshBtn: "Muat ulang",
    benchTableHint: "Diukur pada CPU dengan int8, beam_size=1, best_of=1, vad_filter=True, condition_on_previous_text=False. Normalisasi: huruf kecil, tanpa tanda baca, spasi tunggal.",
    colModel: "Model",
    colStatus: "Status",
    colWer: "WER",
    colCer: "CER",
    colSdi: "S / D / I",
    colMeanInf: "Rata-rata Inf.",
    colRtf: "RTF",
    barsMeta: "Akurasi vs. kecepatan CPU",
    barsTitle: "Perbandingan WER & RTF",
    telemetryLogMeta: "Log sesi JSONL lokal",
    telemetryLogTitle: "Riwayat WER & Latensi Chunk",
    colSession: "Sesi",
    colTime: "Tercatat",
    colReference: "Referensi",
    colHypothesis: "Hipotesis",
    colLatency: "Rata-rata Latensi",
    noTelemetryRows: "Belum ada telemetri evaluasi. Selesaikan satu pesanan lalu klik Simpan metrik.",
    archTitle: "Arsitektur Dua Tahap",
    step1Title: "AudioWorklet Browser",
    step1Desc: "Menangkap sample rate asli mikrofon dan melakukan resampling ke 16 kHz mono float32 untuk Chrome, Edge, dan Firefox.",
    step2Title: "WebSocket PCM 0,75 dtk",
    step2Desc: "Mengemas 12.000 sampel int16 PCM bertanda dengan ID chunk monotonik ke FastAPI lokal.",
    step3Title: "Ring 5 dtk & Silero VAD",
    step3Desc: "Worker latest-snapshot mencegah antrean menumpuk; mengunci frasa setelah jeda 0,6 dtk atau batas ring 5 dtk.",
    step4Title: "faster-whisper Dua Tahap",
    step4Desc: "Parsial cepat dengan base (int8) dan penyempurnaan klip penuh dengan cahya/faster-whisper-medium-id saat berhenti.",
    step5Title: "Grounding Leksikal & Keranjang",
    step5Desc: "Pencocokan RapidFuzz (skor ≥ 85) + alias eksak memetakan ucapan ke intent keranjang deterministik.",
    step6Title: "Telemetri JSONL Lokal",
    step6Desc: "Menghitung WER ternormalisasi dan latensi ucapan secara lokal tanpa panggilan ASR cloud.",
    commandsMeta: "Tata bahasa deterministik Indonesia",
    commandsTitle: "Perintah Suara & Intent",
    roleLive: "Live",
    roleFinal: "Final",
    cmdAddEx: "“dua nasi goreng dan tiga es teh”",
    cmdAddDesc: "Menambah jumlah (bawaan 1, mendukung seporsi serta akhiran -nya/-dong/-deh/-ya).",
    cmdSetEx: "“nasi goreng 3 aja” / “dua aja bakso”",
    cmdSetDesc: "Menimpa jumlah item saat kata aja atau doang dipasangkan dengan angka.",
    cmdDecEx: "“bakso kurang dua”",
    cmdDecDesc: "Mengurangi jumlah; otomatis menghapus item jika sisa ≤ 0.",
    cmdRemEx: "“gajadi nasi goreng” / “batal kopi”",
    cmdRemDesc: "Menghapus item melalui gajadi, gak jadi, batal, cancel, atau enggak usah.",
    footerText: "Warung Voice Order · Purwarupa Pengenalan Ucapan Bahasa Indonesia Lokal · Tanpa Transkripsi Cloud",
    intentAdd: "TAMBAH",
    intentRemove: "BATAL",
    intentSetExact: "ATUR PASTI",
    intentDecrement: "KURANG",
    intentPartial: "MENDENGARKAN / PARSIAL",
    statusMeasured: "Terukur",
    enterRefPrompt: "Masukkan transkrip referensi untuk menghitung WER.",
    savedPrefix: "Tersimpan · WER",
    exportedMsg: "Telemetri berhasil diekspor.",
    orderConfirmedMsg: "Pesanan dikonfirmasi",
    werBarTitle: "WER Korpus (%) · Semakin rendah semakin baik",
    rtfBarTitle: "Real-Time Factor · < 1,0 lebih cepat dari waktu nyata",
    noBenchData: "Belum ada berkas JSON tolok ukur lokal.",
    meanWerLabel: "Rata-rata WER",
    kpiBenchPrefix: "FLEURS id_id lokal",
    samplesUnit: "sampel",
    loadingBench: "Memuat data tolok ukur…",
    errRecognition: "Galat pengenalan ucapan",
    errSaveMetrics: "Gagal menyimpan metrik",
    errExportMetrics: "Gagal mengekspor metrik",
    errWsConnect: "Tidak dapat terhubung ke server pengenalan ucapan lokal.",
    errMicStart: "Tidak dapat memulai mikrofon",
    errStopBeforeSave: "Hentikan rekaman sebelum menyimpan metrik evaluasi.",
    errEnterRefBeforeSave: "Masukkan transkrip referensi sebelum menyimpan metrik.",
    errMenuUnavailable: "Menu tidak tersedia.",
    errLoadMenu: "Gagal memuat menu",
    ariaDecrease: "Kurangi",
    ariaIncrease: "Tambah",
    ariaRemove: "Hapus",
  },
};

let currentLang = "en";
try {
  const savedLang = localStorage.getItem("wvo-lang");
  if (savedLang === "en" || savedLang === "id") currentLang = savedLang;
} catch (e) {}

let stream;
let audioContext;
let source;
let worklet;
let socket;
let queuedSamples = [];
let queuedLength = 0;
let isStarting = false;
let isRecording = false;
let isFinalizing = false;
let resolveWorkletFlush;
let sessionId;
let chunkSequence = 0;
let lastRenderedChunkId = 0;
let sessionLatenciesSeconds = [];
let finalResult = null;
let evaluationSaved = false;
let evaluationSaving = false;
let currentOrder = [];
let currentDraftState = "draft";
let confirmedOrders = [];
let lastConfirmedTicket = null;
let lastSegments = [];
let lastPartial = "";
let lastIsFinal = false;
let currentView = "live";
let currentStatusKey = "statusIdle";
let currentStatusState = "";
let currentMessageKey = "defaultHint";
let currentMessageDetail = "";
let cachedBenchmarksPayload = null;
let cachedTelemetryPayload = null;

function t(key) {
  return (TRANSLATIONS[currentLang] && TRANSLATIONS[currentLang][key]) || TRANSLATIONS.en[key] || key;
}

function getSystemScheme() {
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

function getStoredScheme() {
  try {
    const val = localStorage.getItem("color-scheme");
    return val === "light" || val === "dark" ? val : null;
  } catch (e) {
    return null;
  }
}

function applySchemeMeta(stored) {
  if (colorSchemeMeta) {
    colorSchemeMeta.content = stored || "light dark";
  }
}

function toggleColorScheme() {
  const systemScheme = getSystemScheme();
  const currentRendered = getStoredScheme() || systemScheme;
  const target = currentRendered === "dark" ? "light" : "dark";
  let stored = null;
  if (target !== systemScheme) {
    stored = target;
    try {
      localStorage.setItem("color-scheme", stored);
    } catch (e) {}
  } else {
    try {
      localStorage.removeItem("color-scheme");
    } catch (e) {}
  }
  applySchemeMeta(stored);
}

window.addEventListener("storage", (event) => {
  if (event.key === "color-scheme") {
    applySchemeMeta(getStoredScheme());
  }
});

window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => {
  applySchemeMeta(getStoredScheme());
});

applySchemeMeta(getStoredScheme());

if (themeToggleButton) {
  themeToggleButton.addEventListener("click", toggleColorScheme);
}

function setMessage(key, detail = "") {
  currentMessageKey = key;
  currentMessageDetail = detail;
  const base = TRANSLATIONS.en[key] ? t(key) : key;
  messageElement.textContent = detail ? `${base}: ${detail}` : base;
}

function updateDocumentTitle() {
  const titleKeys = {
    live: "navLive",
    evaluation: "navEval",
    system: "navSystem",
  };
  const label = t(titleKeys[currentView] || "navLive");
  document.title = `${label} | Warung Voice Order`;
}

function setActiveView(viewName) {
  currentView = viewName;
  for (const [name, section] of Object.entries(viewSections)) {
    if (!section) continue;
    section.hidden = name !== viewName;
  }
  for (const button of navButtons) {
    if (button.dataset.view === viewName) {
      button.setAttribute("aria-current", "page");
    } else {
      button.removeAttribute("aria-current");
    }
  }
  updateDocumentTitle();
  if (viewName === "evaluation") {
    refreshEvaluationDashboard();
  } else if (viewName === "system" && !cachedBenchmarksPayload) {
    loadBenchmarks().catch(() => {});
  }
}

for (const button of navButtons) {
  button.addEventListener("click", () => {
    setActiveView(button.dataset.view);
  });
}

function applyTranslations() {
  document.documentElement.lang = currentLang;
  for (const btn of langButtons) {
    btn.setAttribute("aria-pressed", String(btn.dataset.lang === currentLang));
  }
  for (const node of document.querySelectorAll("[data-i18n]")) {
    const key = node.dataset.i18n;
    if (key) node.textContent = t(key);
  }
  for (const node of document.querySelectorAll("[data-i18n-placeholder]")) {
    const key = node.dataset.i18nPlaceholder;
    if (key) node.placeholder = t(key);
  }
  for (const node of document.querySelectorAll("[data-i18n-aria-label]")) {
    const key = node.dataset.i18nAriaLabel;
    if (key) node.setAttribute("aria-label", t(key));
  }
  setStatus(currentStatusKey, currentStatusState);
  setMessage(currentMessageKey, currentMessageDetail);
  updateDraftBadge(currentDraftState);
  updateDocumentTitle();
  if (lastConfirmedTicket) {
    orderFeedback.textContent = `${t("orderConfirmedMsg")} (#${lastConfirmedTicket.number} · ${lastConfirmedTicket.time})`;
  }
  recordButtonLabel.textContent = isRecording ? t("stopOrder") : t("startOrder");
  renderTranscriptBubbles(lastSegments, lastPartial, lastIsFinal);
  renderOrder(currentOrder);
  if (cachedBenchmarksPayload) renderBenchmarks(cachedBenchmarksPayload);
  if (cachedTelemetryPayload) renderTelemetry(cachedTelemetryPayload);
}

for (const btn of langButtons) {
  btn.addEventListener("click", () => {
    const lang = btn.dataset.lang;
    if (lang !== "en" && lang !== "id") return;
    currentLang = lang;
    try {
      localStorage.setItem("wvo-lang", lang);
    } catch (e) {}
    applyTranslations();
  });
}

function setStatus(statusKeyOrText, state) {
  currentStatusKey = statusKeyOrText;
  currentStatusState = state || "";
  statusElement.className = `status-pill ${currentStatusState}`.trim();
  const dot = statusElement.querySelector(".status-dot") || document.createElement("span");
  dot.className = "status-dot";
  const labelNode = statusElement.querySelector(".status-text") || document.createElement("span");
  labelNode.className = "status-text";
  labelNode.textContent = TRANSLATIONS.en[statusKeyOrText] ? t(statusKeyOrText) : statusKeyOrText;
  statusElement.replaceChildren(dot, labelNode);
}

function updateLevelMeter(rms = 0, active = false) {
  if (!levelMeter) return;
  levelMeter.classList.toggle("active", active);
  const weights = [0.45, 0.72, 0.92, 1.0, 0.9, 0.7, 0.48];
  const normalized = active ? Math.min(1, Math.max(0.08, rms * 6.5)) : 0;
  for (let i = 0; i < levelBars.length; i++) {
    const heightPx = active ? Math.round(5 + normalized * 15 * weights[i % weights.length]) : 5;
    levelBars[i].style.blockSize = `${heightPx}px`;
  }
}

function updateDraftBadge(state = "draft") {
  currentDraftState = state;
  draftTag.className = "draft-tag";
  if (state === "edited") {
    draftTag.classList.add("edited");
    draftTag.textContent = t("editedTag");
  } else if (state === "confirmed") {
    draftTag.classList.add("confirmed");
    draftTag.textContent = t("confirmedTag");
  } else {
    draftTag.textContent = t("draftTag");
  }
}

function syncClearButtonState() {
  const busy = isStarting || isRecording || isFinalizing;
  const hasContent =
    currentOrder.length > 0 ||
    lastSegments.length > 0 ||
    Boolean(lastPartial) ||
    Boolean(finalResult);
  clearButton.disabled = busy || !hasContent;
  for (const chip of menuChipsContainer.querySelectorAll(".menu-chip")) {
    chip.disabled = busy;
  }
}

function adjustOrderItem(itemName, delta) {
  const existingIndex = currentOrder.findIndex((entry) => entry.item === itemName);
  if (existingIndex === -1) {
    if (delta > 0) {
      currentOrder.push({ item: itemName, quantity: delta });
    }
  } else {
    const nextQty = currentOrder[existingIndex].quantity + delta;
    if (nextQty <= 0) {
      currentOrder.splice(existingIndex, 1);
    } else {
      currentOrder[existingIndex].quantity = nextQty;
    }
  }
  lastConfirmedTicket = null;
  orderFeedback.textContent = "";
  orderFeedback.className = "inline-feedback";
  updateDraftBadge(currentOrder.length ? "edited" : "draft");
  renderOrder(currentOrder);
  syncClearButtonState();
}

function removeOrderItem(itemName) {
  currentOrder = currentOrder.filter((entry) => entry.item !== itemName);
  lastConfirmedTicket = null;
  orderFeedback.textContent = "";
  orderFeedback.className = "inline-feedback";
  updateDraftBadge(currentOrder.length ? "edited" : "draft");
  renderOrder(currentOrder);
  syncClearButtonState();
}

function renderOrder(items) {
  orderList.replaceChildren();
  const busy = isStarting || isRecording || isFinalizing;
  const totalPortions = items.reduce((sum, entry) => sum + entry.quantity, 0);
  orderTotalCount.textContent = String(totalPortions);
  confirmOrderButton.disabled = busy || items.length === 0;

  if (!items.length) {
    const empty = document.createElement("li");
    empty.className = "empty-order";
    empty.textContent = t("emptyOrder");
    orderList.append(empty);
    return;
  }

  for (const entry of items) {
    const row = document.createElement("li");
    row.className = "order-row";

    const name = document.createElement("span");
    name.className = "order-item-name";
    name.textContent = entry.item;

    const stepper = document.createElement("div");
    stepper.className = "order-stepper";

    const decBtn = document.createElement("button");
    decBtn.type = "button";
    decBtn.className = "qty-btn";
    decBtn.textContent = "−";
    decBtn.setAttribute("aria-label", `${t("ariaDecrease")} ${entry.item}`);
    decBtn.disabled = busy;
    decBtn.addEventListener("click", () => adjustOrderItem(entry.item, -1));

    const qty = document.createElement("strong");
    qty.className = "qty-value";
    qty.textContent = String(entry.quantity);

    const incBtn = document.createElement("button");
    incBtn.type = "button";
    incBtn.className = "qty-btn";
    incBtn.textContent = "+";
    incBtn.setAttribute("aria-label", `${t("ariaIncrease")} ${entry.item}`);
    incBtn.disabled = busy;
    incBtn.addEventListener("click", () => adjustOrderItem(entry.item, 1));

    const remBtn = document.createElement("button");
    remBtn.type = "button";
    remBtn.className = "qty-btn remove-btn";
    remBtn.textContent = "×";
    remBtn.setAttribute("aria-label", `${t("ariaRemove")} ${entry.item}`);
    remBtn.disabled = busy;
    remBtn.addEventListener("click", () => removeOrderItem(entry.item));

    stepper.append(decBtn, qty, incBtn, remBtn);
    row.append(name, stepper);
    orderList.append(row);
  }
}

function renderConfirmedTickets() {
  if (!confirmedOrders.length) {
    confirmedHistoryWrap.hidden = true;
    confirmedOrdersList.replaceChildren();
    return;
  }
  confirmedHistoryWrap.hidden = false;
  confirmedOrdersList.replaceChildren();
  for (const ticket of confirmedOrders.slice(0, 5)) {
    const li = document.createElement("li");
    li.className = "confirmed-item";
    const meta = document.createElement("span");
    meta.className = "confirmed-meta";
    meta.textContent = `#${ticket.number} · ${ticket.time}`;
    const summary = document.createElement("span");
    summary.textContent = ticket.items.map((i) => `${i.quantity}× ${i.item}`).join(", ");
    li.append(meta, summary);
    confirmedOrdersList.append(li);
  }
}

function renderTranscriptBubbles(segments, partial = "", isFinal = false) {
  lastSegments = segments;
  lastPartial = partial;
  lastIsFinal = isFinal;

  const intentLabelKeys = {
    add: "intentAdd",
    remove_all: "intentRemove",
    set_exact: "intentSetExact",
    decrement: "intentDecrement",
  };
  transcriptElement.replaceChildren();

  for (const segment of segments) {
    const intent = Object.hasOwn(intentLabelKeys, segment.intent) ? segment.intent : "add";
    const bubble = document.createElement("span");
    bubble.className = `transcript-bubble intent-${intent}`;
    const label = document.createElement("span");
    label.className = "transcript-intent";
    label.textContent = t(intentLabelKeys[intent]);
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
    label.textContent = t("intentPartial");
    const phrase = document.createElement("span");
    phrase.className = "transcript-phrase";
    phrase.textContent = partial;
    bubble.append(label, phrase);
    transcriptElement.append(bubble);
  }

  if (transcriptElement.childElementCount === 0) {
    const placeholder = document.createElement("span");
    placeholder.className = "transcript-placeholder";
    placeholder.textContent = isFinal ? t("noMenuRecognized") : t("transcriptPlaceholder");
    transcriptElement.append(placeholder);
  }
}

async function loadMenu() {
  const response = await fetch("/api/menu");
  if (!response.ok) throw new Error(`Menu request failed (${response.status}).`);
  const menu = await response.json();
  if (!Array.isArray(menu.items)) throw new Error("Menu response is invalid.");
  menuChipsContainer.replaceChildren();
  for (const item of menu.items) {
    const chip = document.createElement("button");
    chip.type = "button";
    chip.className = "menu-chip";
    const name = document.createElement("span");
    name.textContent = item;
    const plus = document.createElement("span");
    plus.className = "chip-plus";
    plus.textContent = "+";
    plus.setAttribute("aria-hidden", "true");
    chip.append(name, plus);
    chip.addEventListener("click", () => {
      if (isStarting || isRecording || isFinalizing) return;
      adjustOrderItem(item, 1);
    });
    menuChipsContainer.append(chip);
  }
}

function renderBenchmarks(payload) {
  cachedBenchmarksPayload = payload;
  const models = Array.isArray(payload.models) ? payload.models : [];
  const cfg = payload.config || {};

  if (cfg.live_model && cfg.final_model && activeModelsShort) {
    const shortFinal = cfg.final_model.split("/").pop().replace("faster-whisper-", "");
    activeModelsShort.textContent = `${cfg.live_model} → ${shortFinal}`;
  }

  if (runtimeConfigList && cfg.live_model) {
    runtimeConfigList.replaceChildren();
    const entries = [
      [t("cfgLiveModel"), cfg.live_model],
      [t("cfgFinalModel"), cfg.final_model],
      [t("cfgDeviceCompute"), `${cfg.device} / ${cfg.compute_type}`],
      [t("cfgSampleRate"), `${cfg.sample_rate} Hz`],
      [t("cfgLiveRingVad"), `${cfg.live_window_seconds} s / ${cfg.vad_pause_seconds} s`],
      [t("cfgMenuFuzzy"), `${cfg.menu_count} ${t("cfgItemsUnit")} / ≥ ${cfg.fuzzy_threshold}`],
    ];
    for (const [label, value] of entries) {
      const box = document.createElement("div");
      box.className = "config-item";
      const dt = document.createElement("dt");
      dt.textContent = label;
      const dd = document.createElement("dd");
      dd.textContent = String(value);
      box.append(dt, dd);
      runtimeConfigList.append(box);
    }
  }

  kpiBenchCount.textContent = String(models.length);
  if (models.length) {
    if (kpiBenchNote && typeof models[0].samples === "number") {
      kpiBenchNote.textContent = `${t("kpiBenchPrefix")} (${models[0].samples} ${t("samplesUnit")})`;
    }
    const bestWer = models.reduce((best, item) => (item.wer < best.wer ? item : best), models[0]);
    kpiBestWer.textContent = `${(bestWer.wer * 100).toFixed(2)}%`;
    kpiBestWerModel.textContent = bestWer.model;

    const fastest = models.reduce(
      (fast, item) => (item.mean_inference_seconds < fast.mean_inference_seconds ? item : fast),
      models[0],
    );
    kpiFastestTime.textContent = `${fastest.mean_inference_seconds.toFixed(2)} s`;
    kpiFastestModel.textContent = `${fastest.model} · RTF ${fastest.rtf.toFixed(4)}`;
  } else {
    kpiBestWer.textContent = "—";
    kpiBestWerModel.textContent = "—";
    kpiFastestTime.textContent = "—";
    kpiFastestModel.textContent = "—";
  }

  benchmarkTbody.replaceChildren();
  const sortedModels = [...models].sort((a, b) => a.wer - b.wer);
  if (!sortedModels.length) {
    const tr = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = 7;
    td.className = "empty-cell";
    td.textContent = t("noBenchData");
    tr.append(td);
    benchmarkTbody.append(tr);
  } else {
    for (const item of sortedModels) {
      const tr = document.createElement("tr");
      const th = document.createElement("th");
      th.scope = "row";
      const modelStack = document.createElement("div");
      modelStack.className = "model-cell-stack";
      const modelName = document.createElement("span");
      modelName.textContent = item.model;
      modelStack.append(modelName);
      if (cfg.live_model && item.model === cfg.live_model) {
        const roleTag = document.createElement("span");
        roleTag.className = "role-tag";
        roleTag.textContent = t("roleLive");
        modelStack.append(roleTag);
      }
      if (cfg.final_model && item.model === cfg.final_model) {
        const roleTag = document.createElement("span");
        roleTag.className = "role-tag";
        roleTag.textContent = t("roleFinal");
        modelStack.append(roleTag);
      }
      th.append(modelStack);

      const statusTd = document.createElement("td");
      statusTd.dataset.label = t("colStatus");
      const badge = document.createElement("span");
      badge.className = "status-tag measured";
      badge.textContent = `${t("statusMeasured")} (${item.samples})`;
      statusTd.append(badge);

      const werTd = document.createElement("td");
      werTd.dataset.label = t("colWer");
      werTd.className = "mono-num";
      werTd.textContent = `${(item.wer * 100).toFixed(2)}%`;

      const cerTd = document.createElement("td");
      cerTd.dataset.label = t("colCer");
      cerTd.className = "mono-num";
      cerTd.textContent = `${(item.cer * 100).toFixed(2)}%`;

      const sdiTd = document.createElement("td");
      sdiTd.dataset.label = t("colSdi");
      sdiTd.className = "mono-num";
      sdiTd.textContent = `${item.substitutions} / ${item.deletions} / ${item.insertions}`;

      const infTd = document.createElement("td");
      infTd.dataset.label = t("colMeanInf");
      infTd.className = "mono-num";
      infTd.textContent = `${item.mean_inference_seconds.toFixed(2)} s`;

      const rtfTd = document.createElement("td");
      rtfTd.dataset.label = t("colRtf");
      rtfTd.className = "mono-num";
      rtfTd.textContent = item.rtf.toFixed(4);

      tr.append(th, statusTd, werTd, cerTd, sdiTd, infTd, rtfTd);
      benchmarkTbody.append(tr);
    }
  }

  benchmarkBars.replaceChildren();
  if (!sortedModels.length) {
    const empty = document.createElement("p");
    empty.className = "tile-hint";
    empty.textContent = t("noBenchData");
    benchmarkBars.append(empty);
    return;
  }

  const maxWer = Math.max(...sortedModels.map((m) => m.wer), 0.01);
  const maxRtf = Math.max(...sortedModels.map((m) => m.rtf), 0.1);

  const werGroup = document.createElement("div");
  werGroup.className = "bar-group";
  const werHeading = document.createElement("p");
  werHeading.className = "bar-group-title";
  werHeading.textContent = t("werBarTitle");
  werGroup.append(werHeading);

  for (const m of sortedModels) {
    const row = document.createElement("div");
    row.className = "bar-row";
    const meta = document.createElement("div");
    meta.className = "bar-meta";
    const name = document.createElement("span");
    name.className = "bar-model-label";
    name.textContent = m.model;
    const val = document.createElement("strong");
    val.className = "mono-num";
    val.textContent = `${(m.wer * 100).toFixed(2)}%`;
    meta.append(name, val);
    const track = document.createElement("div");
    track.className = "bar-track";
    const fill = document.createElement("div");
    fill.className = "bar-fill";
    fill.style.inlineSize = `${Math.max(4, (m.wer / maxWer) * 100)}%`;
    track.append(fill);
    row.append(meta, track);
    werGroup.append(row);
  }

  const rtfGroup = document.createElement("div");
  rtfGroup.className = "bar-group";
  const rtfHeading = document.createElement("p");
  rtfHeading.className = "bar-group-title";
  rtfHeading.textContent = t("rtfBarTitle");
  rtfGroup.append(rtfHeading);

  for (const m of sortedModels) {
    const row = document.createElement("div");
    row.className = "bar-row";
    const meta = document.createElement("div");
    meta.className = "bar-meta";
    const name = document.createElement("span");
    name.className = "bar-model-label";
    name.textContent = m.model;
    const val = document.createElement("strong");
    val.className = "mono-num";
    val.textContent = `${m.rtf.toFixed(4)} (${m.mean_inference_seconds.toFixed(2)} s)`;
    meta.append(name, val);
    const track = document.createElement("div");
    track.className = "bar-track";
    const fill = document.createElement("div");
    fill.className = "bar-fill rtf-fill";
    fill.style.inlineSize = `${Math.max(4, (m.rtf / maxRtf) * 100)}%`;
    track.append(fill);
    row.append(meta, track);
    rtfGroup.append(row);
  }

  benchmarkBars.append(werGroup, rtfGroup);
}

function renderTelemetry(payload) {
  cachedTelemetryPayload = payload;
  const records = Array.isArray(payload.records) ? payload.records : [];
  const summary = payload.summary || {};

  kpiSessionCount.textContent = String(summary.count || 0);
  if (summary.count > 0 && typeof summary.mean_wer === "number") {
    const latText =
      typeof summary.mean_chunk_latency_seconds === "number"
        ? ` · ${(summary.mean_chunk_latency_seconds * 1000).toFixed(0)} ms`
        : "";
    kpiSessionWer.textContent = `${t("meanWerLabel")} ${(summary.mean_wer * 100).toFixed(1)}%${latText}`;
  } else {
    kpiSessionWer.textContent = t("noSessionsYet");
  }

  telemetryTbody.replaceChildren();
  if (!records.length) {
    const tr = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = 6;
    td.className = "empty-cell";
    td.textContent = t("noTelemetryRows");
    tr.append(td);
    telemetryTbody.append(tr);
    return;
  }

  for (const rec of [...records].reverse()) {
    const tr = document.createElement("tr");

    const th = document.createElement("th");
    th.scope = "row";
    th.textContent = String(rec.session_id || "").slice(0, 12);

    const timeTd = document.createElement("td");
    timeTd.dataset.label = t("colTime");
    timeTd.className = "mono-num";
    const parsedDate = rec.recorded_at ? new Date(rec.recorded_at) : null;
    const locale = currentLang === "id" ? "id-ID" : "en-US";
    timeTd.textContent =
      parsedDate && !Number.isNaN(parsedDate.getTime())
        ? parsedDate.toLocaleString(locale)
        : String(rec.recorded_at || "—");

    const refTd = document.createElement("td");
    refTd.dataset.label = t("colReference");
    refTd.textContent = rec.reference || "";

    const hypTd = document.createElement("td");
    hypTd.dataset.label = t("colHypothesis");
    hypTd.textContent = rec.hypothesis || "";

    const werTd = document.createElement("td");
    werTd.dataset.label = t("colWer");
    werTd.className = "mono-num";
    werTd.textContent = typeof rec.wer === "number" ? `${(rec.wer * 100).toFixed(1)}%` : "—";

    const latTd = document.createElement("td");
    latTd.dataset.label = t("colLatency");
    latTd.className = "mono-num";
    latTd.textContent =
      typeof rec.mean_chunk_latency_seconds === "number"
        ? `${(rec.mean_chunk_latency_seconds * 1000).toFixed(0)} ms`
        : "—";

    tr.append(th, timeTd, refTd, hypTd, werTd, latTd);
    telemetryTbody.append(tr);
  }
}

async function loadBenchmarks() {
  const response = await fetch("/api/benchmarks");
  if (!response.ok) throw new Error(`Benchmarks request failed (${response.status}).`);
  const payload = await response.json();
  renderBenchmarks(payload);
}

async function loadTelemetry() {
  const response = await fetch("/api/telemetry");
  if (!response.ok) throw new Error(`Telemetry request failed (${response.status}).`);
  const payload = await response.json();
  renderTelemetry(payload);
}

function refreshEvaluationDashboard() {
  loadBenchmarks().catch(() => {});
  loadTelemetry().catch(() => {});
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
  if (isStarting || isRecording || isFinalizing) return;
  isStarting = true;
  recordButton.disabled = true;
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
    isFinalizing = false;
    lastConfirmedTicket = null;
    currentOrder = [];
    saveEvaluationButton.disabled = true;
    clearButton.disabled = true;
    evaluationMessage.textContent = "";
    evaluationMessage.className = "inline-feedback";
    orderFeedback.textContent = "";
    orderFeedback.className = "inline-feedback";
    audioTimeElement.textContent = "0.0 s";
    latencyElement.textContent = "—";
    updateDraftBadge("draft");
    renderTranscriptBubbles([], "", false);
    renderOrder([]);
    syncClearButtonState();
    queuedSamples = [];
    queuedLength = 0;

    setStatus("statusConnecting", "working");
    setMessage("loadingModelHint");
    stream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true, channelCount: 1 },
    });
    audioContext = new AudioContext();
    if (audioContext.state === "suspended") {
      await audioContext.resume();
    }
    await loadAudioWorklet(audioContext);
    source = audioContext.createMediaStreamSource(stream);
    worklet = new AudioWorkletNode(audioContext, "pcm-capture", {
      processorOptions: { targetSampleRate: 16000 },
    });
    socket = new WebSocket(
      `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws/transcribe`,
    );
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
        isFinalizing = false;
        recordButton.disabled = false;
        setMessage("errRecognition", result.message);
        setStatus("statusError", "error");
        syncClearButtonState();
        return;
      }
      renderTranscriptBubbles(
        result.segments || [],
        result.partial || "",
        result.type === "final",
      );
      audioTimeElement.textContent = `${result.audio_seconds.toFixed(1)} s`;
      currentOrder = Array.isArray(result.order)
        ? result.order.map((entry) => ({ item: entry.item, quantity: entry.quantity }))
        : [];
      lastConfirmedTicket = null;
      updateDraftBadge("draft");

      if (result.type === "final") {
        finalResult = result;
        isFinalizing = false;
        recordButton.disabled = false;
        saveEvaluationButton.disabled = false;
        setStatus("statusIdle", "done");
        setMessage("reviewHint");
      }
      renderOrder(currentOrder);
      syncClearButtonState();

      requestAnimationFrame(() => {
        const receivedAtMs = result.latest_audio_chunk_received_at_ms;
        if (
          result.type === "partial" &&
          result.has_speech !== false &&
          Number.isFinite(receivedAtMs)
        ) {
          const latencySeconds = Math.max(0, (Date.now() - receivedAtMs) / 1000);
          latencyElement.textContent = `${(latencySeconds * 1000).toFixed(0)} ms (${latencySeconds.toFixed(2)} s)`;
          sessionLatenciesSeconds.push(latencySeconds);
        }
        if (result.type === "final" && finalResult === result) {
          if (referenceElement.value.trim()) {
            saveEvaluation().catch((error) => {
              evaluationMessage.textContent = `${t("errSaveMetrics")}: ${error.message}`;
              evaluationMessage.className = "inline-feedback err";
            });
          } else {
            evaluationMessage.textContent = t("enterRefPrompt");
            evaluationMessage.className = "inline-feedback";
          }
        }
      });
    };
    socket.onerror = () => {
      setMessage("errWsConnect");
      setStatus("statusConnectionError", "error");
    };
    socket.onclose = () => {
      if (isRecording) {
        finishRecording(false);
      } else {
        const wasFinalizing = isFinalizing;
        isFinalizing = false;
        recordButton.disabled = isStarting;
        if (wasFinalizing && !finalResult && currentStatusState !== "error") {
          setStatus("statusConnectionError", "error");
          setMessage("errWsConnect");
        }
        renderOrder(currentOrder);
        syncClearButtonState();
      }
    };
    await new Promise((resolve, reject) => {
      socket.addEventListener("open", resolve, { once: true });
      socket.addEventListener(
        "error",
        () => {
          const connErr = new Error(t("errWsConnect"));
          connErr.isConnectionError = true;
          reject(connErr);
        },
        { once: true },
      );
    });
    worklet.port.onmessage = (event) => {
      const payload = event.data;
      if (payload && payload.type === "flushed") {
        const resolve = resolveWorkletFlush;
        resolveWorkletFlush = null;
        if (resolve) resolve();
        return;
      }
      const samples = payload && payload.type === "samples" ? payload.samples : payload;
      if (payload && typeof payload.rms === "number") {
        updateLevelMeter(payload.rms, true);
      }
      if (samples && samples.length) {
        queuedSamples.push(samples);
        queuedLength += samples.length;
        if (queuedLength >= 12000) transmitQueuedSamples();
      }
    };
    source.connect(worklet);
    worklet.connect(audioContext.destination);
    isStarting = false;
    isRecording = true;
    recordButton.disabled = false;
    recordButtonLabel.textContent = t("stopOrder");
    recordButton.classList.add("recording");
    renderOrder(currentOrder);
    syncClearButtonState();
    setStatus("statusListening", "listening");
    setMessage("listeningHint");
  } catch (error) {
    isStarting = false;
    await finishRecording(false);
    if (error && error.isConnectionError) {
      setStatus("statusConnectionError", "error");
      setMessage("errWsConnect");
    } else {
      setStatus("statusMicUnavailable", "error");
      setMessage("errMicStart", error && error.message ? error.message : String(error));
    }
  }
}

async function finishRecording(sendStop = true) {
  const wasRecording = isRecording;
  const awaitingFinal = sendStop && wasRecording;
  isRecording = false;
  isFinalizing = awaitingFinal;
  recordButton.disabled = true;
  clearButton.disabled = true;
  updateLevelMeter(0, false);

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
        const timer = setTimeout(() => {
          resolveWorkletFlush = null;
          resolve();
        }, 300);
        resolveWorkletFlush = () => {
          clearTimeout(timer);
          resolve();
        };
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
    if (awaitingFinal) {
      setStatus("statusFinalizing", "working");
      socket.send(JSON.stringify({ type: "stop" }));
    } else {
      socket.close();
    }
  } else {
    isFinalizing = false;
  }
  recordButtonLabel.textContent = t("startOrder");
  recordButton.classList.remove("recording");
  recordButton.disabled = isFinalizing;
  renderOrder(currentOrder);
  syncClearButtonState();
}

async function saveEvaluation() {
  if (evaluationSaved || evaluationSaving) return;
  if (!finalResult) throw new Error(t("errStopBeforeSave"));
  if (!referenceElement.value.trim()) {
    throw new Error(t("errEnterRefBeforeSave"));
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
        hypothesis: finalResult.asr_text ?? finalResult.text ?? "",
        chunk_latencies_seconds: sessionLatenciesSeconds,
      }),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Telemetry request failed.");
    evaluationMessage.textContent = `${t("savedPrefix")} ${(result.wer * 100).toFixed(1)}%`;
    evaluationMessage.className = "inline-feedback ok";
    evaluationSaved = true;
    loadTelemetry().catch(() => {});
  } catch (error) {
    saveEvaluationButton.disabled = false;
    throw error;
  } finally {
    evaluationSaving = false;
  }
}

async function exportTelemetryJsonl(targetElement = evaluationMessage) {
  const feedbackEl = targetElement || evaluationMessage;
  try {
    const response = await fetch("/api/telemetry/export");
    if (!response.ok) {
      let detail = `HTTP ${response.status}`;
      try {
        const result = await response.json();
        if (result && result.detail) detail = result.detail;
      } catch (e) {}
      throw new Error(detail);
    }
    const url = URL.createObjectURL(await response.blob());
    const link = document.createElement("a");
    link.href = url;
    link.download = "warung-asr-metrics.jsonl";
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 0);
    feedbackEl.textContent = t("exportedMsg");
    feedbackEl.className = "inline-feedback ok";
  } catch (error) {
    feedbackEl.textContent = `${t("errExportMetrics")}: ${error.message}`;
    feedbackEl.className = "inline-feedback err";
  }
}

function resetSession() {
  if (isStarting || isRecording || isFinalizing) return;
  finalResult = null;
  sessionLatenciesSeconds = [];
  evaluationSaved = false;
  evaluationSaving = false;
  lastRenderedChunkId = 0;
  currentOrder = [];
  lastConfirmedTicket = null;
  saveEvaluationButton.disabled = true;
  evaluationMessage.textContent = "";
  evaluationMessage.className = "inline-feedback";
  orderFeedback.textContent = "";
  orderFeedback.className = "inline-feedback";
  updateDraftBadge("draft");
  renderTranscriptBubbles([], "", false);
  renderOrder([]);
  audioTimeElement.textContent = "0.0 s";
  latencyElement.textContent = "—";
  setMessage("defaultHint");
  setStatus("statusIdle", "");
  updateLevelMeter(0, false);
  syncClearButtonState();
}

recordButton.addEventListener("click", () => {
  if (isRecording) finishRecording();
  else startRecording();
});

saveEvaluationButton.addEventListener("click", () => {
  if (evaluationSaved) return;
  saveEvaluation().catch((error) => {
    evaluationMessage.textContent = `${t("errSaveMetrics")}: ${error.message}`;
    evaluationMessage.className = "inline-feedback err";
  });
});

if (exportMetricsEvalButton) {
  exportMetricsEvalButton.addEventListener("click", () => exportTelemetryJsonl(evalExportMessage));
}
if (refreshEvalButton) {
  refreshEvalButton.addEventListener("click", refreshEvaluationDashboard);
}

clearButton.addEventListener("click", resetSession);

confirmOrderButton.addEventListener("click", () => {
  if (isStarting || isRecording || isFinalizing || !currentOrder.length) return;
  const now = new Date();
  const locale = currentLang === "id" ? "id-ID" : "en-US";
  const timeText = now.toLocaleTimeString(locale, { hour: "2-digit", minute: "2-digit" });
  const ticket = {
    number: confirmedOrders.length + 1,
    time: timeText,
    items: currentOrder.map((entry) => ({ item: entry.item, quantity: entry.quantity })),
  };
  confirmedOrders.unshift(ticket);
  lastConfirmedTicket = ticket;
  renderConfirmedTickets();
  currentOrder = [];
  updateDraftBadge("confirmed");
  renderOrder([]);
  orderFeedback.textContent = `${t("orderConfirmedMsg")} (#${ticket.number} · ${ticket.time})`;
  orderFeedback.className = "inline-feedback ok";
  syncClearButtonState();
});

applyTranslations();

loadMenu().catch((error) => {
  menuChipsContainer.textContent = t("errMenuUnavailable");
  setMessage("errLoadMenu", error.message);
});

loadBenchmarks().catch(() => {});
loadTelemetry().catch(() => {});
