import { createBuilder } from "./builder.js";
import { createMatcher, MAX_PHRASES, parsePhrases, readListFile, tidy } from "./phrases.js";

const $ = (id) => document.getElementById(id);
const STORAGE_KEY = "voicefont";
const REBUILD_DELAY = 350;
const BLANK = { name: "My Voice", color: "#e5484d", phrases: [] };
const SAMPLES = {
  arman: "In today's world, it's crucial to dive in. Or you could say what you mean.",
  "ai-slop": "Here's the thing: this isn't just a font, it's a testament to words you've read too often.",
  blank: "Type here. Add a phrase to your list and it gets a squiggle.",
};

async function load(path, read) {
  const response = await fetch(path);
  if (!response.ok) {
    setStatus(`Could not load ${path}. Serve the voicefont folder, then open /web/.`, true);
    throw new Error(`${path} returned ${response.status}`);
  }
  return response[read]();
}

const [inter, licenseText, arman, aiSlop] = await Promise.all([
  load("fonts/inter-regular.ttf", "arrayBuffer"),
  load("fonts/Inter-OFL.txt", "text"),
  load("../presets/arman.json", "json"),
  load("../presets/ai-slop.json", "json"),
]);
const PRESETS = { arman, "ai-slop": aiSlop, blank: BLANK };
const INTER = { label: "Inter", bytes: inter, licenseText };

const state = {
  ...loadSaved(),
  base: INTER,
  skipped: new Map(),
  font: null, // { bytes, fileName } for the build on screen
};
let candidate = null; // a newly chosen base font that has not built yet
let previous = null; // what Undo restores
let match = createMatcher([]);
let face = null;
let faceCount = 0;
let engine = "loading";
let timer = 0;
let revision = 0;

const build = createBuilder({
  onReady() {
    engine = "ready";
  },
  onFailed(message) {
    engine = "failed";
    setStatus(`The font engine could not start. Check your connection and reload. (${message})`, true);
  },
});

function loadSaved() {
  try {
    const saved = readListFile(localStorage.getItem(STORAGE_KEY) ?? "");
    return { name: saved.name ?? BLANK.name, color: saved.color ?? BLANK.color, phrases: tidy(saved.phrases).phrases };
  } catch {
    return structuredClone(arman);
  }
}

function save() {
  try {
    localStorage.setItem(STORAGE_KEY, listJson());
  } catch {
    // Private windows can refuse storage. The page works without it.
  }
}

const listJson = () => JSON.stringify({ name: fontName(), color: state.color, phrases: state.phrases }, null, 2);
const fontName = () => state.name.trim() || BLANK.name;
const fileStem = () => fontName().replace(/[^\p{L}\p{N}]+/gu, "") || "VoiceFont";
const plural = (count, word) => `${count} ${word}${count === 1 ? "" : "s"}`;

// Building

function setStatus(text, failed = false) {
  $("status").textContent = text;
  $("status").classList.toggle("failed", failed);
}

function changed() {
  save();
  state.font = null;
  $("download").disabled = true;
  revision += 1;
  clearTimeout(timer);
  timer = setTimeout(rebuild, REBUILD_DELAY);
}

async function rebuild() {
  clearTimeout(timer);
  if (engine === "failed") return;
  setStatus(engine === "loading" ? "Loading the font engine. The first visit takes a few seconds." : buildingText());

  const startedAt = revision;
  const base = candidate ?? state.base;
  const { phrases } = state;
  const family = fontName();
  const result = await build({ base: base.bytes, phrases, family, color: state.color, licenseText: base.licenseText });
  if (!result || startedAt !== revision) return;

  const onlyNeedsPhrases = !phrases.length && result.error?.startsWith("Add at least one phrase");
  if (!result.ok && !onlyNeedsPhrases) {
    if (!candidate) {
      await showFont(base.bytes, []);
      return setStatus(result.error, true);
    }
    candidate = null;
    showBaseError(`${base.label}: ${result.error}`);
    return rebuild();
  }

  state.base = base;
  candidate = null;
  state.skipped = new Map((result.skipped ?? []).map(({ phrase, reason }) => [phrase, reason]));
  renderBase();
  if (onlyNeedsPhrases) {
    await showFont(base.bytes, []);
    return setStatus("Add a phrase to build your font.");
  }

  await showFont(result.data, result.phrases);
  if (startedAt !== revision) return;
  state.font = { bytes: result.data, fileName: `${fileStem()}.ttf` };
  $("download").disabled = false;
  const skipped = state.skipped.size ? `, ${state.skipped.size} skipped` : "";
  setStatus(`${plural(result.phrases.length, "phrase")}${skipped}, ${Math.round(result.data.length / 1024)} KB`);
}

const buildingText = () => (state.phrases.length > 150 ? "Building. Long lists take a while." : "Building");

async function showFont(bytes, accepted) {
  // A fresh family name each time, so the browser never reuses the last build.
  const next = new FontFace(`voice-${++faceCount}`, bytes);
  await next.load();
  document.fonts.add(next);
  document.documentElement.style.setProperty("--voice", next.family);
  if (face) document.fonts.delete(face);
  face = next;
  match = createMatcher(accepted);
  renderList();
  renderHits();
}

// Rendering

function renderList() {
  const rows = state.phrases.map((phrase) => {
    const row = document.createElement("li");
    row.dataset.phrase = phrase;
    const text = document.createElement("span");
    text.className = "text";
    text.textContent = phrase;
    const reason = state.skipped.get(phrase);
    if (reason) {
      row.className = "skipped";
      const note = document.createElement("span");
      note.className = "reason";
      note.textContent = `Skipped: ${reason}`;
      text.append(note);
    }
    const times = document.createElement("span");
    times.className = "times";
    const remove = document.createElement("button");
    remove.type = "button";
    remove.textContent = "×";
    remove.setAttribute("aria-label", `Remove ${phrase}`);
    row.append(text, times, remove);
    return row;
  });
  $("phrases").replaceChildren(...rows);
  $("phrases").hidden = !rows.length;
  $("empty").hidden = rows.length > 0;
  $("count").textContent = `${rows.length} of ${MAX_PHRASES}`;
}

function renderHits() {
  const counts = match($("draft").value);
  for (const row of $("phrases").children) {
    const count = counts.get(row.dataset.phrase) ?? 0;
    row.classList.toggle("hit", count > 0);
    row.querySelector(".times").textContent = count > 1 ? `${count} times` : "";
  }
  const output = $("hits");
  if (!counts.size) {
    output.textContent = "Nothing from your list in this text.";
    return;
  }
  const names = [...counts].flatMap(([phrase, count], index) => {
    const name = document.createElement("b");
    name.textContent = phrase;
    return [index ? ", " : "", name, count > 1 ? ` (${count} times)` : ""];
  });
  output.replaceChildren("From your list: ", ...names);
}

function renderSettings() {
  $("name").value = state.name;
  $("color").value = state.color;
  document.documentElement.style.setProperty("--squiggle", state.color);
  let isSwatch = false;
  for (const swatch of document.querySelectorAll("[data-color]")) {
    const active = swatch.dataset.color === state.color;
    isSwatch ||= active;
    swatch.setAttribute("aria-pressed", active);
  }
  $("color").classList.toggle("custom", !isSwatch);
}

function renderBase() {
  $("base-name").textContent = state.base.label;
  $("reset-base").hidden = state.base === INTER;
}

function showBaseError(message) {
  $("base-error").textContent = message;
  $("base-error").hidden = !message;
}

function showNotice(message, canUndo) {
  $("notice").hidden = !message;
  $("notice").firstElementChild.textContent = message;
  $("undo").hidden = !canUndo;
}

// Editing

function replaceList(next, message) {
  previous = Object.fromEntries(Object.keys(next).map((key) => [key, state[key]]));
  const { phrases, dropped } = tidy(next.phrases);
  Object.assign(state, { ...next, phrases });
  const overflow = dropped ? ` ${plural(dropped, "phrase")} left out: the limit is ${MAX_PHRASES}.` : "";
  showNotice(message + overflow, true);
  renderSettings();
  renderList();
  renderHits();
  changed();
}

function addPhrases() {
  const known = new Set(state.phrases);
  const added = [...new Set(parsePhrases($("add").value))].filter((phrase) => !known.has(phrase));
  const typed = $("add").value.trim();
  $("add").value = "";
  if (!typed) return;
  if (!added.length) return showNotice("Already on your list.", false);
  const room = MAX_PHRASES - state.phrases.length;
  if (room <= 0) {
    $("add").value = typed;
    return showNotice(`Your list is full at ${MAX_PHRASES}. Remove a phrase first.`, false);
  }
  const kept = added.slice(0, room);
  const dropped = added.length - kept.length;
  const overflow = dropped ? ` ${plural(dropped, "phrase")} left out: the limit is ${MAX_PHRASES}.` : "";
  replaceList({ phrases: [...kept, ...state.phrases] }, `Added ${plural(kept.length, "phrase")}.${overflow}`);
  $("phrases").scrollTop = 0;
}

function saveFile(contents, fileName, type) {
  const url = URL.createObjectURL(new Blob([contents], { type }));
  const link = document.createElement("a");
  link.href = url;
  link.download = fileName;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}

/** Read the chosen file and clear the input, so picking the same file again still fires. */
function takeFile(input) {
  const [file] = input.files;
  input.value = "";
  return file;
}

$("draft").addEventListener("input", () => {
  $("draft").dataset.edited = "true";
  renderHits();
});

$("add-form").addEventListener("submit", (event) => {
  event.preventDefault();
  addPhrases();
});
$("add").addEventListener("keydown", (event) => {
  if (event.key !== "Enter" || event.shiftKey || event.isComposing) return;
  event.preventDefault();
  addPhrases();
});

$("phrases").addEventListener("click", (event) => {
  const row = event.target.closest("button")?.closest("li");
  if (!row) return;
  const index = [...$("phrases").children].indexOf(row);
  const { phrase } = row.dataset;
  const { scrollTop } = $("phrases");
  replaceList({ phrases: state.phrases.filter((other) => other !== phrase) }, `Removed “${phrase}”.`);
  $("phrases").scrollTop = scrollTop;
  const neighbour = $("phrases").children[Math.min(index, state.phrases.length - 1)];
  (neighbour?.querySelector("button") ?? $("add")).focus({ preventScroll: true });
});

$("undo").addEventListener("click", () => {
  Object.assign(state, previous);
  showNotice("", false);
  renderSettings();
  renderList();
  renderHits();
  changed();
  $("add").focus();
});

for (const button of document.querySelectorAll("[data-preset]")) {
  button.addEventListener("click", () => {
    const key = button.dataset.preset;
    if (!$("draft").dataset.edited) $("draft").value = SAMPLES[key];
    replaceList(structuredClone(PRESETS[key]), key === "blank" ? "Cleared your list." : "Replaced your list.");
  });
}

$("name").addEventListener("input", (event) => {
  state.name = event.target.value;
  changed();
});

function setColor(color) {
  state.color = color;
  renderSettings();
  changed();
}
$("color").addEventListener("input", (event) => setColor(event.target.value));
for (const swatch of document.querySelectorAll("[data-color]")) {
  swatch.style.setProperty("--swatch", swatch.dataset.color);
  swatch.addEventListener("click", () => setColor(swatch.dataset.color));
}

$("upload").addEventListener("click", () => $("base-file").click());
$("base-file").addEventListener("change", async (event) => {
  const file = takeFile(event.target);
  if (!file) return;
  showBaseError("");
  candidate = { label: file.name, bytes: await file.arrayBuffer(), licenseText: "" };
  changed();
  rebuild();
});
$("reset-base").addEventListener("click", () => {
  showBaseError("");
  candidate = INTER;
  changed();
  rebuild();
  $("upload").focus();
});

$("export").addEventListener("click", () => saveFile(listJson(), `${fileStem()}.json`, "application/json"));
$("import").addEventListener("click", () => $("import-file").click());
$("import-file").addEventListener("change", async (event) => {
  const file = takeFile(event.target);
  if (!file) return;
  try {
    const list = readListFile(await file.text());
    const next = { name: list.name ?? state.name, color: list.color ?? state.color, phrases: list.phrases };
    replaceList(next, `Opened ${file.name}.`);
  } catch (error) {
    showNotice(error.message, false);
  }
});

$("download").addEventListener("click", () => {
  if (state.font) saveFile(state.font.bytes, state.font.fileName, "font/ttf");
});

$("draft").value = SAMPLES.arman;
renderSettings();
renderList();
renderBase();
rebuild();
