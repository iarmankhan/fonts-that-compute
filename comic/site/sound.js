// The sounds. Every one goes through sound(), and nothing is heard before a click or key press.
//
// To record cues, for a video for example, listen on window:
//   addEventListener("comic-sound", ({ detail }) => cues.push(detail));
// detail is { name, at, rate, gain, by, audible }. name is the file in sfx/ without .mp3, at is when it starts in
// performance.now() milliseconds, rate and gain are what the file is played with, by is "visitor" or "demo", and
// audible is false while muted or before the first click. Cues fire either way.

const VOLUME = 0.7; // the files are already quiet, and balanced against each other
const DEMO_GAIN = 0.3;
const MUTED = "comic-words-muted";
// takes: how many recordings to pick from. gap: the least milliseconds between two of a kind.
const KINDS = {
  key: { takes: 3, gap: 45 },
  space: { gap: 45 },
  pop: { takes: 4, gap: 70 },
  stretch: { gap: 45 },
  secret: { gap: 0 },
  finale: { gap: 0 },
};
const FILES = Object.entries(KINDS).flatMap(([kind, { takes }]) => (takes ? Array.from({ length: takes }, (_, i) => `${kind}${i + 1}`) : [kind]));

const soundButton = $("sound");
let muted = false;
try {
  muted = localStorage.getItem(MUTED) === "yes";
} catch {
  // Private windows can refuse storage. The choice then lasts for the visit.
}

const clips = new Map(); // file name -> decoded audio
let loading = false;
async function loadClips() {
  if (loading || !window.OfflineAudioContext) return;
  loading = true;
  // This kind of context can decode before the visitor has clicked anything.
  const decoder = new OfflineAudioContext(1, 1, 44100);
  await Promise.all(FILES.map(async (name) => {
    try {
      const response = await fetch(`sfx/${name}.mp3`);
      if (response.ok) clips.set(name, await decoder.decodeAudioData(await response.arrayBuffer()));
    } catch {
      // A missing or broken file is just a sound that doesn't play.
    }
  }));
}

let speaker = null; // { context, output } after the first click or key press
function wake() {
  if (muted || !window.AudioContext || navigator.userActivation?.hasBeenActive === false) return;
  if (!speaker) {
    const context = new AudioContext({ latencyHint: "interactive" });
    const output = context.createGain();
    output.gain.value = VOLUME;
    output.connect(context.destination);
    speaker = { context, output };
  }
  if (speaker.context.state !== "running") speaker.context.resume().catch(() => {});
}
// Not pointerdown: a finger going down doesn't count as a click yet, and browsers complain.
for (const event of ["keydown", "mousedown", "touchend", "click"]) addEventListener(event, wake, { capture: true, passive: true });

const lastAt = {}; // kind -> when it last played
const lastTake = {};
const voices = {}; // kind -> what is playing, so the next one replaces it

function sound(kind, { rate = 1, by = "visitor", delay = 0 } = {}) {
  const { takes, gap } = KINDS[kind];
  const at = performance.now() + delay;
  if (at - (lastAt[kind] ?? -Infinity) < gap) return;
  lastAt[kind] = at;
  let name = kind;
  if (takes) {
    const others = Array.from({ length: takes }, (_, i) => i + 1).filter((take) => take !== lastTake[kind]);
    lastTake[kind] = pick(others);
    name += lastTake[kind];
  }
  const gain = by === "demo" ? DEMO_GAIN : 1;
  const clip = clips.get(name);
  const audible = !muted && speaker !== null && clip !== undefined;
  if (audible) start(kind, clip, rate, gain, at);
  dispatchEvent(new CustomEvent("comic-sound", { detail: { name, at, rate, gain, by, audible } }));
}

async function start(kind, clip, rate, gain, at) {
  const { context, output } = speaker;
  if (context.state !== "running") {
    // The first press is still waking the speaker. Skip the sound if that takes too long.
    await context.resume().catch(() => {});
    if (muted || context.state !== "running" || performance.now() - at > 150) return;
  }
  const when = context.currentTime + Math.max(0, at - performance.now()) / 1000;
  const old = voices[kind];
  if (old) {
    old.level.gain.setTargetAtTime(0, when, 0.012);
    old.source.stop(when + 0.08);
  }
  const source = context.createBufferSource();
  const level = context.createGain();
  source.buffer = clip;
  source.playbackRate.value = rate;
  level.gain.value = gain;
  source.connect(level).connect(output);
  const voice = { source, level };
  voices[kind] = voice;
  source.onended = () => { if (voices[kind] === voice) delete voices[kind]; };
  source.start(when);
}

// One step up for each extra letter, and no higher than about an octave and a half.
const soundStretch = (extra, by) => sound("stretch", { rate: 2 ** (Math.min(extra, 24) / 16), by });

/* The switch in the top bar */

function setMuted(value) {
  muted = value;
  soundButton.setAttribute("aria-checked", String(!muted));
  soundButton.querySelector("span").textContent = muted ? "off" : "on";
  speaker?.output.gain.setTargetAtTime(muted ? 0 : VOLUME, speaker.context.currentTime, 0.01);
  if (!muted) loadClips();
}
soundButton.addEventListener("mousedown", (event) => event.preventDefault()); // keeps the cursor in the big field
soundButton.addEventListener("click", () => {
  setMuted(!muted);
  try {
    localStorage.setItem(MUTED, muted ? "yes" : "no");
  } catch {
    // As above.
  }
  wake();
  if (!muted) sound("pop");
});
addEventListener("storage", (event) => {
  if (event.key === MUTED) setMuted(event.newValue === "yes");
});
setMuted(muted);
