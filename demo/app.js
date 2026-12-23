// This script types characters, moves things and flips the font switch.
// The answers on the page (letters, digits, sums, sorted numbers) come from the fonts.
// Add ?manual to the address to stop the speech from starting by itself.

const $ = (id) => document.getElementById(id);
const root = document.documentElement;
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const wait = (ms) => new Promise((done) => setTimeout(done, ms));
const painted = () => new Promise((done) => requestAnimationFrame(() => setTimeout(done)));
const LEAD = "this first part gives the font room to think. ";
const MAX_TILDES = 52;

// --- The speech -------------------------------------------------------------------------
// [what is typed, how many tildes follow]

const WIDE = {
  stage: 1920, size: 56, row: 80, edge: 64,
  lines: [["hello, ", 12], ["there is ", 36], ["a tiny ", 45], ["each time you type ", 48],
    ["i learned ", 28], ["your browser ", 37], ["fonts were ", 38]],
};
const NARROW = {
  stage: 390, size: 27.5, row: 42, edge: 20,
  lines: [["hello, ", 12], ["there is ", 16], ["javascript ", 8], ["a tiny ", 20], ["inside ", 17],
    ["each time ", 17], ["it runs ", 14], ["the next ", 7], ["i learned ", 18], ["by heart. ", 12],
    ["does all ", 12], ["as it ", 9], ["fonts were ", 14], ["think, but ", 12]],
};

const speech = $("speech");
const narrow = matchMedia("(max-width: 700px)");
let rows = [];
let run = 0; // goes up whenever the switch moves, so an older run knows to stop

function setRow(row, lit) {
  row.classList.toggle("lit", lit);
  row.querySelector(".time").textContent = "";
}

function buildSpeech() {
  const plan = narrow.matches ? NARROW : WIDE;
  speech.classList.toggle("narrow", narrow.matches);
  for (const [name, value] of Object.entries({ stage: plan.stage, fs: plan.size, "row-h": plan.row, edge: plan.edge, rows: plan.lines.length })) {
    speech.style.setProperty(`--${name}`, value);
  }
  rows = plan.lines.map(([start, tildes]) => {
    const row = document.createElement("div");
    row.className = "row";
    row.innerHTML = '<div class="clip"><span class="line"></span></div><span class="time"></span>';
    row.querySelector(".line").textContent = LEAD + start + "~".repeat(tildes);
    return row;
  });
  speech.firstElementChild.replaceChildren(...rows);
  scaleSpeech();
}

// Scaling with a transform keeps the finished layout. Changing the font size would make the
// browser run every network again on each resize.
function scaleSpeech() {
  speech.style.setProperty("--scale", root.clientWidth / (narrow.matches ? NARROW : WIDE).stage);
}

async function setFonts(on) {
  const mine = ++run;
  $("font-switch").setAttribute("aria-checked", on);
  if (!on) {
    root.classList.add("fonts-off");
    rows.forEach((row) => setRow(row, false));
    return;
  }
  await wait(calm ? 0 : 200); // let the switch finish moving before layout blocks the page
  for (const row of rows) {
    await painted();
    if (mine !== run) return;
    const start = performance.now();
    setRow(row, true);
    row.querySelector(".line").getBoundingClientRect(); // makes the browser lay the line out now
    row.querySelector(".time").textContent = `${((performance.now() - start) / 1000).toFixed(2)} s`;
  }
  await painted();
  if (mine === run) root.classList.remove("fonts-off");
}

$("font-switch").onclick = () => setFonts($("font-switch").getAttribute("aria-checked") !== "true");
$("runup").onclick = () => {
  const shown = speech.classList.toggle("show-lead");
  $("runup").setAttribute("aria-pressed", shown);
  $("runup-note").hidden = !shown;
};
addEventListener("resize", scaleSpeech);
narrow.addEventListener("change", () => {
  buildSpeech();
  setFonts($("font-switch").getAttribute("aria-checked") === "true");
});

// When you type into a box, Chrome reuses the layout of the text that did not change, so the
// font would only see part of the line. Changing a feature setting makes it start over.
function layOutAgain(input) {
  input.classList.toggle("again");
}

// --- One tilde, one letter --------------------------------------------------------------

const writer = $("writer-input");
const key = $("tilde-key");

function writerChanged() {
  let seen = 0;
  const capped = writer.value.replace(/~/g, (c) => (++seen > MAX_TILDES ? "" : c));
  if (capped !== writer.value) writer.value = capped;
  const count = Math.min(seen, MAX_TILDES);
  const before = writer.value.indexOf("~");
  $("writer-raw").textContent = writer.value;
  $("writer-clear").disabled = !count;
  key.disabled = count === MAX_TILDES;
  $("writer-status").textContent =
    count === MAX_TILDES ? "That is 52 tildes, the most this font can handle in one line."
    : count && before < 40 ? `There are ${before} characters before the first ~. The font needs about 40, or it may leave the tildes alone.`
    : "";
}

function setWriter(value) {
  writer.value = value;
  writerChanged();
  writer.setSelectionRange(value.length, value.length);
  writer.scrollLeft = writer.scrollWidth;
}

const pressTilde = () => { if (!key.disabled) setWriter(writer.value + "~"); };
let held = false;
key.onpointerdown = async (event) => {
  if (event.button) return;
  held = true;
  key.classList.add("down");
  await painted();
  pressTilde();
  await wait(380);
  while (held) { // wait for each letter to be drawn before typing the next tilde
    pressTilde();
    await painted();
    await wait(60);
  }
};
const release = () => { held = false; key.classList.remove("down"); };
for (const type of ["pointerup", "pointercancel", "blur"]) addEventListener(type, release);
key.onclick = (event) => { if (!event.detail) pressTilde(); }; // Enter or Space
key.oncontextmenu = (event) => event.preventDefault();
writer.oninput = () => { layOutAgain(writer); writerChanged(); };
$("writer-clear").onclick = () => setWriter(writer.value.replaceAll("~", ""));
$("starts").onclick = (event) => {
  const chosen = event.target.closest("button");
  if (!chosen) return;
  for (const b of $("starts").children) b.setAttribute("aria-pressed", b === chosen);
  setWriter(LEAD + chosen.textContent);
};

// --- Digits -----------------------------------------------------------------------------

const DRAWINGS = [
  ".###.#...##..###.#.###..##...#.###.", "..#...##....#....#....#....#...###.",
  ".###.#...#....#...#...#...#...#####", "#####...#...#.....#.....##...#.###.",
  "...#...##..#.#.#..#.#####...#....#.", "######....####.....#....##...#.###.",
  "..##..#...#....####.#...##...#.###.", "#####....#...#...#...#....#....#...",
  ".###.#...##...#.###.#...##...#.###.", ".###.#...##...#.####....#...#..##..",
];
let pixels = [...DRAWINGS[7]];
let drawing = 0;
const cells = pixels.map((_, i) => {
  const cell = document.createElement("button");
  cell.type = "button";
  cell.tabIndex = i ? -1 : 0;
  cell.setAttribute("aria-label", `Row ${Math.floor(i / 5) + 1}, column ${(i % 5) + 1}`);
  return cell;
});
$("grid").append(...cells);

function showPixels(typed = pixels.length) {
  cells.forEach((cell, i) => cell.setAttribute("aria-pressed", i < typed && pixels[i] === "#"));
  const text = pixels.slice(0, typed).join("") + (typed === pixels.length ? "=" : "");
  $("digit-line").textContent = text;
  $("digit-big").textContent = text;
}

async function typeDrawing(next) {
  const mine = ++drawing;
  pixels = [...next];
  for (let i = 1; !calm && i < pixels.length; i++) {
    showPixels(i);
    await wait(20);
    if (mine !== drawing) return;
  }
  showPixels();
}

function setPixel(i, value) {
  drawing++;
  pixels[i] = value;
  showPixels();
}

let brush = null;
$("grid").onpointerdown = (event) => {
  const i = cells.indexOf(event.target);
  if (i < 0 || event.button) return;
  event.target.releasePointerCapture?.(event.pointerId);
  brush = pixels[i] === "#" ? "." : "#";
  setPixel(i, brush);
};
addEventListener("pointermove", (event) => {
  if (!brush) return;
  const i = cells.indexOf(document.elementFromPoint(event.clientX, event.clientY));
  if (i >= 0 && pixels[i] !== brush) setPixel(i, brush);
});
for (const type of ["pointerup", "pointercancel"]) addEventListener(type, () => { brush = null; });
$("grid").onclick = (event) => { // Enter or Space
  const i = cells.indexOf(event.target);
  if (i >= 0 && !event.detail) setPixel(i, pixels[i] === "#" ? "." : "#");
};
$("grid").onkeydown = (event) => {
  const step = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -5, ArrowDown: 5 }[event.key];
  const from = cells.indexOf(event.target);
  if (!step || !cells[from + step]) return;
  event.preventDefault();
  cells[from].tabIndex = -1;
  cells[from + step].tabIndex = 0;
  cells[from + step].focus();
};
DRAWINGS.forEach((picture, digit) => {
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = digit;
  button.onclick = () => typeDrawing(picture);
  $("presets").append(button);
});
$("wipe").onclick = () => typeDrawing(".".repeat(35));
$("smudge").onclick = () => {
  drawing++;
  const left = [...pixels.keys()];
  for (let n = 0; n < 3; n++) {
    const [i] = left.splice(Math.floor(Math.random() * left.length), 1);
    pixels[i] = pixels[i] === "#" ? "." : "#";
  }
  showPixels();
};

// --- Sums and sorting -------------------------------------------------------------------

// Shrinks long lines so the end stays in view.
function fit(input) {
  input.style.setProperty("--fit", 1);
  const over = input.scrollWidth / input.clientWidth;
  if (over > 1) input.style.setProperty("--fit", 0.97 / over);
}

for (const group of document.querySelectorAll("[data-for]")) {
  const input = $(group.dataset.for);
  let typing = 0;
  input.oninput = () => { typing++; layOutAgain(input); fit(input); };
  addEventListener("resize", () => fit(input));
  group.onclick = async (event) => {
    const text = event.target.closest("button")?.textContent;
    if (!text) return;
    const mine = ++typing;
    for (let i = calm ? text.length : 1; i <= text.length; i++) {
      input.value = text.slice(0, i);
      fit(input);
      await wait(70);
      if (mine !== typing) return;
    }
  };
}

// --- What one ~ does --------------------------------------------------------------------

const TYPED = "hello, ";
const NAMES = { " ": "the space", ",": "the comma" };
const cell = (value, before) => {
  const el = document.createElement("div");
  el.className = "cell";
  if (value === null) el.classList.add("none");
  else {
    el.textContent = value < 0 ? `−${-value}` : value;
    if (value > 0) el.classList.add("up");
    if (before !== undefined && before !== value) el.classList.add("changed");
  }
  return el;
};
const lamp = (on, labels) => {
  const el = document.createElement("div");
  el.className = on ? "cell on" : "cell";
  el.textContent = labels[+on];
  return el;
};
const numbers = (now, before) => now.map((v, i) => cell(v, before?.[i]));
const blanks = (n) => Array.from({ length: n }, () => cell(null));
const fired = trace.neurons.at(-1).map((v) => lamp(v > 0, ["off", "on"]));
const [firstOut, lastOut] = trace.outputs;

const STEPS = [
  { text: "The line ends in a ~. To your browser it is a character like any other.", neurons: blanks(32), outputs: blanks(10) },
  { text: "One rule swaps the ~ for 44 invisible glyphs: 32 neurons, 10 outputs and 2 markers. Which glyph sits in a slot is the number that slot holds.", neurons: numbers(trace.neurons[0]), outputs: numbers(firstOut) },
  ...[...TYPED].reverse().slice(0, 6).map((letter, i) => ({
    text: `It reads ${NAMES[letter] ?? `the ${letter}`}${i ? "" : " before the ~, then works backwards"}. Rules swap each neuron for a glyph that stands for a higher or lower number. How far it moves is the weight.`,
    reading: TYPED.length - 1 - i,
    neurons: numbers(trace.neurons[i + 1], trace.neurons[i]),
    outputs: numbers(firstOut),
  })),
  { text: "Every neuron above zero switches on. The others switch off.", neurons: fired, outputs: numbers(firstOut) },
  { text: "Each neuron that is on pushes the ten outputs up or down, again by swapping glyphs.", neurons: fired, outputs: numbers(lastOut, firstOut) },
  { text: `Only the sign of each output is kept. The pattern is ${trace.bits}.`, neurons: fired, outputs: [...trace.bits].map((b) => lamp(b === "1", ["0", "1"])) },
  { text: `That pattern stands for the letter ${trace.letter}. The font deletes its working and leaves one purple ${trace.letter} in the line. The next ~ does it all again.`, neurons: blanks(32), outputs: blanks(10), done: true },
];
let step = 0;
let playing = 0;

function showStep(to) {
  step = to;
  const { text, reading, neurons, outputs, done } = STEPS[step];
  $("trace-line").replaceChildren(...[...TYPED, done ? trace.letter : "~"].map((c, i) => {
    const span = document.createElement("span");
    span.textContent = c;
    if (i === reading) span.className = "reading";
    if (done && i === TYPED.length) span.className = "made";
    return span;
  }));
  $("neurons").replaceChildren(...neurons.map((n) => n.cloneNode(true)));
  $("outputs").replaceChildren(...outputs.map((n) => n.cloneNode(true)));
  $("trace-text").textContent = text;
  $("trace-count").textContent = `${step + 1} of ${STEPS.length}`;
  $("trace-back").disabled = !step;
  $("trace-next").disabled = step === STEPS.length - 1;
}

function stopTrace() {
  playing++;
  $("trace-play").textContent = "Play";
}
$("trace-back").onclick = () => { stopTrace(); showStep(step - 1); };
$("trace-next").onclick = () => { stopTrace(); showStep(step + 1); };
$("trace-play").onclick = async () => {
  if ($("trace-play").textContent === "Stop") return stopTrace();
  const mine = ++playing;
  $("trace-play").textContent = "Stop";
  if (step === STEPS.length - 1) showStep(0);
  while (step < STEPS.length - 1) {
    // Reading the letters is a rhythm, so those steps go faster than the ones with a new idea.
    await wait(STEPS[step].reading === undefined || step === 2 ? 2600 : 1000);
    if (mine !== playing) return;
    showStep(step + 1);
  }
  stopTrace();
};

// --- Copying ----------------------------------------------------------------------------

$("copy-line").onclick = () => {
  const line = rows[0].querySelector(".line");
  getSelection().selectAllChildren(line);
  $("paste").value = getSelection().toString();
};

// --- Start ------------------------------------------------------------------------------

buildSpeech();
setWriter(LEAD + "hello, ");
showPixels();
showStep(0);
document.fonts.ready.then(async () => {
  await Promise.all(['"Plain"', '"Neural Writer"', '"Neural Digits"', '"Abacus"'].map((name) => document.fonts.load(`20px ${name}`)));
  document.querySelectorAll("[data-for]").forEach((group) => fit($(group.dataset.for)));
  root.dataset.ready = "true";
  if (new URLSearchParams(location.search).has("manual")) return;
  await wait(1400);
  if (!run) setFonts(true);
});
