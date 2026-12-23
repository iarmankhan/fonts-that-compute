// Counts the secrets a visitor finds. The font draws every typed one; this only notices the words. Spoilers below.

const CODE = "upupdowndownleftrightleftrightba";
const CODE_KEYS = "arrowup arrowup arrowdown arrowdown arrowleft arrowright arrowleft arrowright b a";
const SAVED = "comic-words-secrets";
const PEELS = 7;
const REGARDS = ["Warm", "Toasty", "Sizzling", "Boiling", "Molten"];

// A whole word, the way the font sees one: no letter or digit on either side.
const whole = (words) => new RegExp(`(?<![\\p{L}\\p{N}])(?:${words})(?![\\p{L}\\p{N}])`, "iu");

// clue: shown with the picture while locked. tip: what bribe() gives. toss: what flies out instead of the typed word.
// art: the picture, drawn on a 48 by 48 grid.
const SECRETS = [
  { id: "tiny", match: whole("tiny|smol|teeny|whisper"), clue: "A word for something very small.", tip: "Four letters, rhymes with shiny.",
    art: `<circle cx="24" cy="24" r="1.6" fill="currentColor" stroke="none"/>` },
  { id: "huge", match: whole("huge|chonky?|absolute unit"), clue: "A word for something very big.", tip: "Starts like hug.",
    art: `<circle cx="24" cy="24" r="22" fill="currentColor" stroke="none"/>` },
  { id: "flip", match: whole("australia|upside down|flip"), clue: "A country on the other side of the world.", tip: "Kangaroos live there.",
    art: `<circle cx="24" cy="24" r="20"/><path d="M4 24h40M24 4c-11 11-11 29 0 40M24 4c11 11 11 29 0 40"/><circle cx="35" cy="34" r="6" fill="currentColor"/>` },
  { id: "mirror", match: whole("backwards|mirror|reverse uno"), clue: "An UNO card.", tip: "It changes who goes next.",
    art: `<rect x="10" y="3" width="28" height="42" rx="5"/><path d="M17 27V17h12m-5-5 5 5-5 5M31 21v10H19m5-5-5 5 5 5"/>` },
  { id: "wave", match: whole("wave|wavy|wobble|wiggly|(?<!boil the )ocean"), clue: "Something the sea does.", tip: "Surfers wait for one.",
    art: `<path d="M2 16q5.5-9 11 0t11 0 11 0 11 0M2 27q5.5-9 11 0t11 0 11 0 11 0M2 38q5.5-9 11 0t11 0 11 0 11 0"/>` },
  { id: "rainbow", match: whole("rainbow|party|disco|yay|arman"), clue: "It comes out after the rain.", tip: "Seven letters, starts with rain.",
    art: `<path d="M3 36a21 21 0 0 1 42 0M10 36a14 14 0 0 1 28 0M17 36a7 7 0 0 1 14 0"/>` },
  { id: "heart", match: /<3/, clue: "Two keys that make a heart.", tip: "Less than, then a number.",
    art: `<path d="M24 42C10 31 4 24 4 16a10 10 0 0 1 20-2 10 10 0 0 1 20 2c0 8-6 15-20 26Z"/>` },
  { id: "sans", match: /comic sans/i, clue: "The font this one gets compared to.", tip: "Two words. The first is Comic.", few: true,
    art: `<circle cx="24" cy="24" r="21"/><path d="M9 39 39 9"/><path d="M13 32l6-17 6 17m-10-5h8M36 23v9m0-4.500a4.500 4.500 0 1 0-9 0 4.500 4.500 0 0 0 9 0"/>` },
  { id: "fine", match: /this is fine/i, clue: "What the dog says in the burning room.", tip: "Three words, ends with fine.", few: true,
    art: `<path d="M24 4c2 9 13 14 13 26a13 13 0 0 1-26 0c0-6 3-9 5-13 2 3 3 5 5 6 2-6 1-12 3-19ZM24 43c-4 0-6-3-6-6 0-4 4-6 6-10 2 4 6 6 6 10 0 3-2 6-6 6Z"/>` },
  { id: "code", match: whole(CODE), clue: "An old video game cheat code. Press it on your keyboard.", tip: "Up, up, down, down.", toss: "party",
    art: `<path d="M17 4h14v13h13v14H31v13H17V31H4V17h13ZM24 9v4m0 22v4M9 24h4m22 0h4"/>` },
  { id: "banana", clue: "Click it. It's at the top of the page.", tip: "Click the banana seven times.",
    art: `<path d="M34 4l5 1c0 5 3 9 3 16 0 13-12 23-25 23-7 0-12-2-12-5s4-3 9-4c12-3 20-12 20-31ZM12 38c14-1 25-9 27-22"/>` },
  { id: "regards", clue: "Click it. It's at the bottom of the page.", tip: "Click Warm regards a few times.",
    art: `<path d="M19 29V9a5 5 0 0 1 10 0v20a9 9 0 1 1-10 0ZM35 9h6m-6 7h6m-6 7h6"/><circle cx="24" cy="36" r="4" fill="currentColor"/><path d="M24 36V18"/>` },
];
const secretById = new Map(SECRETS.map((secret) => [secret.id, secret]));

/* What has been found: secret id -> the words that did it */

function load() {
  try {
    const saved = Object.entries(JSON.parse(localStorage.getItem(SAVED)) ?? {});
    return new Map(saved.filter(([id, word]) => secretById.has(id) && typeof word === "string"));
  } catch {
    return new Map();
  }
}
let found = load();
function save() {
  try {
    localStorage.setItem(SAVED, JSON.stringify(Object.fromEntries(found)));
  } catch {
    // Private windows can refuse storage. The count then lasts for the visit.
  }
}
const complete = () => found.size === SECRETS.length;

/* The pictures and the counter */

const REST = "12 secrets. Each picture is a clue.";
const list = $("list");
const reset = $("reset");
const clueLine = $("clue");
const tiles = new Map(SECRETS.map(({ id, clue }) => {
  const item = document.createElement("li");
  const tile = document.createElement("button");
  tile.type = "button";
  const say = () => { clueLine.textContent = clue; };
  tile.addEventListener("pointerenter", say);
  tile.addEventListener("focus", say);
  tile.addEventListener("click", say);
  item.append(tile);
  list.append(item);
  return [id, tile];
}));
list.addEventListener("pointerleave", () => { clueLine.textContent = REST; });

function render() {
  for (const { id, clue, art, few } of SECRETS) {
    const tile = tiles.get(id);
    const word = found.get(id);
    tile.classList.toggle("found", word !== undefined);
    if (word === undefined) {
      tile.innerHTML = `<svg viewBox="0 0 48 48" aria-hidden="true">${art}</svg>`;
      tile.setAttribute("aria-label", `Locked. ${clue}`);
      delete tile.dataset.bg;
      continue;
    }
    tile.setAttribute("aria-label", `Found: ${word}`);
    tile.dataset.bg = lastFunny(word)?.color ?? 0;
    if (few || id === "code") { // too long to read at this size, so the picture stays
      tile.innerHTML = `<svg viewBox="0 0 48 48" aria-hidden="true">${art}</svg>`;
      continue;
    }
    const label = document.createElement("span");
    label.textContent = word;
    tile.replaceChildren(label);
    fitLabel(label, tile, 0.84, 0.42);
  }
  const tally = $("tally");
  tally.hidden = found.size === 0;
  tally.textContent = complete() ? "Certificate" : `${found.size}/${SECRETS.length}`;
  tally.setAttribute("aria-label", complete() ? "All secrets found. See your certificate" : `${found.size} of ${SECRETS.length} secrets found`);
  tally.href = complete() ? "#award" : "#secrets";
  reset.hidden = found.size === 0;
  reset.textContent = "Reset";
  $("award").hidden = !complete();
  if (complete()) drawAward();
}
addEventListener("resize", render);

/* Celebrating */

const sky = $("sky");

// Words fly out of a point and drop. With reduced motion they fade in and out where they are.
function fling(text, x, y, count, from = "burst") {
  for (let i = 0; i < count; i++) {
    const piece = document.createElement("span");
    piece.textContent = text;
    sky.append(piece);
    const turn = Math.random() * 50 - 25;
    const at = (dx, dy, angle) => `translate(${x + dx}px, ${y + dy}px) translate(-50%, -50%) rotate(${angle}deg)`;
    let frames;
    let duration;
    if (calm.matches) {
      const place = at((Math.random() - 0.5) * Math.min(innerWidth * 0.7, 520), (Math.random() - 0.5) * 220, 0);
      frames = [{ opacity: 0, transform: place }, { opacity: 1, transform: place, offset: 0.3 }, { opacity: 0, transform: place }];
      duration = 1600;
    } else if (from === "rain") {
      const drift = (Math.random() - 0.5) * innerWidth;
      frames = [{ transform: at(drift, -y - 60, turn) }, { transform: at(drift * 1.05, innerHeight - y + 80, turn * 4) }];
      duration = 1800 + Math.random() * 900;
    } else {
      const out = (Math.random() - 0.5) * Math.min(innerWidth, 760);
      const up = -Math.min(60 + Math.random() * 150, y * (0.3 + Math.random() * 0.6)); // stays on screen
      frames = [
        { transform: `${at(0, 0, 0)} scale(.3)`, easing: "cubic-bezier(.2,.7,.4,1)" },
        { transform: at(out * 0.5, up, turn), offset: 0.35, easing: "cubic-bezier(.5,0,.9,.6)" },
        { transform: at(out, innerHeight - y + 80, turn * 4) },
      ];
      duration = 1200 + Math.random() * 500;
    }
    const delay = from === "rain" ? Math.random() * 1400 : i * 18;
    piece.animate(frames, { duration, delay, fill: "both" }).finished.then(() => piece.remove(), () => piece.remove());
  }
}

function discover(id, word, x, y) {
  if (found.has(id)) return;
  found.set(id, word);
  save();
  render();
  const { toss = word, few } = secretById.get(id);
  fling(toss, x, y, few ? 4 : 10);
  $("tally").animate(calm.matches ? [] : [{ transform: "scale(1.5, .7)" }, { transform: "scale(.9, 1.2)" }, { transform: "none" }], 420);
  sound(complete() ? "finale" : "secret", { delay: 90 }); // just after the word itself pops
  if (!complete()) return;
  for (const [other, text] of found) if (!secretById.get(other).few) fling(secretById.get(other).toss ?? text, innerWidth / 2, innerHeight / 2, 4, "rain");
}

/* Noticing typed words */

const scan = () => new Map(SECRETS.flatMap(({ id, match }) => {
  const hit = match?.exec(pad.value);
  return hit ? [[id, hit]] : [];
}));
let present = new Map();
pad.addEventListener("input", () => {
  const before = present;
  present = scan();
  for (const [id, match] of present) {
    if (before.has(id)) continue;
    if (id === "code") cheat();
    if (!found.has(id)) discover(id, match[0].toLowerCase(), ...spot(match.index, match.index + match[0].length));
  }
});

/* Secrets on the page itself */

const cheat = () => document.documentElement.classList.toggle("cheat");
let keys = [];
addEventListener("keydown", (event) => {
  if (!event.key || event.key === "Shift" || event.repeat) return;
  keys = [...keys, event.key.toLowerCase()].slice(-10);
  if (keys.join(" ") !== CODE_KEYS) return;
  keys = [];
  cheat();
  discover("code", CODE, innerWidth / 2, innerHeight / 3);
});

const middle = (element) => {
  const box = element.getBoundingClientRect();
  return [box.left + box.width / 2, box.top + box.height / 2];
};

let peeled = 0;
$("peel").addEventListener("click", ({ currentTarget }) => {
  peeled++;
  sound("pop");
  fling("banana", ...middle(currentTarget), 1);
  if (peeled === PEELS) discover("banana", "banana", ...middle(currentTarget));
});

let heat = 0;
$("regards").addEventListener("click", ({ currentTarget }) => {
  heat = (heat + 1) % REGARDS.length;
  sound("pop", { rate: 1 + heat * 0.1 });
  currentTarget.textContent = `${REGARDS[heat]} regards,`;
  currentTarget.style.fontSize = `${1 + heat * 0.35}em`;
  if (heat === REGARDS.length - 1) discover("regards", "sizzling", ...middle(currentTarget));
});

/* Starting over */

let sure = false;
reset.addEventListener("click", () => {
  if (!sure) {
    sure = true;
    reset.textContent = `Reset all ${found.size}?`;
    return;
  }
  sure = false;
  found.clear();
  peeled = 0;
  save();
  render();
  document.documentElement.classList.remove("cheat");
  clueLine.textContent = REST;
});
reset.addEventListener("blur", () => {
  sure = false;
  reset.textContent = "Reset";
});
addEventListener("storage", (event) => {
  if (event.key !== SAVED) return;
  found = load();
  render();
});

/* The certificate */

const awardee = $("awardee");
const award = $("paper");

function drawAward() {
  const ink = award.getContext("2d");
  const { width, height } = award;
  const middleX = width / 2;
  const name = awardee.value.trim() || "You";
  const line = (text, y, size, color = "#17161d") => {
    ink.fillStyle = color;
    ink.font = `${size}px "Comic Words"`;
    const wide = ink.measureText(text).width;
    if (wide > width - 200) ink.font = `${(size * (width - 200)) / wide}px "Comic Words"`;
    ink.fillText(text, middleX, y);
  };
  ink.fillStyle = "#ffe23d";
  ink.fillRect(0, 0, width, height);
  ink.textAlign = "center";
  ink.textRendering = "optimizeLegibility"; // otherwise Chrome shapes word by word and phrases stay plain
  line("Comic Words", 130, 44);
  line(name, 560, 300);
  line(`found all ${SECRETS.length} secrets, yay`, 760, 84);
  line(new Date().toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" }), 1010, 44);
  award.setAttribute("aria-label", `Comic Words certificate for ${name}`);
}
awardee.addEventListener("input", () => {
  drawAward();
  sound(awardee.value.endsWith(" ") ? "space" : "key");
});
$("frame").addEventListener("click", () => {
  award.toBlob((image) => {
    const link = document.createElement("a");
    link.href = URL.createObjectURL(image);
    link.download = "comic-words-certificate.png";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 10000);
  });
});

/* For anyone reading the console */

window.bribe = () => {
  const locked = SECRETS.filter(({ id }) => !found.has(id));
  if (!locked.length) return "You already found them all.";
  const { tip } = pick(locked);
  return `Hint: ${tip}`;
};
console.log("Looking for the secrets? Type bribe() for a hint.");

render();
document.fonts.ready.then(render);
