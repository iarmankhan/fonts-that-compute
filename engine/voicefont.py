"""Compile a "voice font": a TrueType font that underlines banned phrases as you type.

Runs unchanged under CPython and Pyodide. The only dependency is fontTools.
"""

import io
import re

from fontTools.colorLib.builder import buildCOLR, buildCPAL
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

# HarfBuzz refuses to match contexts longer than 64 glyphs.
MAX_PHRASE = 60
SUFFIX = ".vf"
# Subtables use 16-bit offsets, so a long list has to be spread over several.
PHRASES_PER_SUBTABLE = 40
APOSTROPHES = "'\u2019"


class VoiceFontError(ValueError):
    pass


def normalize(phrases):
    """Lowercase, straighten apostrophes, collapse spaces, dedupe. Longest first."""
    seen = set()
    for phrase in phrases:
        p = re.sub(r"\s+", " ", phrase).strip().lower().replace("\u2019", "'")
        if p:
            seen.add(p)
    return sorted(seen, key=lambda p: (-len(p), p))


def _variants(char, cmap):
    chars = {char, char.lower(), char.upper()}
    if char == "'":
        chars |= set(APOSTROPHES)
    return sorted({cmap[ord(c)] for c in chars if len(c) == 1 and ord(c) in cmap})


def _usable(phrase, cmap):
    if len(phrase) > MAX_PHRASE:
        return f"longer than {MAX_PHRASE} characters"
    missing = sorted({c for c in phrase if not _variants(c, cmap)})
    if missing:
        return "the base font has no glyph for " + " ".join(missing)
    return None


def _squiggle(width, upm):
    """A zigzag stroke under the baseline, spanning exactly one advance width."""
    amp, thick, base = upm * 0.035, upm * 0.045, -upm * 0.17
    half_waves = max(2, round(width / (upm * 0.11)))
    step = width / half_waves
    top = [(round(i * step), round(base + (amp if i % 2 else -amp))) for i in range(half_waves + 1)]
    bottom = [(x, round(y - thick)) for x, y in reversed(top)]
    pen = TTGlyphPen(None)
    pen.moveTo(top[0])
    for point in top[1:] + bottom:
        pen.lineTo(point)
    pen.closePath()
    return pen.glyph()


def _add_glyphs(font, names):
    """For each glyph, add an identical-width twin that carries the underline."""
    glyf, hmtx = font["glyf"], font["hmtx"]
    order = list(font.getGlyphOrder())
    upm = font["head"].unitsPerEm
    layers = {}
    for name in names:
        width, lsb = hmtx[name]
        line = f"squiggle{width}{SUFFIX}"
        if line not in glyf.glyphs:
            order.append(line)
            glyf[line] = _squiggle(width, upm)
            hmtx[line] = (width, 0)
        twin = name + SUFFIX
        pen = TTGlyphPen(dict.fromkeys(order))
        pen.addComponent(name, (1, 0, 0, 1, 0, 0))
        pen.addComponent(line, (1, 0, 0, 1, 0, 0))
        order.append(twin)
        glyf[twin] = pen.glyph()
        hmtx[twin] = (width, lsb)
        layers[twin] = [(name, 0xFFFF), (line, 0)]
    font.setGlyphOrder(order)
    glyf.glyphOrder = order
    return layers


def _copy_kerning(font, names):
    """Give the twins the same pair kerning as their originals, so text never reflows."""
    if "GPOS" not in font:
        return
    lookups = font["GPOS"].table.LookupList
    if not lookups:
        return
    index = font.getReverseGlyphMap()
    for lookup in lookups.Lookup:
        for sub in lookup.SubTable:
            kind = lookup.LookupType
            if kind == 9:
                kind, sub = sub.ExtensionLookupType, sub.ExtSubTable
            if kind != 2:
                continue
            covered = sub.Coverage.glyphs
            if sub.Format == 1:
                pairs = dict(zip(covered, sub.PairSet))
                for pair_set in pairs.values():
                    extra = []
                    for record in pair_set.PairValueRecord:
                        if record.SecondGlyph in names:
                            twin = type(record)()
                            twin.__dict__.update(record.__dict__)
                            twin.SecondGlyph = record.SecondGlyph + SUFFIX
                            extra.append(twin)
                    pair_set.PairValueRecord = sorted(
                        pair_set.PairValueRecord + extra, key=lambda r: index[r.SecondGlyph]
                    )
                    pair_set.PairValueCount = len(pair_set.PairValueRecord)
                for name in names:
                    if name in pairs:
                        pairs[name + SUFFIX] = pairs[name]
                sub.Coverage.glyphs = sorted(pairs, key=index.__getitem__)
                sub.PairSet = [pairs[g] for g in sub.Coverage.glyphs]
                sub.PairSetCount = len(sub.PairSet)
            else:
                for classes in (sub.ClassDef1.classDefs, sub.ClassDef2.classDefs):
                    for name in names:
                        if name in classes:
                            classes[name + SUFFIX] = classes[name]
                sub.Coverage.glyphs = sorted(
                    set(covered) | {n + SUFFIX for n in names if n in covered},
                    key=index.__getitem__,
                )


def _shorter_match(phrase, known):
    """The longest other phrase that `phrase` starts with, ending on a word boundary."""
    for end in range(len(phrase) - 1, 0, -1):
        if phrase[:end] in known and not (phrase[end - 1].isalnum() and phrase[end].isalnum()):
            return phrase[:end]
    return None


def _features(phrases, cmap, word_glyphs):
    def cls(glyphs):
        return "[" + " ".join(glyphs) + "]"

    used = sorted({g for p in phrases for c in p for g in _variants(c, cmap)})
    word = sorted(set(word_glyphs) | {g + SUFFIX for g in word_glyphs if g in used})
    lines = [
        "languagesystem DFLT dflt;",
        "languagesystem latn dflt;",
        f"@word = {cls(word)};",
        "lookup MARK {",
        *[f"  sub {g} by {g}{SUFFIX};" for g in used],
        "} MARK;",
        # Changes nothing, but tells the shaper that these glyphs depend on their neighbours.
        # Without it Chrome reuses old shaping while you type, and phrases stay unmarked.
        f"@any = {cls(sorted({*used, *word}))};",
        "lookup RESHAPE {",
        "  ignore sub @any' @any;",
        "} RESHAPE;",
        "lookup PHRASES useExtension {",
    ]
    known = set(phrases)
    for index, phrase in enumerate(phrases):
        if index and index % PHRASES_PER_SUBTABLE == 0:
            lines.append("  subtable;")
        slots = [cls(_variants(c, cmap)) for c in phrase]
        # A phrase only matches on word boundaries, where it starts or ends with a word character.
        # Only the first glyph is consumed, so a phrase inside the rejected text can still match.
        rejected = " ".join([slots[0] + "'", *slots[1:]])
        if phrase[0].isalnum():
            lines.append(f"  ignore sub @word {rejected};")
        if phrase[-1].isalnum():
            shorter = _shorter_match(phrase, known)
            if shorter:
                # "dive into" must still mark "dive" when "dive in" is also listed.
                head = " ".join(f"{s}' lookup MARK" for s in slots[: len(shorter)])
                lines.append(f"  sub {head} {' '.join(slots[len(shorter):])} @word;")
            else:
                lines.append(f"  ignore sub {rejected} @word;")
        lines.append("  sub " + " ".join(f"{s}' lookup MARK" for s in slots) + ";")
    lines += ["} PHRASES;", "feature calt { lookup RESHAPE; lookup PHRASES; } calt;"]
    return "\n".join(lines)


def _rename(font, family, license_text):
    postscript = re.sub(r"[^A-Za-z0-9]", "", family) or "VoiceFont"
    names = {1: family, 2: "Regular", 3: f"{postscript}-voicefont", 4: family, 6: postscript}
    if license_text:
        names[13] = license_text
    table = font["name"]
    table.names = [r for r in table.names if r.nameID not in (*names, 16, 17, 21, 22, 25)]
    for name_id, value in names.items():
        table.setName(value, name_id, 3, 1, 0x409)


def build_font(base_font, phrases, family="My Voice", color="#e5484d", license_text=""):
    """Return (ttf_bytes, report). `base_font` is the bytes of a static TrueType font.

    `license_text` is embedded in the font, for licences such as the OFL that must travel with it.
    """
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
        raise VoiceFontError("Color must look like #e5484d.")
    try:
        font = TTFont(io.BytesIO(base_font))
    except Exception as error:
        raise VoiceFontError("That file is not a font this tool can read.") from error
    if "glyf" not in font or "fvar" in font:
        raise VoiceFontError("Use a static TrueType (.ttf) font. OTF and variable fonts are not supported yet.")
    cmap = font.getBestCmap()

    accepted, skipped = [], []
    for phrase in normalize(phrases):
        reason = _usable(phrase, cmap)
        if reason:
            skipped.append({"phrase": phrase, "reason": reason})
        else:
            accepted.append(phrase)
    if not accepted:
        raise VoiceFontError("Add at least one phrase the base font can spell.")

    used = sorted({g for p in accepted for c in p for g in _variants(c, cmap)})
    word_glyphs = sorted({g for code, g in cmap.items() if chr(code).isalnum()})

    # The base font's substitutions would change glyphs before ours could match them.
    if "GSUB" in font:
        del font["GSUB"]
    layers = _add_glyphs(font, used)
    _copy_kerning(font, set(used))
    addOpenTypeFeaturesFromString(font, _features(accepted, cmap, word_glyphs), tables=["GSUB"])

    rgb = tuple(int(color[i : i + 2], 16) / 255 for i in (1, 3, 5))
    font["CPAL"] = buildCPAL([[(*rgb, 1.0)]])
    font["COLR"] = buildCOLR(layers, version=0, glyphMap=font.getReverseGlyphMap())
    font["post"].formatType = 3.0
    _rename(font, family.strip() or "My Voice", license_text)

    out = io.BytesIO()
    font.save(out)
    return out.getvalue(), {"phrases": accepted, "skipped": skipped}
