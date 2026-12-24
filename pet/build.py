"""Build Comma, a font with a pet in it. The pet sits after the last character and reacts to the line.

How it works, all in GSUB:
  1. Every character becomes itself plus an invisible marker saying what kind of character it is.
     Words the pet knows change the marker on their last letter (words.txt).
     "not" is a state machine of its own that swaps the next feeling for its opposite.
  2. That marker becomes five: kind, mood, belly, age, hat. Each of the last four is a small state
     machine that reads its own previous state and the current kind, left to right.
  3. After the last character only, mood + belly + age turn into a drawing, and the hat goes on top.
Two variation axes, LIFE (breathing) and BLNK (blinking), move the drawings. The letters do not vary.

Checks the font with HarfBuzz, then writes site/Comma.ttf and site/Comma.woff2.
Needs fonttools, brotli and uharfbuzz.
"""

import io
import pathlib
import sys
import time

from fontTools import subset
from fontTools.colorLib.builder import buildCOLR, buildCPAL
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables._f_v_a_r import Axis
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from fontTools.varLib.iup import iup_delta_optimize

HERE = pathlib.Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent / "engine")]
import creature  # noqa: E402
from palette import NAMES, PALETTES  # noqa: E402
from voicefont import _rename  # noqa: E402

FAMILY = "Comma"
SOURCE = HERE / "fonts/MPLUSRounded1c-ExtraBold.ttf"
LICENSE = HERE / "fonts/MPLUSRounded1c-OFL.txt"
MASTERS = [(0, 0), (1, 0), (0, 1)]  # default, breathed in, eyes shut
FOREGROUND = 0xFFFF  # COLR's "same colour as the text"

# How many letters it has eaten -> how old it is.
AGES = [(0, "egg"), (2, "crack"), (3, "baby"), (10, "kid"), (24, "grown"), (60, "elder")]
OLDEST = AGES[-1][0]
# Letters in the current word -> how round it is.
BELLIES = [(1, 0), (6, 1), (9, 2), (12, 3), (15, 4)]
FULLEST = BELLIES[-1][0]
# Kinds of character that are not letters, and the mood each one brings.
PUNCTUATION = {"dot": ".", "bang": "!\u00a1", "quest": "?\u00bf", "comma": ",;:", "dots": "\u2026"}
# These stay put when the sentence ends. Everything else reacts to the punctuation.
FEELINGS = {"sad", "happy", "excited", "proud", "shy", "surprised", "scared", "nervous", "bored", "confused", "angry"}
# What "not" does to a word. SILENT words do nothing without it.
OPPOSITE = {
    "sad": "happy", "happy": "sad", "excited": "bored", "proud": "sad", "shy": "proud", "surprised": "bored", "scared": "proud",
    "nervous": "cool", "bored": "excited", "confused": "cool", "angry": "bliss", "love": "sad", "bliss": "sad", "cool": "angry",
    "laugh": "bored", "sure": "confused", "fine": "sad",
}
SILENT = ("not", "filler", "sure", "fine")
HAT_MOOD = {"crown": "bliss", "party": "laugh", "flower": "bliss"}

KINDS = ["let", "cap", "space", *PUNCTUATION]


def reactions():
    out = {}
    for row in (HERE / "words.txt").read_text().splitlines():
        if row.strip() and not row.startswith("#"):
            name, words = row.split(":")
            for word in words.split():
                assert word not in out, word
                out[word] = name
    return out


def last_at_most(table, n):
    return [value for start, value in table if start <= n][-1]


# --- the four state machines: {state: what it shows}, and next(state or None, kind) -----------

def is_letter(kind):
    return kind in ("let", "cap") or kind[1:2] == "_"


class Not:
    """on: "not" was just said. maybe: inside the next word, which could be a filler or a feeling. flip: it was a feeling."""

    @staticmethod
    def next(now, kind):
        name = kind[2:] if kind[1:2] == "_" else None
        if name == "not":
            return "on"
        if now not in ("on", "maybe"):
            return "off"
        if name in OPPOSITE:
            return "flip"
        if name == "filler" or (now == "on" and kind == "space"):
            return "on"
        return "maybe" if is_letter(kind) else "off"


def settle(kind, turned):
    """The kind every later step sees, once "not" has had its say."""
    name = kind[2:] if kind[1:2] == "_" else None
    if turned == "flip":
        return f"w_{OPPOSITE[name]}"
    return {"w": "let", "c": "cap"}[kind[0]] if name in SILENT else kind


class Mood:
    states = {m: m for m in creature.MOODS} | {"cap": "chomp"}

    @staticmethod
    def next(now, kind):
        if kind.startswith("w_"):
            return HAT_MOOD.get(kind[2:], kind[2:])
        if now in FEELINGS and not is_letter(kind):
            return now
        if kind == "let":
            return "chew" if now in ("chomp", "cap") else "chomp"
        if kind == "cap":
            return {"cap": "loud", "loud": "loud2", "loud2": "loud"}.get(now, "cap")
        if kind == "space":
            return "smile" if now in (None, "chomp", "chew", "cap") else now
        if kind == "dot":
            return {"drowsy": "nap", "nap": "sleep", "sleep": "sleep"}.get(now, "drowsy")
        if kind == "bang":
            return "jump2" if now == "jump" else "jump"
        return {"quest": "curious", "comma": "blep", "dots": "sleep"}[kind]


class Belly:
    """l<n>_<shown> while eating a word, r_<shown> between words. A big belly takes a few letters to go down."""

    @staticmethod
    def next(now, kind):
        shown = int(now.split("_")[1]) if now else 0
        if not is_letter(kind):
            return f"r_{shown}"
        n = int(now[1:].split("_")[0]) + 1 if now and now[0] == "l" else 1
        n = min(n, FULLEST)
        return f"l{n}_{max(last_at_most(BELLIES, n), shown - 1 if n < BELLIES[1][0] else 0)}"


class Age:
    @staticmethod
    def next(now, kind):
        n = int(now or 0)
        if kind.startswith("w_"):  # a word it knows always hatches it
            return str(min(max(n + 1, 3), OLDEST))
        return str(min(n + 1, OLDEST) if is_letter(kind) else n)


class Hat:
    states = {h: h for h in ("none", *creature.HATS)}

    @staticmethod
    def next(now, kind):
        return kind[2:] if kind[2:] in creature.HATS else now or "none"


def reach(machine, kinds):
    """Every state a machine can get to, and its transition table."""
    table, todo = {}, [None]
    while todo:
        state = todo.pop()
        if state in table:
            continue
        table[state] = {kind: machine.next(state, kind) for kind in kinds}
        todo += table[state].values()
    return table


# --- outlines -------------------------------------------------------------------------------

def quads(contour, masters):
    """TrueType points for one contour, the same count in every master. Returns [(on curve, [xy per master])]."""
    out = []
    for i in range(len(contour)):
        segs = [m[i] for m in masters]
        a, b, c, d = segs[0]
        out.append((1, [s[0] for s in segs]))
        flat = all(abs((s[k][0] - s[0][0]) * (s[3][1] - s[0][1]) - (s[k][1] - s[0][1]) * (s[3][0] - s[0][0])) < 1 for s in segs for k in (1, 2))
        if flat:
            continue
        error = max(abs(d[k] - 3 * c[k] + 3 * b[k] - a[k]) for k in (0, 1)) * 0.048
        if error < 1.2:
            out.append((0, [tuple((3 * (s[1][k] + s[2][k]) - s[0][k] - s[3][k]) / 4 for k in (0, 1)) for s in segs]))
            continue
        halves = []
        for a, b, c, d in segs:
            mid = tuple((a[k] + 3 * b[k] + 3 * c[k] + d[k]) / 8 for k in (0, 1))
            first = tuple((a[k] + 3 * b[k]) / 4 for k in (0, 1))
            second = tuple((d[k] + 3 * c[k]) / 4 for k in (0, 1))
            halves.append((first, mid, second))
        out += [(on, [h[k] for h in halves]) for k, on in enumerate((0, 1, 0))]
    points = [p[0] for _, p in out]
    area = sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(points, points[1:] + points[:1]))
    return out if area < 0 else [out[0], *reversed(out[1:])]


class Shapes:
    """Adds glyphs, storing an outline once however many places it is used in."""

    def __init__(self, font):
        self.font, self.order = font, list(font.getGlyphOrder())
        self.glyf, self.hmtx = font["glyf"], font["hmtx"]
        self.variations, self.outlines, self.placed = {}, {}, {}

    def add(self, name, glyph, width):
        self.order.append(name)
        self.glyf.glyphs[name] = glyph
        self.hmtx[name] = (width, 0)

    def empty(self, name):
        self.add(name, TTGlyphPen(None).glyph(), 0)

    def vary(self, name, deltas, ends=None, points=None):
        found = []
        for axis, move in zip(("LIFE", "BLNK"), deltas):
            if any(d != (0, 0) for d in move):
                move = move + [(0, 0)] * 4  # phantom points
                if ends is not None:
                    move = iup_delta_optimize(move, points + [(0, 0)] * 4, ends, 0.6)
                found.append(TupleVariation({axis: (0, 1.0, 1.0)}, move))
        self.variations[name] = found

    def layer(self, masters):
        """masters: the same contours at each corner of the design space. Returns a glyph name."""
        contours = [quads(masters[0][i], [m[i] for m in masters]) for i in range(len(masters[0]))]
        flat = [point for contour in contours for point in contour]
        least = [tuple(min(p[1][m][k] for p in flat) for k in (0, 1)) for m in range(3)]
        corner = [tuple(map(round, xy)) for xy in least]
        local = [[(on, tuple((round(p[m][0] - least[m][0]), round(p[m][1] - least[m][1])) for m in range(3))) for on, p in c] for c in contours]
        shape = repr(local)
        if shape not in self.outlines:
            name = self.outlines[shape] = f"s{len(self.outlines)}"
            pen = TTGlyphPen(None)
            glyph = pen.glyph()
            from_points(glyph, local)
            self.add(name, glyph, 0)
            points = [p for c in local for _, p in c]
            ends = [sum(map(len, local[: i + 1])) - 1 for i in range(len(local))]
            self.vary(name, [[(p[m][0] - p[0][0], p[m][1] - p[0][1]) for p in points] for m in (1, 2)], ends, [p[0] for p in points])
        place = (self.outlines[shape], *corner)
        if place not in self.placed:
            name = self.placed[place] = f"p{len(self.placed)}"
            pen = TTGlyphPen({place[0]: None})
            pen.addComponent(place[0], (1, 0, 0, 1, *corner[0]))
            self.add(name, pen.glyph(), 0)
            self.vary(name, [[(corner[m][0] - corner[0][0], corner[m][1] - corner[0][1])] for m in (1, 2)])
        return self.placed[place]

    def picture(self, name, drawings, width):
        """A colour glyph. Without colour support it falls back to the silhouette."""
        layers, solid = [], []
        for parts in zip(*drawings):
            color, _, is_solid = parts[0]
            glyph = self.layer([p[1] for p in parts])
            layers.append((glyph, FOREGROUND if color == "text" else NAMES.index(color)))
            if is_solid:
                solid.append(glyph)
        pen = TTGlyphPen(dict.fromkeys(solid))
        for glyph in dict.fromkeys(solid):
            pen.addComponent(glyph, (1, 0, 0, 1, 0, 0))
        self.add(name, pen.glyph(), width)
        return layers


def from_points(glyph, contours):
    from array import array

    from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates
    from fontTools.ttLib.tables.ttProgram import Program

    flat = [point for contour in contours for point in contour]
    glyph.numberOfContours = len(contours)
    glyph.coordinates = GlyphCoordinates([p[0] for _, p in flat])
    glyph.flags = array("B", [on for on, _ in flat])
    glyph.endPtsOfContours = [sum(map(len, contours[: i + 1])) - 1 for i in range(len(contours))]
    glyph.program = Program()
    glyph.program.fromBytecode(b"")


# --- rules ----------------------------------------------------------------------------------

def cls(names):
    return "[" + " ".join(names) + "]"


def machine_rules(prefix, table, back, code, ahead=""):
    """One lookup that moves a machine along. `back` is the pattern between its previous marker and the current kind."""
    targets = sorted({to for row in table.values() for to in row.values()})
    for to in targets:
        code.append(f"lookup GO_{prefix}_{to} {{ sub {prefix}.in by {prefix}.{to}; }} GO_{prefix}_{to};")
    rules = []
    for state, row in table.items():
        by_target = {}
        for kind, to in row.items():
            by_target.setdefault(to, []).append(f"k.{kind}")
        for to, kinds in by_target.items():
            before = f"{prefix}.{state} {back} " if state is not None else ""
            rules.append((state is None, before, tuple(kinds), to))
    # Rules that lead to the same place share one line; those for the first character go last.
    merged = {}
    for first, before, kinds, to in rules:
        merged.setdefault((first, kinds, to), []).append(before.split(" ")[0])
    code.append(f"lookup RUN_{prefix} useExtension {{")
    for (first, kinds, to), states in sorted(merged.items(), key=lambda item: item[0][0]):
        before = "" if first else f"{cls(states)} {back} "
        code.append(f"  sub {before}{cls(kinds)} {ahead} {prefix}.in' lookup GO_{prefix}_{to};")
    code.append(f"}} RUN_{prefix};")


def build():
    font = TTFont(SOURCE)
    options = subset.Options(hinting=False, layout_features=["kern"], name_IDs="*", notdef_outline=True)
    cutter = subset.Subsetter(options)
    cutter.populate(unicodes=[*range(0x20, 0x7F), *range(0xA0, 0x180), *range(0x2010, 0x2027), 0x2032, 0x2033, 0x2039, 0x203A, 0x20AC, 0x2122, 0x2190, 0x2191, 0x2192, 0x2193, 0x2212])
    cutter.subset(font)
    for tag in ("GSUB", "DSIG", "vhea", "vmtx", "VORG", "BASE"):
        if tag in font:
            del font[tag]
    cmap = font.getBestCmap()
    characters = sorted(set(cmap.values()))
    words = reactions()
    kinds = [*KINDS, *(f"w_{name}" for name in dict.fromkeys(words.values()) if name not in SILENT)]
    heard = [*kinds, *(f"{case}_{name}" for name in SILENT for case in "wc")]  # before "not" has had its say
    shapes = Shapes(font)

    # Which kind each character is. Anything not listed is food.
    kind_of = dict.fromkeys(characters, "let")
    for code_point, glyph in cmap.items():
        c = chr(code_point)
        kind_of[glyph] = "space" if c.isspace() else "cap" if c.isupper() else "let"
    for kind, marks in PUNCTUATION.items():
        kind_of |= {cmap[ord(c)]: kind for c in marks if ord(c) in cmap}
    letters = sorted({g for code_point, g in cmap.items() if chr(code_point).isalnum()})

    machines = {"m": reach(Mood, kinds), "b": reach(Belly, kinds), "a": reach(Age, kinds), "h": reach(Hat, kinds)}
    turns = reach(Not, heard)
    markers = [f"k.{kind}" for kind in heard]
    for prefix, table in {"n": turns, **machines}.items():
        markers += [f"{prefix}.in", *(f"{prefix}.{state}" for state in table if state is not None)]
    shows = {
        **{f"m.{s}": f"mood.{Mood.states[s]}" for s in machines["m"] if s},
        **{f"b.{s}": f"belly.{s.split('_')[1]}" for s in machines["b"] if s},
        **{f"a.{s}": f"age.{last_at_most(AGES, int(s))}" for s in machines["a"] if s},
    }
    markers += sorted(set(shows.values()))
    for name in markers:
        shapes.empty(name)

    # The drawings
    pictures, anchors, ligatures = {}, {}, []
    hat_of = {}  # pet glyph -> which cut of hat fits it
    cuts = {}
    for _, stage in AGES:
        shelled = stage in ("egg", "crack")
        for tier in range(creature.TIERS):
            for mood in creature.MOODS:
                name = f"pet.{stage}" if shelled else f"pet.{stage}.{tier}.{mood}"
                ligatures.append((f"mood.{mood} belly.{tier} age.{stage}", name))
                if name in anchors:
                    continue
                drawn = [creature.pet(stage, tier, mood, life, blink) for life, blink in MASTERS]
                pictures[name] = shapes.picture(name, [d[0] for d in drawn], drawn[0][1])
                x, y, turn, _ = anchors[name] = drawn[0][2]
                moved = drawn[1][2]
                cut = (stage, min(tier, 3) // 2, round(turn / 5) * 5)
                hat_of[name] = cut
                cuts.setdefault(cut, (moved[0] - x, moved[1] - y))
    size = {"egg": 0.6, "crack": 0.6, "baby": 0.74, "kid": 0.86, "grown": 1, "elder": 1}
    for number, (cut, (dx, dy)) in enumerate(cuts.items()):
        scale = creature.SCALE * size[cut[0]] * (1 + cut[1] * 0.2)
        for kind in creature.HATS:
            still, moving = (creature.hat(kind, (dx * life, dy * life, cut[2], scale), life) for life in (0, 1))
            pictures[f"hat.{kind}.{number}"] = shapes.picture(f"hat.{kind}.{number}", [still, moving, still], 0)
    numbers = {cut: number for number, cut in enumerate(cuts)}

    font.setGlyphOrder(shapes.order)
    font["glyf"].glyphOrder = shapes.order

    # The rules
    code = ["languagesystem DFLT dflt;", "languagesystem latn dflt;",
            f"@char = {cls(characters)};", f"@letter = {cls(letters)};", f"@kind = {cls(f'k.{k}' for k in heard)};"]
    code.append(f"@nany = {cls(['n.in', *(f'n.{s}' for s in turns if s is not None)])};")
    for prefix, table in machines.items():
        code.append(f"@{prefix} = {cls(f'{prefix}.{s}' for s in table if s is not None)};")
    code += ["lookup KIND {", *(f"  sub {g} by {g} k.{kind_of[g]};" for g in characters), "} KIND;"]
    for name in dict.fromkeys(words.values()):
        says = f"sub k.let by k.w_{name}; sub k.cap by k.c_{name};" if name in SILENT else f"sub [k.let k.cap] by k.w_{name};"
        code.append(f"lookup SAY_{name} {{ {says} }} SAY_{name};")
    code.append("lookup WORDS useExtension {")
    code.append(f"  sub {cmap[ord('<')]} @kind {cmap[ord('3')]} k.let' lookup SAY_love;")
    code.append("  ignore sub @kind' @letter;")  # only the end of a word counts
    for word in sorted(words, key=len, reverse=True):
        typed = " @kind ".join(cls([cmap[ord(c)], cmap[ord(c.upper())]]) for c in word)
        code.append(f"  ignore sub @letter @kind {typed} [k.let k.cap]';")
        code.append(f"  sub {typed} [k.let k.cap]' lookup SAY_{words[word]};")
    apostrophe = cls(cmap[ord(c)] for c in "'\u2019")
    code.append(f"  sub [{cmap[ord('n')]} {cmap[ord('N')]}] @kind {apostrophe} @kind [{cmap[ord('t')]} {cmap[ord('T')]}] [k.let k.cap]' lookup SAY_not;")
    code.append("} WORDS;")
    code += ["lookup SPLITNOT {", *(f"  sub k.{k} by k.{k} n.in;" for k in heard), "} SPLITNOT;"]
    machine_rules("n", turns, "@char", code)
    code.append("lookup SETTLE useExtension {")
    code += [f"  sub k.{k} n.{turned} by k.{settle(k, turned)};" for k in heard for turned in turns if turned and (turned != "flip" or k[2:] in OPPOSITE)]
    code.append("} SETTLE;")
    code += ["lookup SPLIT {", *(f"  sub k.{k} by k.{k} m.in b.in a.in h.in;" for k in kinds), "} SPLIT;"]
    machine_rules("m", machines["m"], "@binary @ain @hin @char".replace("@binary", "@bany").replace("@ain", "@aany").replace("@hin", "@hany"), code)
    machine_rules("b", machines["b"], "@aany @hany @char", code, "@m")
    machine_rules("a", machines["a"], "@hany @char", code, "@m @b")
    machine_rules("h", machines["h"], "@char", code, "@m @b @a")
    any_of = [f"@{p}any = {cls([f'{p}.in', *(f'{p}.{s}' for s in t if s is not None)])};" for p, t in machines.items()]
    code[5:5] = any_of
    code += ["lookup SHOW {", *(f"  sub {a} by {b};" for a, b in shows.items()), "} SHOW;"]
    code += ["lookup DRAW useExtension {", *(f"  sub {a} by {b};" for a, b in ligatures), "} DRAW;"]
    for role in ("mood", "belly", "age"):
        code.append(f"@{role} = {cls(sorted(m for m in set(shows.values()) if m.startswith(role)))};")
    code += ["lookup LAST useExtension {", "  ignore sub @mood' @belly' @age' @h @char;", "  sub @mood' lookup DRAW @belly' @age' @h;", "} LAST;"]
    fits = {}
    for pet, cut in hat_of.items():
        fits.setdefault(numbers[cut], []).append(pet)
    for number in fits:
        code.append(f"lookup WEAR{number} {{ {' '.join(f'sub h.{k} by hat.{k}.{number};' for k in creature.HATS)} }} WEAR{number};")
    worn = cls(f"h.{k}" for k in creature.HATS)
    code += ["lookup DRESS useExtension {", *(f"  sub {cls(pets)} {worn}' lookup WEAR{number};" for number, pets in fits.items()), "} DRESS;"]
    # WebKit (every browser on iOS) gives each glyph that came from a space the full width of a space, the
    # invisible markers included. So once the pet is drawn, fold the markers back into their space.
    spaces = [g for g in characters if kind_of[g] == "space"]
    cleanup = [f"CLEAN{number}" for number in range(len(machines) + 1)]  # one marker per pass: kind, then each machine
    for name in cleanup:
        code.append(f"lookup {name} useExtension {{ {' '.join(f'sub {space} {marker} by {space};' for space in spaces for marker in markers)} }} {name};")
    code.append(f"lookup TIDY useExtension {{ {' '.join(f'sub {pet} h.none by {pet};' for pet in hat_of)} }} TIDY;")
    cleanup.append("TIDY")  # the "no hat" marker sits behind the pet, which may be on a space
    # ccmp, because it is always on: unlike calt it survives letter-spacing.
    code.append("feature ccmp { lookup KIND; lookup WORDS; lookup SPLITNOT; lookup RUN_n; lookup SETTLE; lookup SPLIT; lookup RUN_m; lookup RUN_b; lookup RUN_a; lookup RUN_h; lookup SHOW; lookup LAST; lookup DRESS; " + "".join(f"lookup {name}; " for name in cleanup) + "} ccmp;")
    code.append(f"markClass {cls(f'hat.{k}.{n}' for k in creature.HATS for n in fits)} <anchor 0 0> @HAT;")
    code += ["feature mark {", *(f"  pos base {pet} <anchor {round(a[0])} {round(a[1])}> mark @HAT;" for pet, a in anchors.items()), "} mark;"]
    letters_gpos, letters_gdef = font["GPOS"], font.get("GDEF")
    hats = [f"hat.{k}.{n}" for k in creature.HATS for n in fits]
    addOpenTypeFeaturesFromString(font, "\n".join(code), tables=["GSUB", "GPOS"])
    keep_kerning(font, letters_gpos)

    gdef = letters_gdef or newTable("GDEF")
    if not letters_gdef:
        from fontTools.ttLib.tables import otTables as ot
        gdef.table = ot.GDEF()
        gdef.table.Version = 0x00010000
        gdef.table.AttachList = gdef.table.LigCaretList = gdef.table.MarkAttachClassDef = None
    if getattr(gdef.table, "GlyphClassDef", None) is None:
        from fontTools.ttLib.tables import otTables as ot
        gdef.table.GlyphClassDef = ot.GlyphClassDef()
        gdef.table.GlyphClassDef.classDefs = {}
    classes = gdef.table.GlyphClassDef.classDefs
    classes |= dict.fromkeys(characters, 1) | dict.fromkeys(anchors, 1) | dict.fromkeys(markers + hats, 3)
    font["GDEF"] = gdef

    # Colour and movement
    rgba = lambda h: tuple(int(h[i : i + 2], 16) / 255 for i in (1, 3, 5)) + ((int(h[7:9], 16) / 255) if len(h) == 9 else 1.0,)
    font["CPAL"] = buildCPAL([[rgba(c) for c in palette] for palette in PALETTES])
    font["COLR"] = buildCOLR(pictures, version=0, glyphMap=font.getReverseGlyphMap())
    font["post"].formatType = 3.0
    _rename(font, FAMILY, LICENSE.read_text())
    add_axes(font, shapes)
    for name in shapes.order:  # left side bearings follow the outlines
        glyph = font["glyf"][name]
        glyph.recalcBounds(font["glyf"])
        font["hmtx"][name] = (font["hmtx"][name][0], getattr(glyph, "xMin", 0) if glyph.numberOfContours else 0)
    os2 = font["OS/2"]
    os2.usWeightClass, os2.fsSelection = 400, (os2.fsSelection & ~0x21) | 0x40
    font["head"].macStyle = 0
    out = io.BytesIO()
    font.save(out)
    print(f"{len(shapes.order)} glyphs: {len(characters)} characters, {len(markers)} markers, {len(anchors)} pets, "
          f"{len(hats)} hats, {len(shapes.outlines)} outlines in {len(shapes.placed)} places")
    return out.getvalue(), shapes.order


def keep_kerning(font, old):
    """feaLib made a new GPOS holding the hats. Put the letters' kerning back, skipping over the markers."""
    new = font["GPOS"].table
    for record in old.table.FeatureList.FeatureRecord:
        if record.FeatureTag == "kern":
            indices = record.Feature.LookupListIndex
            break
    base = len(new.LookupList.Lookup)
    for index in indices:
        lookup = old.table.LookupList.Lookup[index]
        lookup.LookupFlag |= 8
        new.LookupList.Lookup.append(lookup)
    new.LookupList.LookupCount = len(new.LookupList.Lookup)
    record.Feature.LookupListIndex = list(range(base, base + len(indices)))
    record.Feature.LookupCount = len(indices)
    new.FeatureList.FeatureRecord.insert(0, record)  # features stay in alphabetical order: kern, mark
    new.FeatureList.FeatureCount += 1
    for script in new.ScriptList.ScriptRecord:
        for system in (script.Script.DefaultLangSys, *(r.LangSys for r in script.Script.LangSysRecord)):
            system.FeatureIndex = [0, *(i + 1 for i in system.FeatureIndex)]
            system.FeatureCount = len(system.FeatureIndex)


def add_axes(font, shapes):
    fvar = font["fvar"] = newTable("fvar")
    for tag, label in (("LIFE", "Breath"), ("BLNK", "Blink")):
        axis = Axis()
        axis.axisTag, axis.minValue, axis.defaultValue, axis.maxValue = tag, 0, 0, 100
        axis.axisNameID = font["name"].addMultilingualName({"en": label}, font, minNameID=255)
        fvar.axes.append(axis)
    gvar = font["gvar"] = newTable("gvar")
    gvar.version, gvar.reserved = 1, 0
    gvar.variations = {name: shapes.variations.get(name, []) for name in shapes.order}


# --- checks ---------------------------------------------------------------------------------

def simulate(text, words):
    """What the pet should be doing, worked out in plain Python."""
    import re

    kinds = []
    for c in text:
        kind = next((k for k, marks in PUNCTUATION.items() if c in marks), None)
        kinds.append(kind or ("space" if c.isspace() else "cap" if c.isupper() else "let"))
    for match in re.finditer(r"[^\W_]+", text):
        if match[0].lower() in words:
            name, last = words[match[0].lower()], match.end() - 1
            kinds[last] = f"{'c' if name in SILENT and kinds[last] == 'cap' else 'w'}_{name}"
    for match in re.finditer(r"n['\u2019]t(?![^\W_])", text, re.I):
        kinds[match.end() - 1] = f"{'c' if match[0][-1] == 'T' else 'w'}_not"
    for match in re.finditer("<3", text):
        kinds[match.end() - 1] = "w_love"
    turned = mood = belly = age = hat = None
    for kind in kinds:
        turned = Not.next(turned, kind)
        kind = settle(kind, turned)
        mood, belly, age, hat = Mood.next(mood, kind), Belly.next(belly, kind), Age.next(age, kind), Hat.next(hat, kind)
    stage = last_at_most(AGES, int(age))
    if stage in ("egg", "crack"):
        return f"pet.{stage}", hat
    return f"pet.{stage}.{belly.split('_')[1]}.{Mood.states[mood]}", hat


def check(data, order):
    import random

    import uharfbuzz as hb

    face = hb.Font(hb.Face(hb.Blob(data)))
    plain_face = hb.Font(hb.Face(hb.Blob(SOURCE.read_bytes())))
    words = reactions()

    def shape(font, text, features=None):
        buffer = hb.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        hb.shape(font, buffer, features or {})
        return buffer

    failures, count = [], 0
    space_names = {chr(c): g for c, g in TTFont(io.BytesIO(data)).getBestCmap().items() if chr(c).isspace()}
    # What people type about themselves, spelled out so it does not depend on the state machines being right.
    phrases = {
        "sad": ["i'm sad", "I\u2019m sad.", "i am so sad...", "i'm not happy", "I'm not very happy", "i don't feel good", "not ok", "i don\u2019t love"],
        "angry": ["i am angry", "I'M ANGRY", "i'm mad!!", "i am so furious", "not cool"],
        "confused": ["i am confused", "i am so confused", "wtf?", "huh", "i'm not sure", "not really sure", "i'm so confused by this wtf"],
        "happy": ["i'm happy", "i am happy!", "i'm not sad", "i'm not even sad", "never been happier", "not bad"],
        "excited": ["i'm so excited!!!", "not bored"], "scared": ["i'm scared", "i am terrified"], "surprised": ["omg", "wow!"],
        "shy": ["i'm shy", "i am so embarrassed"], "proud": ["i'm proud", "i'm not scared"], "bored": ["i'm bored...", "meh", "not funny"],
        "nervous": ["i'm nervous", "i'm so anxious."], "cool": ["don't worry"], "bliss": ["i'm not mad"], "laugh": ["lol"],
        "chomp": ["not"], "chew": ["i'm fine", "that is ok"],
    }
    for mood, texts in phrases.items():
        for text in texts:
            names = [order[i.codepoint] for i in shape(face, text).glyph_infos]
            if not any(n.startswith("pet.") and n.endswith(f".{mood}") for n in names):
                failures.append((text, "should be", mood, [n for n in names if n.startswith("pet.")]))

    def expect(text, features=None):
        nonlocal count
        count += 1
        buffer = shape(face, text, features)
        names = [order[i.codepoint] for i in buffer.glyph_infos]
        pets = [n for n in names if n.startswith("pet.")]
        hats = [n.split(".")[1] for n in names if n.startswith("hat.")]
        pet, hat = simulate(text, words)
        if pets != [pet] or hats != ([hat] if hat != "none" else []):
            failures.append((text, pets, hats, pet, hat))
        # The letters must be exactly where the original font puts them.
        after = next((i for i, n in enumerate(names) if n.startswith("pet.")), None)
        ours = sum(p.x_advance for p in buffer.glyph_positions[:after])
        theirs = sum(p.x_advance for p in shape(plain_face, text, {"liga": False, "ccmp": False, "palt": False}).glyph_positions)
        if ours != theirs:
            failures.append((text, "width", ours, theirs))
        # A space must stay one glyph (plus the pet, at the end of a line), or WebKit widens it.
        extra = [n for n, i in zip(names, buffer.glyph_infos) if text[i.cluster].isspace() and n != space_names[text[i.cluster]] and not n.startswith(("pet.", "hat."))]
        if extra:
            failures.append((text, "glyphs left on a space", extra))

    lines = ["hello", "hello world", "i love you", "I LOVE YOU", "zzz...", "so... tired.....", "What? No!", "wait, what", "<3", "lovely", "glove", "king of spicy tacos",
             "happy birthday to you", "supercalifragilisticexpialidocious ok then", "a", "ab", "...", " ", "AV To Ty. We", "it's party time king",
             "The quick brown fox jumps over the lazy dog and then it goes home for dinner, happily ever after!"]
    for line in lines:
        for end in range(1, len(line) + 1):
            expect(line[:end])
    for word in words:
        for text in (word, word.upper(), f"so {word}", f"so {word} ", f"{word}ish", f"x{word}", f"my {word}!"):
            expect(text)
    dice = random.Random(7)
    pool = [*words, "isn't", "don\u2019t", "NOT", "not", "not", "so", "happy", "can'ts", "the", "a", "monumental", "I", "NO", "internationalization", "?", "!!", "...", ",", "42", "<3", "é"]
    for _ in range(400):
        text = "".join(dice.choice(pool) + dice.choice([" ", " ", "", "."]) for _ in range(dice.randint(1, 14)))
        expect(text)
    expect("hello there", {"calt": False, "liga": False, "clig": False})

    long = "the pet eats every letter you type " * 6
    started = time.time()
    for _ in range(20):
        shape(face, long)
    ms = (time.time() - started) * 50
    print(f"{count} texts checked, {len(failures)} failures; {len(long)} characters shape in {ms:.1f} ms")
    for failure in failures[:12]:
        print("  ", failure)
    return not failures


if __name__ == "__main__":
    started = time.time()
    data, order = build()
    if not check(data, order):
        sys.exit("site/ left as it was")
    site = HERE / "site"
    site.mkdir(exist_ok=True)
    web = TTFont(io.BytesIO(data))
    web.flavor = "woff2"
    packed = io.BytesIO()
    web.save(packed)
    for name, content in (("Comma.ttf", data), ("Comma.woff2", packed.getvalue()), ("OFL.txt", LICENSE.read_bytes())):
        (site / name).write_bytes(content)
        print(f"{name}: {len(content) / 1024:.0f} KB")
    print(f"built in {time.time() - started:.0f}s")
