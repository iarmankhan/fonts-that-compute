// This script only types, looks words up and holds a key down. The comic lettering is all in the font.

const $ = (id) => document.getElementById(id);
const pick = (list) => list[Math.floor(Math.random() * list.length)];
const calm = matchMedia("(prefers-reduced-motion: reduce)");
const pad = $("pad");

/* Typing into the pad */

const SAMPLES = {
  email: `Hi all,

Per my last email, the waffle situation is now a blocker. Legal has zero bandwidth for another kerfuffle.

Circle back once the penguin has been removed from the roadmap.

Warm regards,
Brenda from Accounts`,
  chat: `who put a pickle in the printer
lol not me
bruh it is literally your pickle
noooooo it is a decorative cucumber
that printer is so cooked`,
  story: `Once upon a time, a very small walrus inherited a castle. It had nine towers, one moat and a serious goblin problem. "Yikes," said the walrus, and opened a spreadsheet.`,
};

const SURPRISES = [
  (a, b, c) => `Today's agenda: ${a}, ${b}, lunch, ${c}.`,
  (a, b) => `Breaking news: ${a} beats ${b} in extra time.`,
  (a, b) => `Shopping list: milk, ${a}, eggs, ${b}.`,
  (a, b) => `In case of fire, shout ${a} and then ${b}.`,
  (a, b) => `The doctor says ${a} is no substitute for ${b}.`,
  (a) => `The new password is ${a}.`,
];

const growsAlone = CSS.supports("field-sizing", "content");
function fit() {
  if (growsAlone) return;
  pad.style.height = "0";
  pad.style.height = `${pad.scrollHeight}px`;
}

let typing = null; // { rest, timer } while the page is typing

function put(text) {
  pad.setRangeText(text, pad.selectionStart, pad.selectionEnd, "end");
  fit();
}

function finishTyping() {
  if (!typing) return;
  clearTimeout(typing.timer);
  const { rest } = typing;
  typing = null;
  put(rest);
}

// Keeps the last line above the buttons while the page types at the end of the text.
function follow() {
  if (pad.selectionEnd !== pad.value.length) return;
  const below = pad.getBoundingClientRect().bottom + document.querySelector(".dock").offsetHeight - innerHeight;
  if (below > 0) scrollBy({ top: below, behavior: "instant" });
}

function type(text) {
  finishTyping();
  if (calm.matches) {
    put(text);
    follow();
    return;
  }
  typing = { rest: text, timer: 0 };
  const step = () => {
    put(typing.rest[0]);
    typing.rest = typing.rest.slice(1);
    follow();
    if (typing.rest) typing.timer = setTimeout(step, 22);
    else typing = null;
  };
  step();
}

function replaceWith(text) {
  finishTyping();
  pad.value = "";
  fit();
  scrollTo({ top: 0, behavior: "instant" });
  if (text) type(text);
}

// Adds a space first when the cursor sits right after a word.
function insert(text) {
  finishTyping();
  const before = pad.value[pad.selectionStart - 1];
  type(before && !/\s/.test(before) ? ` ${text}` : text);
}

for (const event of ["pointerdown", "keydown", "beforeinput"]) pad.addEventListener(event, finishTyping);
pad.addEventListener("input", fit);
addEventListener("resize", fit);
for (const button of document.querySelectorAll("[data-sample]")) {
  button.addEventListener("click", () => replaceWith(SAMPLES[button.dataset.sample]));
}
$("clear").addEventListener("click", () => {
  replaceWith("");
  pad.focus({ preventScroll: true });
});

pad.setSelectionRange(pad.value.length, pad.value.length);
if (matchMedia("(pointer: fine)").matches && !location.hash) pad.focus({ preventScroll: true });
fit();

/* The word list */

const wall = $("wall");
const verdict = $("verdict");
const find = $("find");
const WALL_SIZE = innerWidth < 760 ? 48 : 110;
let words = [];
let roots = []; // the list without its plurals and verb endings
let singles = []; // the roots that are one word
let sampler = [];

const ENDINGS = [["ies", "y"], ["es", ""], ["es", "e"], ["s", ""], ["ing", ""], ["ing", "e"], ["ed", ""], ["ed", "e"]];
function isRoot(word, known) {
  return !ENDINGS.some(([ending, swap]) => {
    if (!word.endsWith(ending)) return false;
    const stem = word.slice(0, -ending.length) + swap;
    return known.has(stem) || (stem.at(-1) === stem.at(-2) && known.has(stem.slice(0, -1)));
  });
}

function shuffled(list) {
  const copy = [...list];
  for (let i = copy.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [copy[i], copy[j]] = [copy[j], copy[i]];
  }
  return copy;
}

function show(list) {
  wall.replaceChildren(...list.map((word) => {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = word;
    return button;
  }));
}

function search() {
  const query = find.value.trim().toLowerCase().replaceAll("’", "'").replace(/\s+/g, " ");
  if (!query) {
    verdict.textContent = "Here are a few. Press one to type it at the top.";
    show(sampler);
    return;
  }
  const rank = (word) => (word === query ? 0 : word.startsWith(query) ? 1 : 2);
  const found = words.filter((word) => word.includes(query)).sort((a, b) => rank(a) - rank(b) || a.length - b.length);
  if (found[0] === query) verdict.textContent = "Yes, that one is funny.";
  else if (found.length) verdict.textContent = "Not that exactly, but these are close.";
  else verdict.textContent = "No match. That is a perfectly serious word.";
  show(found.slice(0, WALL_SIZE));
}

find.addEventListener("input", search);
wall.addEventListener("click", (event) => {
  const button = event.target.closest("button");
  if (!button) return;
  scrollTo({ top: 0, behavior: "instant" });
  insert(button.textContent);
});
$("surprise").addEventListener("click", () => {
  const [a, b, c] = shuffled(singles.length ? singles : ["banana", "noodle", "kerfuffle"]);
  insert(pick(SURPRISES)(a, b, c));
});

fetch("words.json").then((response) => response.json()).then((list) => {
  words = list;
  const known = new Set(list);
  roots = list.filter((word) => isRoot(word, known));
  singles = roots.filter((word) => !word.includes(" "));
  sampler = shuffled(roots).slice(0, WALL_SIZE);
  search();
});

/* Holding a key down */

const loud = $("loud");
const hold = $("hold");
const SHOUTS = ["no", "so", "why", "yes", "brr", "ah"];
let shout = "no";
let held = 0;

const fits = () => loud.scrollWidth <= loud.clientWidth;
function grow() {
  loud.textContent += shout.at(-1);
  if (fits()) return true;
  loud.textContent = loud.textContent.slice(0, -1);
  return false;
}
function press() {
  if (held) return;
  shout = SHOUTS[(SHOUTS.indexOf(shout) + 1) % SHOUTS.length];
  loud.textContent = shout;
  hold.classList.add("down");
  held = setInterval(grow, 90);
}
function release() {
  clearInterval(held);
  held = 0;
  hold.classList.remove("down");
}
hold.addEventListener("pointerdown", press);
for (const event of ["pointerup", "pointercancel", "pointerleave", "blur"]) hold.addEventListener(event, release);
hold.addEventListener("contextmenu", (event) => event.preventDefault());
hold.addEventListener("keydown", (event) => {
  if (event.key !== " " && event.key !== "Enter") return;
  event.preventDefault();
  press();
});
hold.addEventListener("keyup", release);

function fill() {
  loud.textContent = shout;
  while (grow());
}
document.fonts.ready.then(fill);
addEventListener("resize", fill);
