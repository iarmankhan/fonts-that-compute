"""Build the preset font and shape sentences with HarfBuzz to confirm what gets underlined."""

import io
import json
import pathlib
import sys
import time

import uharfbuzz as hb
from fontTools.ttLib import TTFont

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from voicefont import build_font

ROOT = pathlib.Path(__file__).parent.parent
preset = json.loads((ROOT / "presets/arman.json").read_text())
base = (ROOT / "web/fonts/inter-regular.ttf").read_bytes()

start = time.time()
data, report = build_font(base, preset["phrases"], preset["name"], preset["color"])
print(f"built {len(data) // 1024} KB in {time.time() - start:.1f}s, {len(report['phrases'])} phrases")
assert not report["skipped"], report["skipped"]
(ROOT / "ArmanVoice.ttf").write_bytes(data)


def shaper(blob):
    font = hb.Font(hb.Face(hb.Blob(blob)))

    def shape(text):
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(font, buf, {"calt": True, "kern": True})
        return [i.codepoint for i in buf.glyph_infos], sum(p.x_advance for p in buf.glyph_positions)

    return shape


voice, plain = shaper(data), shaper(base)
# The underlined twins are appended after the base font's glyphs.
FIRST_TWIN = TTFont(io.BytesIO(base))["maxp"].numGlyphs
# [brackets] mark what should be underlined.
CASES = [
    "This is [crucial] for us.",
    "[Crucial] and [ROBUST].",
    "[In today's world], nothing.",
    "In today\u2019s world".join("[]"),
    "[Let's explore] it [at the end of the day].",
    "a [game-changer] \u2014".replace("\u2014", "[\u2014]"),
    "We [leverage] it, [leveraging] more.",
    "[Dive in]. Then we dive into it.",
    "uncrucial crucially robustness",
    "[seamless][\u2014][seamlessly]",
    "[What do you think?] Tell me.",
    "[unlock] unlocked [unlock][\u2014]now",
    "AVATAR To. Ty, we ship.",
]
# One phrase starts with another: the shorter one still counts when the longer one does not fit.
nested, _ = build_font(base, ["dive", "dive in", "dive in now", "a-b", "a-b c", "in"])
NESTED_CASES = ["[dive] into", "[dive in] here", "[dive in] nowhere", "[dive in now]", "diver", "[a-b] cat", "skydive [in]"]


def run(shape, cases):
    failed = 0
    for case in cases:
        text, expected, on = "", [], False
        for char in case:
            if char in "[]":
                on = char == "["
            else:
                text += char
                expected.append(on)
        glyphs, width = shape(text)
        got = [g >= FIRST_TWIN for g in glyphs]
        same_width = width == plain(text)[1]
        if got != expected or not same_width:
            failed += 1
            shown = "".join(c if not u else c + "\u0332" for c, u in zip(text, got))
            print(f"FAIL {case!r} -> {shown!r} same_width={same_width}")
    return failed


failed = run(voice, CASES) + run(shaper(nested), NESTED_CASES)
total = len(CASES) + len(NESTED_CASES) + 1

# Chrome keeps old shaping as you type unless every glyph of an unfinished phrase is unsafe to break.
buf = hb.Buffer()
buf.add_str("leverag")
buf.guess_segment_properties()
hb.shape(hb.Font(hb.Face(hb.Blob(data))), buf)
if not all(i.flags & hb.GlyphFlags.UNSAFE_TO_BREAK for i in buf.glyph_infos[1:]):
    failed += 1
    print("FAIL an unfinished phrase would not be reshaped while typing")
print(f"{total - failed}/{total} passed")
sys.exit(1 if failed else 0)
