"""Build Comic Words: Inter, except that funny words turn into Comic Relief as you type.

Writes site/ComicWords.ttf and site/words.json, then checks them with HarfBuzz.
Needs fonttools and uharfbuzz.
"""

import io
import json
import pathlib
import random
import re
import sys
import time
import zlib

from fontTools.colorLib.builder import buildCOLR, buildCPAL
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import otTables as ot

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "engine"))
from voicefont import _rename, _shorter_match, normalize  # noqa: E402

COLORS = ["#e5484d", "#2563eb", "#12845a", "#d97706", "#8e4ec6", "#d6409f"]
LETTERS = "abcdefghijklmnopqrstuvwxyz"
STRETCHY = "aeiouyshmrfz"

# Easter eggs: words with their own effect. They are left out of words.json so the page does not spoil them.
EGGS = {
    "tiny": ["tiny", "smol", "teeny", "whisper"],
    "huge": ["huge", "chonk", "chonky", "absolute unit"],
    "flip": ["australia", "upside down", "flip"],
    "mirror": ["backwards", "mirror", "reverse uno"],
    "wave": ["wave", "wavy", "wobble", "wiggly", "ocean"],
    "rainbow": ["rainbow", "party", "disco", "yay", "arman", "upupdowndownleftrightleftrightba"],
}
# Typed phrases that are drawn as something else entirely. The text itself never changes.
SWAPS = {"comic sans": "we don't say that here", "this is fine": "this is not fine"}
EFFECT_OF = {word: effect for effect, words in EGGS.items() for word in words}
# effect -> (colour index, transform for a glyph of the given advance width)
SHAPES = {
    "tiny": (4, lambda w: ((0.55, 0, 0, 0.55, 0, 0), 0.55)),
    "huge": (0, lambda w: ((1.45, 0, 0, 1.45, 0, 0), 1.45)),
    "flip": (2, lambda w: ((-1, 0, 0, -1, w, 1100), 1)),
    "mirror": (3, lambda w: ((-1, 0, 0, 1, w, 0), 1)),
    "up": (1, lambda w: ((1, 0, 0, 1, 0, 230), 1)),
    "down": (2, lambda w: ((1, 0, 0, 1, 0, -170), 1)),
}


def mark_names(word, count):
    """The substitution lookup for each character of a matched word."""
    effect = EFFECT_OF.get(word)
    if effect == "rainbow":
        return [f"MARK{i % len(COLORS)}" for i in range(count)]
    if effect == "wave":
        return ["FXup" if i % 2 == 0 else "FXdown" for i in range(count)]
    if effect:
        return [f"FX{effect}"] * count
    return [f"MARK{zlib.crc32(word.encode()) % len(COLORS)}"] * count
SIZES = [1.18, 1.36, 1.54, 1.72, 1.9]
RULES_PER_SUBTABLE = 250  # words per subtable; keeps each under the 64 KB offset limit


def forms(word):
    """Plural and verb forms. A few come out as non-words, which nobody will type."""
    if len(word) < 3:
        return [word]
    stem = word[:-1] if word.endswith("e") else word
    if re.search(r"(s|x|z|ch|sh)$", word):
        plural = word + "es"
    elif re.search(r"[^aeiou]y$", word):
        plural = word[:-1] + "ies"
    else:
        plural = word + "s"
    doubled = word + word[-1] if re.fullmatch(r"[^aeiou]*[aeiou][bdglmnprt]", word) else stem
    return [word, plural, doubled + "ing", doubled + "ed"]


def word_list():
    words, group = [], None
    for line in (HERE / "words.txt").read_text().splitlines():
        if line.startswith("#") or not line.strip():
            continue
        if line.startswith("["):
            group = line.strip("[]")
        elif group == "office":
            words += [p.strip() for p in line.split("=") if p.strip()]
        else:
            tokens = line.split()
            exact = {t[1:] for t in tokens if t.startswith("=")}
            for token in tokens:
                word = token.lstrip("=")
                words += [word] if group == "slang" or word in exact else forms(word)
    return normalize(words + list(EFFECT_OF))


def outline(source, name, scale):
    record = DecomposingRecordingPen(source.getGlyphSet())
    source.getGlyphSet()[name].draw(record)
    pen = TTGlyphPen(None)
    record.replay(TransformPen(pen, (scale, 0, 0, scale, 0, 0)))
    return pen.glyph()


def word_subtables(font, words, variants, every, lookup_ids):
    """Chaining rules (format 2), a few subtables per first letter. A class is one character."""
    alphabet = sorted(set("".join(words)))
    number = {c: i + 1 for i, c in enumerate(alphabet)}
    input_classes = {g: number[c] for c in alphabet for g in variants(c)}
    order = font.getReverseGlyphMap()
    known = set(words)
    groups = {}
    for word in words:  # longest first, so the first matching rule is the right one
        groups.setdefault(word[0], []).append(word)

    def classdef(classes):
        table = ot.ClassDef()
        table.classDefs = classes
        return table

    def rule(word, before=0, after=0, marked=""):
        r = ot.ChainSubClassRule()
        r.Backtrack, r.BacktrackGlyphCount = [1] * before, before
        r.Input, r.InputGlyphCount = [number[c] for c in word[1:]], len(word)
        r.LookAhead, r.LookAheadGlyphCount = [1] * after, after
        r.SubstLookupRecord = []
        for index, name in enumerate(mark_names(marked, len(marked)) if marked else []):
            record = ot.SubstLookupRecord()
            record.SequenceIndex, record.LookupListIndex = index, lookup_ids[name]
            r.SubstLookupRecord.append(record)
        r.SubstCount = len(marked)
        return r

    subtables = []
    for first in sorted(groups):
        for start in range(0, len(groups[first]), RULES_PER_SUBTABLE):
            chunk = groups[first][start : start + RULES_PER_SUBTABLE]
            # In the middle of a word nothing matches.
            rules = [rule(first, before=1)]
            for word in chunk:
                shorter = _shorter_match(word, known)
                rules.append(rule(word, after=1, marked=shorter or ""))
                rules.append(rule(word, marked=word))
            class_set = ot.ChainSubClassSet()
            class_set.ChainSubClassRule, class_set.ChainSubClassRuleCount = rules, len(rules)
            sub = ot.ChainContextSubst()
            sub.Format = 2
            sub.Coverage = ot.Coverage()
            sub.Coverage.glyphs = sorted(variants(first), key=order.__getitem__)
            sub.BacktrackClassDef = classdef(dict.fromkeys(every, 1))
            sub.InputClassDef = classdef(input_classes)
            sub.LookAheadClassDef = classdef(dict.fromkeys(every, 1))
            sub.ChainSubClassSet = [None] * (len(alphabet) + 1)
            sub.ChainSubClassSet[number[first]] = class_set
            sub.ChainSubClassSetCount = len(sub.ChainSubClassSet)
            extension = ot.ExtensionSubst()
            extension.Format, extension.ExtensionLookupType, extension.ExtSubTable = 1, 6, sub
            subtables.append(extension)
    return subtables


def build(words):
    font = TTFont(HERE.parent / "web/fonts/inter-regular.ttf")
    comic = TTFont(HERE / "fonts/ComicRelief-Regular.ttf")
    cmap, comic_cmap = font.getBestCmap(), comic.getBestCmap()
    glyf, hmtx = font["glyf"], font["hmtx"]
    order = list(font.getGlyphOrder())
    layers = {}
    del font["GSUB"]

    def add(name, glyph, width):
        order.append(name)
        glyf[name] = glyph
        hmtx[name] = (width, 0)

    def tinted(name, base, color):
        pen = TTGlyphPen(dict.fromkeys(order))
        pen.addComponent(base, (1, 0, 0, 1, 0, 0))
        add(name, pen.glyph(), hmtx[base][0])
        layers[name] = [(base, color)]

    chars = set("".join(words)) | set("".join(SWAPS.values())) | set(LETTERS) | {c.upper() for c in LETTERS}
    chars |= {c.upper() for c in chars if c.upper() != c}
    if "'" in chars:
        chars.add("\u2019")
    chars = sorted(c for c in chars if ord(c) in cmap and ord(c) in comic_cmap)

    for c in chars:
        source = comic_cmap[ord(c)]
        add(f"cm.{cmap[ord(c)]}", outline(comic, source, 1), comic["hmtx"][source][0])
    for k in range(len(COLORS)):
        for c in chars:
            tinted(f"c{k}.{cmap[ord(c)]}", f"cm.{cmap[ord(c)]}", k)
    for c in STRETCHY + STRETCHY.upper():
        source = comic_cmap[ord(c)]
        for level, size in enumerate(SIZES):
            base = f"big{level}.{cmap[ord(c)]}"
            add(base + ".o", outline(comic, source, size), round(comic["hmtx"][source][0] * size))
            tinted(base, base + ".o", level % len(COLORS))

    letters = [c for c in chars if c.isalnum() or c in " '-"]
    for effect, (color, shape) in SHAPES.items():
        for c in letters:
            source = comic_cmap[ord(c)]
            width = comic["hmtx"][source][0]
            matrix, grow = shape(width)
            record = DecomposingRecordingPen(comic.getGlyphSet())
            comic.getGlyphSet()[source].draw(record)
            pen = TTGlyphPen(None)
            record.replay(TransformPen(pen, matrix))
            base = f"fx{effect}.{cmap[ord(c)]}"
            add(base + ".o", pen.glyph(), round(width * grow))
            tinted(base, base + ".o", color)

    # A heart for "<3", and whole replacement phrases drawn as one wide glyph each.
    pen = TTGlyphPen(None)
    pen.moveTo((700, 0))
    pen.qCurveTo((60, 560), (60, 980))
    pen.qCurveTo((60, 1460), (480, 1460))
    pen.qCurveTo((700, 1460), (700, 1180))
    pen.qCurveTo((700, 1460), (920, 1460))
    pen.qCurveTo((1340, 1460), (1340, 980))
    pen.qCurveTo((1340, 560), (700, 0))
    pen.closePath()
    add("egg.heart.o", pen.glyph(), 1400)
    tinted("egg.heart", "egg.heart.o", 0)
    for number, shown in enumerate(SWAPS.values()):
        pen, x = TTGlyphPen(dict.fromkeys(order)), 0
        for c in shown:
            name = f"cm.{cmap[ord(c)]}"
            pen.addComponent(name, (1, 0, 0, 1, x, 0))
            x += hmtx[name][0]
        add(f"egg.swap{number}.o", pen.glyph(), x)
        tinted(f"egg.swap{number}", f"egg.swap{number}.o", 5)

    font.setGlyphOrder(order)
    glyf.glyphOrder = order

    def cls(names):
        return "[" + " ".join(names) + "]"

    def variants(c):
        found = {c, c.upper()} | ({"\u2019"} if c == "'" else set())
        return sorted({cmap[ord(x)] for x in found if len(x) == 1 and ord(x) in cmap})

    # Every letter or digit, including the swapped ones, counts as part of a word.
    alnum = [cmap[ord(c)] for c in cmap_chars(cmap) if c.isalnum()]
    swapped = [f"c{k}.{cmap[ord(c)]}" for k in range(len(COLORS)) for c in chars if c.isalnum()]
    swapped += [f"fx{e}.{cmap[ord(c)]}" for e in SHAPES for c in chars if c.isalnum()]
    every = sorted(set(alnum) | set(swapped))

    code = ["languagesystem DFLT dflt;", "languagesystem latn dflt;", f"@word = {cls(every)};"]
    for k in range(len(COLORS)):
        code.append(f"lookup MARK{k} {{")
        code += [f"  sub {cmap[ord(c)]} by c{k}.{cmap[ord(c)]};" for c in chars]
        code.append(f"}} MARK{k};")
    letters = [c for c in chars if c.isalnum() or c in " '-"]
    for effect in SHAPES:
        code.append(f"lookup FX{effect} {{")
        code += [f"  sub {cmap[ord(c)]} by fx{effect}.{cmap[ord(c)]};" for c in letters]
        code.append(f"}} FX{effect};")
    # Matches nothing, but stops Chrome reusing stale shaping while you type.
    code.append(f"@any = {cls(sorted({*every, *(cmap[ord(c)] for c in chars)}))};")
    code.append("lookup RESHAPE { ignore sub @any' @any; } RESHAPE;")

    # A placeholder; its subtables are written by hand below, far more compactly than feaLib can.
    code.append(f"lookup WORDS useExtension {{ sub {cmap[ord('a')]}' lookup MARK0; }} WORDS;")

    # "soooo": the third repeat of a letter onwards grows.
    stretch = []
    for c in STRETCHY:
        low, high = cmap[ord(c)], cmap[ord(c.upper())]
        both = cls([low, high])
        for level in range(len(SIZES)):
            name = f"grow{level}{c}"
            code.append(f"lookup {name} {{ sub {low} by big{level}.{low}; sub {high} by big{level}.{high}; }} {name};")
        for level in range(len(SIZES) - 1, 0, -1):
            previous = cls([f"big{level - 1}.{low}", f"big{level - 1}.{high}"])
            stretch.append(f"  sub {previous} {both}' lookup grow{level}{c};")
        top = cls([f"big{len(SIZES) - 1}.{low}", f"big{len(SIZES) - 1}.{high}"])
        stretch.append(f"  sub {top} {both}' lookup grow{len(SIZES) - 1}{c};")
        stretch.append(f"  sub {both} {both} {both}' lookup grow0{c};")
    code += ["lookup STRETCH useExtension {", *stretch, "} STRETCH;"]
    code.append("lookup SWAP {")
    code.append(f"  sub {cmap[ord('<')]} {cmap[ord('3')]} by egg.heart;")
    for number, typed in enumerate(SWAPS):
        code.append(f"  sub {' '.join(cls(variants(c)) for c in typed)} by egg.swap{number};")
    code.append("} SWAP;")
    code.append("feature calt { lookup RESHAPE; lookup WORDS; lookup STRETCH; lookup SWAP; } calt;")
    addOpenTypeFeaturesFromString(font, "\n".join(code), tables=["GSUB"])
    # Lookups are numbered in the order they are defined above.
    names = [f"MARK{k}" for k in range(len(COLORS))] + [f"FX{e}" for e in SHAPES]
    lookup_ids = {name: i for i, name in enumerate(names)}
    placeholder = font["GSUB"].table.LookupList.Lookup[len(names) + 1]
    placeholder.SubTable = word_subtables(font, words, variants, every, lookup_ids)
    placeholder.SubTableCount = len(placeholder.SubTable)

    rgba = [tuple(int(h[i : i + 2], 16) / 255 for i in (1, 3, 5)) + (1.0,) for h in COLORS]
    font["CPAL"] = buildCPAL([rgba])
    font["COLR"] = buildCOLR(layers, version=0, glyphMap=font.getReverseGlyphMap())
    font["post"].formatType = 3.0
    license_text = "\n\n".join(
        (HERE / path).read_text() for path in ("../web/fonts/Inter-OFL.txt", "fonts/ComicRelief-OFL.txt")
    )
    _rename(font, "Comic Words", license_text)
    out = io.BytesIO()
    font.save(out)
    return out.getvalue()


def cmap_chars(cmap):
    return [chr(code) for code in cmap]


def check(data, words):
    import uharfbuzz as hb

    face = hb.Font(hb.Face(hb.Blob(data)))
    base = TTFont(HERE.parent / "web/fonts/inter-regular.ttf")
    first_new = base["maxp"].numGlyphs

    def comic(text):
        buffer = hb.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        hb.shape(face, buffer)
        return "".join("#" if i.codepoint >= first_new else "." for i in buffer.glyph_infos)

    failures = []

    def expect(text, marked):
        want = "".join("#" if m else "." for m in marked)
        if comic(text) != want:
            failures.append((text, comic(text), want))

    for word in words:
        for text in (word, word.upper(), f"so {word}, ok"):
            start = text.lower().find(word, 0)
            expect(text, [start <= i < start + len(word) for i in range(len(text))])
    for text in [
        "the meeting is at noon and we should talk about the quarterly report",
        "bananarama xbanana pickled2 lollol brothers capital scapegoat",
        "i would like to see a good book about the history of the town",
    ]:
        expect(text, [False] * len(text))
    for text, spec in [
        ("The banana is here", "....######........"),
        ("sooooo good", "...###....."),
        ("noooo", "...##"),
    ]:
        expect(text, [c == "#" for c in spec])
    order = TTFont(io.BytesIO(data)).getGlyphOrder()
    total = len(TTFont(io.BytesIO(data)).getGlyphOrder())

    def glyph_count(text):
        buffer = hb.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        hb.shape(face, buffer)
        return len(buffer.glyph_infos)

    for text, count in [("<3", 1), ("comic sans", 1), ("Comic Sans", 1), ("this is fine", 1), ("comics", 6)]:
        if glyph_count(text) != count:
            failures.append((text, glyph_count(text), count))
    started = time.time()
    line = " ".join(random.Random(1).choices(["the", "banana", "report", "yeet", "circle back", "and"], k=200))
    comic(line)
    print(f"shaped {len(line)} characters in {1000 * (time.time() - started):.0f} ms")
    print(f"{len(failures)} failures out of {3 * len(words) + 6}")
    for failure in failures[:12]:
        print("  ", failure)
    return not failures


if __name__ == "__main__":
    words = word_list()
    started = time.time()
    data = build(words)
    print(f"{len(words)} words and phrases, {len(data) // 1024} KB, built in {time.time() - started:.0f}s")
    (HERE / "site").mkdir(exist_ok=True)
    (HERE / "site/ComicWords.ttf").write_bytes(data)
    (HERE / "site/words.json").write_text(json.dumps([w for w in words if w not in EFFECT_OF]))
    web = TTFont(io.BytesIO(data))
    web.flavor = "woff2"
    web.save(HERE / "site/ComicWords.woff2")
    sys.exit(0 if check(data, words) else 1)
