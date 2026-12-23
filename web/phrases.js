// Text handling with no DOM: turning input into phrases, and finding phrases in a draft.

export const MAX_PHRASES = 500;

/** The spelling the engine reports back, so list rows and build results share a key. */
export function normalize(phrase) {
  return phrase.replace(/\s+/g, " ").trim().toLowerCase().replaceAll("\u2019", "'");
}

/** Split pasted text on new lines and commas, dropping list markers and wrapping quotes. */
export function parsePhrases(text) {
  return text
    .split(/[\n,]+/)
    .map((line) =>
      line
        .trim()
        .replace(/^(?:[-*•]|\d+[.)])\s+/, "")
        .replace(/^["“](.+)["”]$/, "$1"),
    )
    .map(normalize)
    .filter(Boolean);
}

/** Dedupe and cap. `dropped` counts phrases beyond the limit. */
export function tidy(phrases) {
  const unique = [...new Set(phrases.map(normalize).filter(Boolean))];
  return { phrases: unique.slice(0, MAX_PHRASES), dropped: Math.max(0, unique.length - MAX_PHRASES) };
}

const WORD = "[\\p{L}\\p{N}]";
const isWord = (char) => new RegExp(WORD, "u").test(char);
const escape = (text) => text.replace(/[\\^$.*+?()[\]{}|/]/g, "\\$&").replaceAll("'", "['\u2019]");

/** Build a counter that follows the font's rules: whole words, any case, longest phrase first. */
export function createMatcher(phrases) {
  if (!phrases.length) return () => new Map();
  const patterns = [...phrases]
    .sort((a, b) => b.length - a.length)
    .map((phrase) => {
      const chars = [...phrase];
      const before = isWord(chars[0]) ? `(?<!${WORD})` : "";
      const after = isWord(chars.at(-1)) ? `(?!${WORD})` : "";
      return before + escape(phrase) + after;
    });
  const pattern = new RegExp(patterns.join("|"), "giu");
  return (text) => {
    const counts = new Map();
    for (const [match] of text.matchAll(pattern)) {
      const phrase = normalize(match);
      counts.set(phrase, (counts.get(phrase) ?? 0) + 1);
    }
    return counts;
  };
}

/** Read a saved list. Accepts this page's format or a bare array of strings. */
export function readListFile(text) {
  let data;
  try {
    data = JSON.parse(text);
  } catch {
    throw new Error("That file is not valid JSON.");
  }
  const phrases = Array.isArray(data) ? data : data?.phrases;
  if (!Array.isArray(phrases) || !phrases.every((phrase) => typeof phrase === "string")) {
    throw new Error("That file has no list of phrases in it.");
  }
  return {
    phrases,
    name: typeof data.name === "string" ? data.name : undefined,
    color: /^#[0-9a-f]{6}$/i.test(data.color) ? data.color.toLowerCase() : undefined,
  };
}
