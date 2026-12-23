// This script types characters, draws the grid and flips the font switch.
// The answers on the page (the digit, the sums, the sorted numbers) come from the fonts.
// Add ?manual to the address to stop the switch from turning on by itself.

const $ = (id) => document.getElementById(id);
const root = document.documentElement;
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const wait = (ms) => new Promise((done) => setTimeout(done, ms));
const upTo = (n) => Math.floor(Math.random() * n);
const isDeleting = (event) => Boolean(event.inputType?.startsWith("delete"));

// When the text in a box changes, Chrome reuses the layout of the part that did not, so the
// font would only see some of the line. Changing a feature setting makes it start over.
function layOutAgain(input) {
  input.classList.toggle("again");
}

// Puts cleaned-up text in a box without moving the caret away from where someone is typing.
function replaceTyped(input, text) {
  if (input.value === text) return;
  const fromEnd = input.value.length - input.selectionStart;
  input.value = text;
  const caret = Math.max(0, text.length - fromEnd);
  input.setSelectionRange(caret, caret);
}

// --- The switch -------------------------------------------------------------------------

function setFonts(on) {
  $("font-switch").setAttribute("aria-checked", on);
  root.classList.toggle("fonts-off", !on);
  mathLines.forEach(fit);
}
let switched = false;
$("font-switch").onclick = () => {
  switched = true;
  setFonts(root.classList.contains("fonts-off"));
};

// --- The digit --------------------------------------------------------------------------

const SQUARES = 35;
const DRAWINGS = [
  ".###.#...##..###.#.###..##...#.###.", "..#...##....#....#....#....#...###.",
  ".###.#...#....#...#...#...#...#####", "#####...#...#.....#.....##...#.###.",
  "...#...##..#.#.#..#.#####...#....#.", "######....####.....#....##...#.###.",
  "..##..#...#....####.#...##...#.###.", "#####....#...#...#...#....#....#...",
  ".###.#...##...#.###.#...##...#.###.", ".###.#...##...#.####....#...#..##..",
];
const digitLine = $("digit-line");
let drawing = 0; // goes up with every change, so an older animation knows to stop
const cells = Array.from({ length: SQUARES }, (_, i) => {
  const cell = document.createElement("button");
  cell.type = "button";
  cell.tabIndex = i ? -1 : 0;
  cell.setAttribute("aria-label", `Row ${Math.floor(i / 5) + 1}, column ${(i % 5) + 1}`);
  return cell;
});
$("grid").append(...cells);

function showDrawing(text) {
  replaceTyped(digitLine, text);
  layOutAgain(digitLine);
  $("digit-big").textContent = text;
  cells.forEach((cell, i) => cell.setAttribute("aria-pressed", text[i] === "#"));
}

const squares = () => [...digitLine.value.replace("=", "").padEnd(SQUARES, ".")];

function setSquares(changes) {
  drawing++;
  const next = squares();
  for (const [i, value] of changes) next[i] = value;
  showDrawing(`${next.join("")}=`);
}

async function typeDrawing(picture) {
  const mine = ++drawing;
  for (let i = 1; !calm && i < SQUARES; i++) {
    showDrawing(picture.slice(0, i));
    await wait(16);
    if (mine !== drawing) return;
  }
  showDrawing(`${picture}=`);
}

function flipThree(picture) {
  const left = [...picture.keys()];
  return Array.from({ length: 3 }, () => {
    const [i] = left.splice(upTo(left.length), 1);
    return [i, picture[i] === "#" ? "." : "#"];
  });
}

digitLine.oninput = (event) => {
  const digit = digitLine.value.match(/\d/);
  if (digit) return typeDrawing(DRAWINGS[digit[0]]);
  drawing++;
  const typed = digitLine.value.replaceAll(" ", ".").replace(/[^#.]/g, "").slice(0, SQUARES);
  const closed = typed.length === SQUARES && !isDeleting(event);
  showDrawing(typed + (closed ? "=" : ""));
};

let brush = null;
$("grid").onpointerdown = (event) => {
  const i = cells.indexOf(event.target);
  if (i < 0 || event.button) return;
  event.target.releasePointerCapture?.(event.pointerId);
  brush = squares()[i] === "#" ? "." : "#";
  setSquares([[i, brush]]);
};
addEventListener("pointermove", (event) => {
  if (!brush) return;
  const i = cells.indexOf(document.elementFromPoint(event.clientX, event.clientY));
  if (i >= 0 && squares()[i] !== brush) setSquares([[i, brush]]);
});
for (const type of ["pointerup", "pointercancel"]) addEventListener(type, () => { brush = null; });
$("grid").onclick = (event) => { // Enter or Space
  const i = cells.indexOf(event.target);
  if (i >= 0 && !event.detail) setSquares([[i, squares()[i] === "#" ? "." : "#"]]);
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
$("wipe").onclick = () => typeDrawing(".".repeat(SQUARES));
$("smudge").onclick = () => setSquares(flipThree(squares()));
$("digit-shuffle").onclick = () => {
  const picture = [...DRAWINGS[upTo(DRAWINGS.length)]];
  for (const [i, value] of flipThree(picture)) picture[i] = value;
  typeDrawing(picture.join(""));
};

// --- The math ---------------------------------------------------------------------------

const DIGITS = 12; // on each side of the sign, so the longest answer stays readable on a phone
const SORT_DIGITS = 20;
const mathLines = [...document.querySelectorAll("input.math-text")];
const own = $("own");
const turns = new Map(); // the same idea as `drawing`, for each line

function takeTurn(input) {
  const mine = (turns.get(input) ?? 0) + 1;
  turns.set(input, mine);
  return () => turns.get(input) === mine;
}

// Shrinks long lines so the end stays in view. Browsers disagree on whether these widths include
// the padding, so it measures again until the line fits.
function fit(input) {
  let size = 1;
  input.style.setProperty("--fit", size);
  while (input.scrollWidth > input.clientWidth && size > 0.1) {
    size *= (0.98 * input.clientWidth) / input.scrollWidth;
    input.style.setProperty("--fit", size);
  }
}

function showMath(input, text) {
  replaceTyped(input, text);
  layOutAgain(input);
  fit(input);
}

// Keeps only what makes a sum or a sort. Digits past the end of a number are ignored, the way
// a pocket calculator ignores them.
function tidyMath(typed, deleting) {
  let text = typed.toLowerCase().replaceAll("x", "×").replace(/[−–—]/g, "-");
  if (text.startsWith("s")) {
    if (deleting && !text.startsWith("sort:")) return text;
    return `sort:${text.replace(/\D/g, "").slice(0, SORT_DIGITS)}`;
  }
  // Typing after the = starts a new sum.
  const [, next] = text.split("=");
  if (next) return tidyMath(next, deleting);
  text = text.replace(/[^\d+\-×*÷/=]/g, "");
  const [, a = "", sign = "", b = "", equals = ""] = text.match(/^(?:(\d+)(?:([+\-×*÷/])(?:(\d+)(=)?)?)?)?/);
  return a.slice(0, DIGITS) + sign + b.slice(0, DIGITS) + equals;
}

for (const input of mathLines) {
  input.oninput = (event) => {
    takeTurn(input);
    showMath(input, tidyMath(input.value, isDeleting(event)));
  };
  input.onkeydown = (event) => {
    if (event.key !== "Enter" || !/^\d+[+\-×*÷/]\d+$/.test(input.value)) return;
    takeTurn(input);
    showMath(input, `${input.value}=`);
  };
}
addEventListener("resize", () => mathLines.forEach(fit));

$("examples").onclick = async (event) => {
  const text = event.target.closest("button:not(#math-shuffle)")?.textContent;
  if (!text) return;
  const isMine = takeTurn(own);
  for (let i = calm ? text.length : 1; i <= text.length; i++) {
    showMath(own, text.slice(0, i));
    await wait(70);
    if (!isMine()) return;
  }
};

// Start typing a number anywhere and it lands in the empty line.
addEventListener("keydown", (event) => {
  const plain = !event.ctrlKey && !event.metaKey && !event.altKey;
  if (plain && /^\d$/.test(event.key) && document.activeElement === document.body) own.focus();
});

const number = (digits) => 1 + upTo(10 ** (1 + upTo(digits)) - 1);
const RANDOM = [
  () => `${number(9)}+${number(9)}=`,
  () => `${number(9)}-${number(9)}=`,
  () => `${number(6)}×${number(6)}=`,
  () => `${number(9)}÷${number(3)}=`,
  () => `sort:${Array.from({ length: 5 + upTo(6) }, () => upTo(10)).join("")}`,
];
$("math-shuffle").onclick = () => RANDOM.forEach(async (make, i) => {
  const input = mathLines[i];
  const isMine = takeTurn(input);
  await wait(calm ? 0 : i * 60);
  for (let spin = calm ? 1 : 5; spin && isMine(); spin--) { // the font works out every one of these
    showMath(input, make());
    await wait(70);
  }
});

// --- Start ------------------------------------------------------------------------------

showDrawing(`${DRAWINGS[7]}=`);
Promise.all(['"Plain"', '"Neural Digits"', '"Abacus"'].map((name) => document.fonts.load(`20px ${name}`))).then(async () => {
  mathLines.forEach(fit);
  root.dataset.ready = "true";
  if (new URLSearchParams(location.search).has("manual")) return;
  await wait(calm ? 0 : 900);
  if (!switched) setFonts(true);
});
