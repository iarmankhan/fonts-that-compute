// Counts the secrets a visitor finds. The font draws every typed one; this only notices the words. Spoilers below.

const CODE = "upupdowndownleftrightleftrightba";
const CODE_KEYS = "arrowup arrowup arrowdown arrowdown arrowleft arrowright arrowleft arrowright b a";
const SAVED = "comic-words-secrets";
const PEELS = 7;
const REGARDS = ["Warm", "Toasty", "Sizzling", "Boiling", "Molten"];

// A whole word, the way the font sees one: no letter or digit on either side.
const whole = (words) => new RegExp(`(?<![\\p{L}\\p{N}])(?:${words})(?![\\p{L}\\p{N}])`, "iu");

// clue: shown while locked. tip: what bribe() buys. note: shown once found. toss: what flies out instead of the typed word.
const SECRETS = [
  { id: "tiny", match: whole("tiny|smol|teeny|whisper"), clue: "Some words only ever mutter.", tip: "Four letters. Rhymes with shiny.", note: "Speaks up for nobody." },
  { id: "huge", match: whole("huge|chonky?|absolute unit"), clue: "Say something that needs its own postcode.", tip: "Say hug, then keep going.", note: "Takes up two seats on the bus." },
  { id: "flip", match: whole("australia|upside down|flip"), clue: "Write to somewhere it is already tomorrow.", tip: "Kangaroos. That is all.", note: "All the blood is rushing to its dots." },
  { id: "mirror", match: whole("backwards|mirror|reverse uno"), clue: "Play the card that ends friendships.", tip: "Read this from right to left.", note: "Closer than it appears." },
  { id: "wave", match: whole("wave|wavy|wobble|wiggly|(?<!boil the )ocean"), clue: "Go to the beach, or carry a very full soup.", tip: "Surfers sit around waiting for one.", note: "Please hold the handrail." },
  { id: "rainbow", match: whole("rainbow|party|disco|yay|arman"), clue: "Somebody has to announce the cake.", tip: "It turns up after rain, or after work on Friday.", note: "The whole stationery cupboard at once." },
  { id: "heart", match: /<3/, clue: "Two keys, one hug.", tip: "Less than, then a number.", note: "Less than three, more than enough." },
  { id: "sans", match: /comic sans/i, clue: "Name the relative nobody invites.", tip: "It is the font you were thinking of all along.", note: "HR has been informed.", few: true },
  { id: "fine", match: /this is fine/i, clue: "A dog, a hat, a coffee, some flames.", tip: "Say what the dog said.", note: "Somebody finally said it.", few: true },
  { id: "code", match: whole(CODE), clue: "Thirty spare lives since 1986. Arrow keys work. So does spelling it out.", tip: "Up, up, down, down. You know the rest.", note: "Do it again to put the paper back.", toss: "party" },
  { id: "banana", clue: "The fruit in the headline bruises easily.", tip: "Keep poking the headline.", note: "Bruised beyond repair." },
  { id: "regards", clue: "The goodbye at the bottom could be warmer.", tip: "Keep poking the goodbye.", note: "Handle this email with oven gloves." },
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

/* The list and the counter */

const list = $("list");
const reset = $("reset");
const cards = new Map(SECRETS.map((secret) => {
  const card = document.createElement("li");
  const word = document.createElement("p");
  const note = document.createElement("p");
  word.className = "secret";
  note.className = "small";
  card.append(word, note);
  list.append(card);
  return [secret.id, { card, word, note }];
}));

function render() {
  for (const { id, clue, note } of SECRETS) {
    const card = cards.get(id);
    const word = found.get(id);
    card.card.classList.toggle("found", word !== undefined);
    card.word.classList.toggle("long", word === CODE);
    card.word.textContent = word ?? "Locked";
    card.note.textContent = word === undefined ? clue : note;
  }
  $("count").textContent = `${found.size}/${SECRETS.length}`;
  reset.hidden = found.size === 0;
  reset.textContent = "Forget everything";
  $("award").hidden = !complete();
  if (complete()) drawAward();
}

/* Celebrating */

const sky = $("sky");
const toast = $("toast");
let toastTimer = 0;
$("toast-link").addEventListener("click", () => toast.classList.remove("on"));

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

function announce(word, message) {
  $("toast-word").textContent = word;
  $("toast-word").classList.toggle("long", word === CODE);
  $("toast-note").textContent = message;
  $("toast-link").hidden = !complete();
  // Stays in sight when a phone keyboard has pushed the page up.
  toast.style.top = `${visualViewport?.offsetTop ?? 0}px`;
  toast.classList.add("on");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove("on"), complete() ? 9000 : 3000);
}

function discover(id, word, x, y) {
  if (found.has(id)) return;
  found.set(id, word);
  save();
  render();
  const { toss = word, few } = secretById.get(id);
  fling(toss, x, y, few ? 4 : 10);
  $("tally").animate(calm.matches ? [] : [{ transform: "scale(1.25, .8)" }, { transform: "scale(.94, 1.1)" }, { transform: "none" }], 420);
  if (!complete()) {
    announce(word, `Secret ${found.size} of ${SECRETS.length}`);
    return;
  }
  announce(word, `All ${SECRETS.length} found.`);
  for (const [other, text] of found) if (!secretById.get(other).few) fling(secretById.get(other).toss ?? text, innerWidth / 2, innerHeight / 2, 4, "rain");
}

/* Noticing typed words */

// Where the match sits on screen, measured on an invisible copy of the pad.
function spot(field, match) {
  const box = field.getBoundingClientRect();
  if (field !== pad) return [box.left + 40, box.top + box.height / 2];
  const copy = document.createElement("div");
  const mark = document.createElement("span");
  copy.className = "pad ghost";
  copy.style.width = `${box.width}px`;
  mark.textContent = match[0];
  copy.append(field.value.slice(0, match.index), mark, field.value.slice(match.index + match[0].length));
  document.body.append(copy);
  const outer = copy.getBoundingClientRect();
  const inner = mark.getBoundingClientRect();
  copy.remove();
  const y = box.top + inner.top - outer.top + inner.height / 2;
  return [box.left + inner.left - outer.left + inner.width / 2, Math.min(Math.max(y, 80), innerHeight - 80)];
}

function watch(field) {
  const scan = () => new Map(SECRETS.flatMap(({ id, match }) => {
    const hit = match?.exec(field.value);
    return hit ? [[id, hit]] : [];
  }));
  let present = scan();
  field.addEventListener("input", () => {
    const before = present;
    present = scan();
    for (const [id, match] of present) {
      if (before.has(id)) continue;
      if (id === "code") cheat();
      if (!found.has(id)) discover(id, match[0].toLowerCase(), ...spot(field, match));
      if (field === find) $("verdict").textContent = "That one is strictly off the books.";
    }
  });
}
watch(pad);
watch(find);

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
  fling("banana", ...middle(currentTarget), 1);
  if (peeled === PEELS) discover("banana", "banana", ...middle(currentTarget));
});

let heat = 0;
$("regards").addEventListener("click", ({ currentTarget }) => {
  heat = (heat + 1) % REGARDS.length;
  currentTarget.textContent = `${REGARDS[heat]} regards,`;
  currentTarget.style.fontSize = `${1 + heat * 0.2}em`;
  if (heat === REGARDS.length - 1) discover("regards", "sizzling", ...middle(currentTarget));
});

/* Starting over */

let sure = false;
reset.addEventListener("click", () => {
  if (!sure) {
    sure = true;
    reset.textContent = `Really forget all ${found.size}?`;
    return;
  }
  sure = false;
  found.clear();
  peeled = 0;
  save();
  render();
  document.documentElement.classList.remove("cheat");
  $("tally").focus({ preventScroll: true });
});
reset.addEventListener("blur", () => {
  sure = false;
  reset.textContent = "Forget everything";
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
  const name = awardee.value.trim() || "A Very Serious Person";
  const line = (text, y, size, color = "#17161d") => {
    ink.fillStyle = color;
    ink.font = `${size}px "Comic Words"`;
    const wide = ink.measureText(text).width;
    if (wide > width - 280) ink.font = `${(size * (width - 280)) / wide}px "Comic Words"`;
    ink.fillText(text, middleX, y);
  };
  ink.fillStyle = "#ffffff";
  ink.fillRect(0, 0, width, height);
  ink.strokeStyle = "#17161d";
  ink.lineWidth = 5;
  ink.strokeRect(12, 12, width - 24, height - 24);
  ink.lineWidth = 2;
  ink.strokeRect(28, 28, width - 56, height - 56);
  ink.textAlign = "center";
  ink.textRendering = "optimizeLegibility"; // otherwise Chrome shapes word by word and phrases stay plain
  line("Certificate of Tomfoolery", 270, 112);
  line("This is to certify that", 400, 40, "#5d5b69");
  line(name, 550, 124);
  ink.fillStyle = "#d5dfef";
  ink.fillRect(240, 598, width - 480, 3);
  line(`found all ${SECRETS.length} secrets in Comic Words and is excused`, 690, 40, "#5d5b69");
  line("from serious correspondence until further notice.", 750, 40, "#5d5b69");
  line("Warm regards,", 900, 52);
  line(`Comic Words, ${new Date().toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" })}`, 970, 36, "#5d5b69");
  award.setAttribute("aria-label", `Certificate of Tomfoolery, awarded to ${name}`);
}
awardee.addEventListener("input", drawAward);
$("frame").addEventListener("click", () => {
  award.toBlob((image) => {
    const link = document.createElement("a");
    link.href = URL.createObjectURL(image);
    link.download = "certificate-of-tomfoolery.png";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 10000);
  });
});

/* For anyone reading the console */

window.bribe = () => {
  const locked = SECRETS.filter(({ id }) => !found.has(id));
  if (!locked.length) return "Bribe declined. You already have the certificate.";
  const { tip } = pick(locked);
  return `The goose takes your money and whispers: "${tip}"`;
};
console.log(
  "%cPer my last console message%c\nThe secrets are not in here. The goose who guards them is, and it can be bought.\nTry bribe()",
  "font: 28px 'Comic Relief', 'Comic Sans MS', cursive; color: #e5484d",
  "font: 14px system-ui, sans-serif",
);

render();
document.fonts.ready.then(render);
