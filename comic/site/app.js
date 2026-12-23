// This script types, picks text sizes and paints backgrounds. The comic lettering is all in the font.

const $ = (id) => document.getElementById(id);
const pick = (list) => list[Math.floor(Math.random() * list.length)];
const wait = (ms) => new Promise((done) => setTimeout(done, ms));
const calm = matchMedia("(prefers-reduced-motion: reduce)");
const hero = $("top");
const stage = $("stage");
const pad = $("pad");
const ghost = $("ghost");
const caret = $("caret");

function shuffled(list) {
  const copy = [...list];
  for (let i = copy.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [copy[i], copy[j]] = [copy[j], copy[i]];
  }
  return copy;
}

/* Which words the font changes, and to which of its six colours. Mirrors build.py, so backgrounds can match. */

// Words with their own effect. "mix" is every colour at once.
const EFFECTS = {
  4: "tiny smol teeny whisper",
  0: "huge chonk chonky absolute_unit",
  2: "australia upside_down flip",
  3: "backwards mirror reverse_uno",
  1: "wave wavy wobble wiggly ocean",
  mix: "rainbow party disco yay arman upupdowndownleftrightleftrightba",
};
const effectOf = new Map(Object.entries(EFFECTS).flatMap(([color, words]) => words.split(" ").map((word) => [word.replace("_", " "), color])));

// Enough to start with. The full list replaces it when it arrives.
let known = new Set(["banana", "burrito", "circle back"]);
let longest = 40;

function crc32(text) {
  let crc = -1;
  for (const byte of new TextEncoder().encode(text)) {
    crc ^= byte;
    for (let i = 0; i < 8; i++) crc = (crc >>> 1) ^ (crc & 1 ? 0xedb88320 : 0);
  }
  return (crc ^ -1) >>> 0;
}
const colorOf = (word) => effectOf.get(word) ?? crc32(word) % 6;

const inWord = (char) => char !== undefined && /[\p{L}\p{N}]/u.test(char);
const REPEATED = /([aeiouyshmrfz])\1\1+/g;
const SPECIAL = [[/<3/g, 0], [/comic sans|this is fine/g, 5], [REPEATED, "mix"]];

// Every changed stretch of the text: { start, end, color }.
function funny(raw) {
  const text = raw.toLowerCase().replaceAll("’", "'");
  const hits = [];
  for (let i = 0; i < text.length; i++) {
    if (!inWord(text[i]) || inWord(text[i - 1])) continue;
    for (let end = Math.min(text.length, i + longest); end > i; end--) {
      if (inWord(text[end])) continue;
      const word = text.slice(i, end);
      if (!known.has(word) && !effectOf.has(word)) continue;
      hits.push({ start: i, end, color: colorOf(word) });
      i = end - 1;
      break;
    }
  }
  for (const [pattern, color] of SPECIAL) {
    for (const match of text.matchAll(pattern)) hits.push({ start: match.index, end: match.index + match[0].length, color });
  }
  return hits.sort((a, b) => a.end - b.end);
}
const lastFunny = (text) => funny(text).at(-1);

/* Painting: a new background spreads out from a point */

function paint(host, color, x, y) {
  if (host.dataset.bg === String(color)) return;
  host.dataset.bg = color;
  const layer = document.createElement("div");
  layer.className = "paint";
  layer.dataset.bg = color;
  const paints = host.querySelector(".paints");
  paints.append(layer);
  const settle = () => {
    while (paints.firstChild !== layer && layer.isConnected) paints.firstChild.remove();
  };
  if (calm.matches) return settle();
  const reach = Math.hypot(host.clientWidth, host.clientHeight);
  layer.animate(
    [{ clipPath: `circle(0 at ${x}px ${y}px)` }, { clipPath: `circle(${reach}px at ${x}px ${y}px)` }],
    { duration: color === "" ? 260 : 620, easing: "cubic-bezier(.2,.7,.2,1)" },
  ).finished.then(settle, settle);
}

/* The big field: the text is always as large as fits */

const SMALLEST = 30;
const text = ghost.appendChild(document.createTextNode(""));

function rects(start, end) {
  const range = document.createRange();
  range.setStart(text, start);
  range.setEnd(text, end);
  return [...range.getClientRects()];
}

function fit(hits) {
  const width = stage.clientWidth;
  let height = stage.clientHeight;
  // A phone keyboard covers the bottom of the page, so use what is left above it.
  if (visualViewport && document.activeElement === pad) height = Math.min(height, visualViewport.height - stage.offsetTop - 12);
  // Empty still needs a sensible size, or the cursor grows to fill the screen.
  text.data = pad.value ? `${pad.value}\u200b` : pad.placeholder || "banana";
  const fits = (size) => {
    ghost.style.fontSize = `${size}px`;
    return ghost.scrollWidth <= ghost.clientWidth && ghost.offsetHeight + size * 0.35 <= height;
  };
  let low = SMALLEST;
  let high = Math.max(low, Math.min(width * 0.6, height));
  while (high - low > 1) {
    const middle = (low + high) / 2;
    if (fits(middle)) low = middle;
    else high = middle;
  }
  let size = Math.floor(low);
  // A phrase only changes when it stays on one line, so go smaller until none is broken.
  const phrases = hits.filter(({ start, end }) => /\s/.test(pad.value.slice(start, end)));
  const whole = (at) => {
    ghost.style.fontSize = `${at}px`;
    return phrases.every(({ start, end }) => {
      const tops = rects(start, end).map(({ bottom }) => bottom);
      return Math.max(...tops) - Math.min(...tops) < at * 0.5;
    });
  };
  if (phrases.length) {
    for (let at = size; at >= Math.max(SMALLEST, size * 0.3); at *= 0.95) {
      if (whole(at)) { size = Math.floor(at); break; }
    }
  }
  ghost.style.fontSize = `${size}px`;
  const tall = ghost.offsetHeight;
  const top = Math.max(0, (height - tall) / 2);
  ghost.style.top = `${top}px`;
  pad.style.fontSize = `${size}px`;
  pad.style.overflowWrap = size > SMALLEST ? "normal" : "break-word";
  // Room around the lines, because grown letters stick out of them.
  pad.style.top = `${top - size * 0.7}px`;
  pad.style.height = `${Math.min(tall, height - top) + size * 1.2}px`;
  pad.style.overflowY = tall > height ? "auto" : "hidden";
}

function spot(start, end) {
  const box = rects(start, Math.max(end, start + 1)).at(-1) ?? ghost.getBoundingClientRect();
  return [box.left + box.width / 2, Math.min(Math.max(box.top + box.height / 2, 60), innerHeight - 60)];
}

let drawn = []; // the funny stretches in the field right now

function draw() {
  const hits = funny(pad.value);
  drawn = hits.map(({ start, end }) => pad.value.slice(start, end).toLowerCase());
  fit(hits);
  const end = pad.value.length ? rects(pad.value.length - 1, pad.value.length).at(-1) : null;
  const home = stage.getBoundingClientRect();
  const size = parseFloat(pad.style.fontSize);
  const x = end ? end.right - home.left : 0;
  const y = end ? (end.top + end.bottom) / 2 - home.top : stage.clientHeight / 2;
  caret.style.cssText = `height: ${size}px; width: ${Math.max(2, size * 0.022)}px; transform: translate(${x}px, ${y - size / 2}px)`;
  const last = hits.at(-1);
  const point = last ? spot(last.start, last.end) : [home.left + x, home.top + y];
  const outer = hero.getBoundingClientRect();
  const before = hero.dataset.bg;
  paint(hero, last?.color ?? "", point[0] - outer.left, point[1] - outer.top);
  if (last && before !== hero.dataset.bg && !calm.matches) {
    pad.animate([{ transform: "scale(.97) rotate(-.6deg)" }, { transform: "scale(1.025) rotate(.5deg)" }, { transform: "none" }], { duration: 340, easing: "ease-out" });
  }
}

// Draws after a change to the text, and plays the one sound that fits it.
function drawAloud(by) {
  const before = drawn;
  draw();
  const at = (by === "visitor" ? pad.selectionStart : pad.value.length) - 1;
  const run = [...pad.value.toLowerCase().matchAll(REPEATED)].find(({ index, 0: letters }) => index <= at && at < index + letters.length);
  if (run) return soundStretch(run[0].length - 2, by);
  const old = [...before];
  const isNew = (word) => {
    const place = old.indexOf(word);
    if (place >= 0) old.splice(place, 1);
    return place < 0;
  };
  if (drawn.filter(isNew).length) return sound("pop", { by });
  // The demo's plain keys stay silent, because it types all day.
  if (by === "visitor") sound(/\s/.test(pad.value[at] ?? "") ? "space" : "key");
}

/* Typing on its own until someone takes over */

const WIDE = ["Monday meeting", "Let's circle back", "Had a burrito", "nooooooo", "Quarterly report", "It was a goblin", "Lunch at noon?", "bruh"];
const TALL = ["Lunch was a burrito", "See you on Monday", "Let's circle back", "nooooo", "Who let a goose in?", "bruh"];
let demo = null; // the running demo, or null once a visitor is typing
let heroSeen = true;
new IntersectionObserver(([entry]) => { heroSeen = entry.isIntersecting; }).observe(hero);

// Swaps the hero between the demo and the visitor.
function setDemo(on) {
  hero.classList.toggle("demo", on);
  caret.hidden = !on || calm.matches;
  $("replay").hidden = on;
  $("clear").textContent = on ? "Try it" : "Clear";
  if (!on) pad.placeholder = "Type here";
}

async function play(first, from = 0) {
  const me = {};
  demo = me;
  setDemo(true);
  const lines = stage.clientWidth > stage.clientHeight ? WIDE : TALL;
  const type = async (line, from = 0) => {
    for (let i = from; i <= line.length; i++) {
      if (demo !== me) return;
      pad.value = line.slice(0, i);
      if (heroSeen) drawAloud("demo");
      else draw();
      await wait(line[i - 1] === " " ? 150 : 75 + Math.random() * 60);
    }
  };
  if (first) {
    pad.value = first.slice(0, from);
    pad.placeholder = "";
    draw();
    await wait(from ? 900 : 350);
    await type(first, from + 1);
    await wait(2200);
  }
  for (let turn = 0; demo === me; turn++) {
    const line = lines[turn % lines.length];
    while (demo === me && (!heroSeen || document.hidden)) await wait(300);
    if (demo !== me) return;
    pad.value = "";
    pad.placeholder = "";
    draw();
    await wait(350);
    await type(line);
    await wait(lastFunny(line) ? 2100 : 1000);
  }
}

function takeOver() {
  if (!hero.classList.contains("demo")) return;
  demo = null;
  setDemo(false);
  pad.value = "";
  draw();
}

function startDemo(from) {
  if (!calm.matches) return play("banana", from);
  setDemo(true); // stands still, and the first key still replaces it
  pad.value = "banana";
  draw();
}

function replay(event) {
  if (hero.classList.contains("demo")) return;
  demo = null;
  // The button is about to hide, so focus moves to the field. Not after a tap, which would open the phone's keyboard.
  if (event.type === "keydown" || event.detail === 0 || matchMedia("(pointer: fine)").matches) pad.focus({ preventScroll: true });
  else document.activeElement?.blur();
  startDemo(0);
}

// Types a word into the field for the visitor.
async function enter(word) {
  takeOver();
  scrollTo({ top: 0, behavior: calm.matches ? "instant" : "smooth" });
  const me = {};
  demo = me;
  for (let i = calm.matches ? word.length : 1; i <= word.length && demo === me; i++) {
    pad.value = word.slice(0, i);
    drawAloud("visitor");
    await wait(70);
  }
  if (demo === me) demo = null;
}

pad.addEventListener("pointerdown", takeOver);
pad.addEventListener("paste", takeOver);
pad.addEventListener("keydown", (event) => {
  if ((event.key.length === 1 && !event.ctrlKey && !event.metaKey) || event.key === "Backspace" || event.key === "Enter") takeOver();
});
// Typing with nothing selected goes into the field too.
addEventListener("keydown", (event) => {
  if (document.activeElement !== document.body || !heroSeen || event.ctrlKey || event.metaKey || event.altKey || !/^\S$/u.test(event.key)) return;
  takeOver();
  pad.focus({ preventScroll: true });
});
pad.addEventListener("beforeinput", () => {
  takeOver();
  demo = null;
});
pad.addEventListener("input", () => drawAloud("visitor"));
stage.addEventListener("click", () => {
  takeOver();
  pad.focus({ preventScroll: true });
});
$("clear").addEventListener("click", () => {
  takeOver();
  demo = null;
  pad.value = "";
  draw();
  pad.focus({ preventScroll: true });
});
$("replay").addEventListener("click", replay);
pad.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !event.isComposing) replay(event);
});
addEventListener("resize", draw);
visualViewport?.addEventListener("resize", draw);

/* A word that stretches to the pointer */

const stretch = $("stretch");
const loud = $("loud");
const SHOUTS = ["no", "so", "why", "yes", "ah"];
let shout = 0;
let widths = []; // widths[n]: how wide the word is with n extra letters
let steering = false;
let stretchSeen = false;

function measure() {
  const word = SHOUTS[shout];
  const room = stretch.clientWidth - 2 * parseFloat(getComputedStyle(stretch).paddingLeft);
  widths = [];
  for (let n = 0; n < 60; n++) {
    loud.textContent = word + word.at(-1).repeat(n);
    if (loud.offsetWidth > room) break;
    widths.push(loud.offsetWidth);
  }
}
const say = (extra) => { loud.textContent = SHOUTS[shout] + SHOUTS[shout].at(-1).repeat(Math.max(0, extra)); };

function steer(event) {
  steering = true;
  const x = event.clientX - loud.getBoundingClientRect().left;
  const before = loud.textContent;
  const extra = Math.max(0, widths.filter((width) => width <= x + 20).length - 1);
  say(extra);
  if (loud.textContent !== before) soundStretch(extra, "visitor");
}
stretch.addEventListener("pointerdown", steer);
stretch.addEventListener("pointermove", steer);
for (const event of ["pointerleave", "pointercancel"]) stretch.addEventListener(event, () => { steering = false; });
new IntersectionObserver(([entry]) => { stretchSeen = entry.isIntersecting; }, { threshold: 0.3 }).observe(stretch);

async function shoutOn() {
  measure();
  say(widths.length - 1);
  addEventListener("resize", () => { measure(); say(widths.length - 1); });
  if (calm.matches) return;
  for (;;) {
    while (steering || !stretchSeen || document.hidden) await wait(200);
    shout = (shout + 1) % SHOUTS.length;
    measure();
    for (let n = 0; n < widths.length && !steering; n++) {
      say(n);
      await wait(n === 0 ? 500 : 95);
    }
    if (!steering) await wait(1500);
  }
}

/* The wall: cells that keep typing new words */

const wall = $("wall");
const FUNNY = `banana burrito noodle pickle goblin walrus waffle yeet bruh yikes penguin llama wombat pudding dumpling nacho taco bagel
  potato turnip duck goose platypus otter wizard gremlin kazoo tuba bonk boop snoot honk oops zap boing kaboom spaghetti ravioli pretzel muffin
  crumpet flamingo octopus squid shrimp hiccup giggle bamboozle gizmo pants socks pajamas fluffy crunchy soggy wonky janky nugget meatball
  hedgehog narwhal sloth lol doughnut synergy roadmap standup bandwidth kerfuffle`.split(/\s+/);
const PLAIN = "Monday meeting report budget Tuesday invoice lunch notes email team agenda update calendar printer desk".split(" ");
const CELLS = 23;
const BIG = new Set([0, 7, 13]); // these cells are two by two
const PLAIN_EVERY = 5;

function fitLabel(label, cell, wide, tall) {
  label.style.fontSize = "100px";
  const size = Math.min((cell.clientWidth * wide * 100) / label.offsetWidth, cell.clientHeight * tall);
  label.style.fontSize = `${size}px`;
}

const cells = [];
let deck = [];
let dealt = 0;
function deal() {
  dealt++;
  const list = dealt % PLAIN_EVERY === 3 ? PLAIN : null;
  if (list) return pick(list.filter((word) => !cells.some((cell) => cell.word === word)));
  if (!deck.length) deck = shuffled(FUNNY.filter((word) => !cells.some((cell) => cell.word === word)));
  return deck.pop();
}

function finish(cell) {
  const { node, word } = cell;
  paint(node, lastFunny(word)?.color ?? "", node.clientWidth / 2, node.clientHeight / 2);
}

async function retype(cell) {
  if (cell.busy) return;
  cell.busy = true;
  const word = deal();
  cell.word = word;
  cell.label.textContent = "";
  paint(cell.node, "", cell.node.clientWidth / 2, cell.node.clientHeight / 2);
  cell.label.textContent = word;
  fitLabel(cell.label, cell.node, 0.8, 0.46);
  for (let i = 0; i <= word.length; i++) {
    cell.label.textContent = word.slice(0, i);
    if (i === word.length) finish(cell);
    await wait(90);
  }
  cell.node.setAttribute("aria-label", word);
  cell.busy = false;
}

function buildWall() {
  for (let i = 0; i < CELLS; i++) {
    const node = document.createElement("button");
    const label = document.createElement("span");
    const paints = document.createElement("div");
    paints.className = "paints";
    node.type = "button";
    node.className = BIG.has(i) ? "cell big" : "cell";
    node.append(paints, label);
    wall.append(node);
    const cell = { node, label, word: "", busy: false };
    cell.word = i === 0 ? "walrus" : deal();
    label.textContent = cell.word;
    node.setAttribute("aria-label", cell.word);
    node.addEventListener("click", () => enter(cell.word));
    cells.push(cell);
  }
  const count = document.createElement("p");
  count.className = "cell big count";
  count.innerHTML = "<span>3,443</span><span>words</span>";
  wall.append(count);
  const size = () => cells.forEach((cell) => fitLabel(cell.label, cell.node, 0.8, 0.46));
  size();
  addEventListener("resize", size);
  cells.forEach(finish);
  if (calm.matches) return;
  let seen = false;
  new IntersectionObserver(([entry]) => { seen = entry.isIntersecting; }).observe(wall);
  setInterval(() => {
    if (seen && !document.hidden) retype(pick(cells.filter(({ node }) => node.offsetParent && !node.matches(":hover, :focus-visible"))));
  }, 420);
}

/* The download link stretches to the edge */

const giant = $("giant");
const LONGEST = "Downloaaaaad";
function sizeGiant() {
  const now = giant.textContent;
  giant.style.fontSize = "100px";
  giant.textContent = LONGEST;
  const room = giant.parentElement.clientWidth - 2 * parseFloat(getComputedStyle(giant.parentElement).paddingLeft);
  giant.style.fontSize = `${(room / giant.offsetWidth) * 100}px`;
  giant.textContent = now;
}
let pulling = false;
async function pull(aloud) {
  if (pulling) return;
  pulling = true;
  for (let n = calm.matches ? 5 : 1; n <= 5; n++) {
    giant.textContent = `Downlo${"a".repeat(n)}d`;
    if (aloud) soundStretch(n, "visitor");
    await wait(130);
  }
  pulling = false;
}
giant.addEventListener("pointerenter", () => pull(true));
giant.addEventListener("focus", () => pull(true));
new IntersectionObserver(([entry]) => { if (entry.isIntersecting) pull(false); }, { threshold: 0.6 }).observe(giant);
addEventListener("resize", sizeGiant);

/* Start once the font is here, so everything is measured with it */

fetch("words.json").then((response) => response.json()).then((list) => {
  known = new Set(list);
  longest = Math.max(...list.map((word) => word.length), 40);
}).catch(() => {}).then(() => document.fonts.load('20px "Comic Words"')).then(() => {
  hero.classList.add("ready");
  buildWall();
  shoutOn();
  sizeGiant();
  if (pad.value === "banana") startDemo("banana".length - 1);
  else { // the browser restored what a visitor typed
    setDemo(false);
    draw();
  }
  if (matchMedia("(pointer: fine)").matches && !location.hash) pad.focus({ preventScroll: true });
});
