"""Eight tiny fonts, one idea each, used in https://arman.wtf/writing/a-font-can-run-code

Writes fonts/NN-name.ttf and examples.json (the exact rules in each font),
then checks every example with HarfBuzz. Needs fonttools and uharfbuzz.
"""

import io
import json
import pathlib
import sys

from fontTools.colorLib.builder import buildCOLR, buildCPAL
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont

HERE = pathlib.Path(__file__).parent
BASE = HERE.parent / "web/fonts/inter-regular.ttf"
RED, VIOLET = 0, 1


class Font:
    def __init__(self):
        font = TTFont(BASE)
        options = Options()
        options.glyph_names = True
        options.layout_features = []
        subsetter = Subsetter(options)
        subsetter.populate(unicodes=range(32, 127))
        subsetter.subset(font)
        for table in ("GSUB", "GPOS", "GDEF"):
            if table in font:
                del font[table]
        self.font, self.layers = font, {}
        self.order = list(font.getGlyphOrder())

    def add(self, name, glyph, width, color=None):
        self.order.append(name)
        self.font["glyf"][name] = glyph
        self.font["hmtx"][name] = (width, 0)

    def copy(self, name, of, color=None, scale=1.0):
        """A new glyph that draws like `of`, optionally in a colour."""
        pen = TTGlyphPen(dict.fromkeys(self.order))
        pen.addComponent(of, (scale, 0, 0, scale, 0, 0))
        self.add(name, pen.glyph(), round(self.font["hmtx"][of][0] * scale))
        if color is not None:
            self.layers[name] = [(of, color)]

    def empty(self, name):
        self.add(name, TTGlyphPen(None).glyph(), 0)

    def heart(self):
        pen = TTGlyphPen(None)
        pen.moveTo((700, 0))
        for off, on in (((60, 560), (60, 980)), ((60, 1460), (480, 1460)), ((700, 1460), (700, 1180)),
                        ((700, 1460), (920, 1460)), ((1340, 1460), (1340, 980)), ((1340, 560), (700, 0))):
            pen.qCurveTo(off, on)
        pen.closePath()
        self.add("heart.base", pen.glyph(), 1400)
        self.copy("heart", "heart.base", RED)

    def save(self, rules, path):
        font = self.font
        font.setGlyphOrder(self.order)
        font["glyf"].glyphOrder = self.order
        font["maxp"].numGlyphs = len(self.order)
        # The "reshape" line matches nothing. It stops Chrome reusing old results while you type.
        any_glyph = "[" + " ".join(self.order[1:]) + "]"
        full = (f"lookup reshape {{ ignore sub {any_glyph}' {any_glyph}; }} reshape;\n"
                "feature calt { lookup reshape; } calt;\n" + rules)
        addOpenTypeFeaturesFromString(font, full, tables=["GSUB"])
        if self.layers:
            font["CPAL"] = buildCPAL([[(0.9, 0.28, 0.3, 1.0), (0.55, 0.36, 0.96, 1.0)]])
            font["COLR"] = buildCOLR(self.layers, version=0, glyphMap=font.getReverseGlyphMap())
        for record in font["name"].names:
            if record.nameID in (1, 4, 6, 16):
                record.string = "Example-" + path.stem
        font.save(path)


DIGITS = "zero one two three four five six seven eight nine".split()


def swap(f):
    return "feature calt {\n  sub a by o;\n} calt;"


def ligature(f):
    f.heart()
    return "feature calt {\n  sub less three by heart;\n} calt;"


def coloured(f):
    for c in "lo":
        f.copy(f"{c}.red", c, RED)
    return """lookup red {
  sub l by l.red;
  sub o by o.red;
} red;

feature calt {
  sub l' lookup red o' lookup red l' lookup red;
} calt;"""


def letters(f):
    return "@letter = [" + " ".join("abcdefghijklmnopqrstuvwxyz") + "];"


def boundaries(f):
    for c in "cat":
        f.copy(f"{c}.red", c, RED)
    return letters(f) + """

lookup red {
  sub c by c.red;
  sub a by a.red;
  sub t by t.red;
} red;

feature calt {
  ignore sub @letter c' a' t';
  ignore sub c' a' t' @letter;
  sub c' lookup red a' lookup red t' lookup red;
} calt;"""


WORDS = ["banana", "noodle", "goose", "yeet", "pickle"]


def generated(f):
    used = sorted(set("".join(WORDS)))
    for c in used:
        f.copy(f"{c}.red", c, RED)
    rules = [letters(f), "lookup red {", *[f"  sub {c} by {c}.red;" for c in used], "} red;", "", "feature calt {"]
    for word in WORDS:
        marked = " ".join(f"{c}'" for c in word)
        rules += [f"  ignore sub @letter {marked};", f"  ignore sub {marked} @letter;",
                  "  sub " + " ".join(f"{c}' lookup red" for c in word) + ";"]
    return "\n".join(rules + ["} calt;"])


def table(f):
    for name in DIGITS:
        f.copy(f"{name}.answer", name, VIOLET)
    rules = []
    for total in range(19):
        glyphs = " ".join(f"{DIGITS[int(d)]}.answer" for d in str(total))
        rules.append(f"lookup is{total} {{ sub equal by equal {glyphs}; }} is{total};")
    rules.append("feature calt {")
    for a in range(10):
        for b in range(10):
            rules.append(f"  sub {DIGITS[a]} plus {DIGITS[b]} equal' lookup is{a + b};")
    return "\n".join(rules + ["} calt;"])


def counting(f):
    values = [f"count{n}" for n in range(10)]
    for n in range(10):
        f.copy(values[n], DIGITS[n], VIOLET)
    rules = [
        f"@count = [{' '.join(values)}];",
        f"lookup start {{ sub equal by equal {values[0]}; }} start;",
        f"lookup plusOne {{ sub @count by [{' '.join(values[1:] + values[-1:])}]; }} plusOne;",
        "feature calt {",
        "  lookup begin { sub bar equal' lookup start; } begin;",
    ]
    for back in range(9):
        skip = " bar" * back
        rules.append(f"  lookup look{back} {{ sub bar{skip} equal @count' lookup plusOne; }} look{back};")
    return "\n".join(rules + ["} calt;"])


# Weights for "is this an L?": +2 where an L has ink, -2 where it should not.
L_SHAPE = "#..#..###"
WEIGHTS = [2 if p == "#" else -2 for p in L_SHAPE]
BIAS = -7


def neuron(f):
    low, high = -26, 4
    values = [f"v{n - low}" for n in range(low, high + 1)]
    val = lambda n: values[max(low, min(high, n)) - low]
    for name in values:
        f.empty(name)
    for word in ("yes", "no"):
        pen = TTGlyphPen(dict.fromkeys(f.order))
        x = 0
        for c in word:
            pen.addComponent(c, (1, 0, 0, 1, x, 0))
            x += f.font["hmtx"][c][0]
        f.add(f"{word}.base", pen.glyph(), x)
        f.copy(word, f"{word}.base", VIOLET)
    rules = [f"@v = [{' '.join(values)}];", "@pixel = [numbersign period];"]
    for weight in (2, -2):
        shifted = " ".join(val(n + weight) for n in range(low, high + 1))
        rules.append(f"lookup add{'Two' if weight > 0 else 'MinusTwo'} {{ sub @v by [{shifted}]; }} add{'Two' if weight > 0 else 'MinusTwo'};")
    rules += [
        f"lookup start {{ sub equal by equal {val(BIAS)}; }} start;",
        "lookup decide {",
        f"  sub [{' '.join(val(n) for n in range(1, high + 1))}] by yes;",
        f"  sub [{' '.join(val(n) for n in range(low, 1))}] by no;",
        "} decide;",
        "feature calt {",
        "  lookup begin { sub" + " @pixel" * 9 + " equal' lookup start; } begin;",
    ]
    for i, weight in enumerate(WEIGHTS):
        after = " @pixel" * (8 - i)
        add = "addTwo" if weight > 0 else "addMinusTwo"
        rules.append(f"  lookup pixel{i} {{ sub numbersign{after} equal @v' lookup {add}; }} pixel{i};")
    rules += ["  lookup answer { sub equal @v' lookup decide; } answer;", "} calt;"]
    return "\n".join(rules)


EXAMPLES = [
    ("swap", swap, "a banana and a cat"),
    ("ligature", ligature, "i <3 fonts"),
    ("colour", coloured, "lol, hello, lollipop"),
    ("boundary", boundaries, "cat concatenate scatter a cat."),
    ("generated", generated, "a goose ate my banana noodle"),
    ("table", table, "3+4= and 9+8="),
    ("counting", counting, "|||||="),
    ("neuron", neuron, "#..#..###="),
]


def check(paths):
    import uharfbuzz as hb

    def shape(path, text):
        data = path.read_bytes()
        names = TTFont(io.BytesIO(data)).getGlyphOrder()
        buffer = hb.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        hb.shape(hb.Font(hb.Face(hb.Blob(data))), buffer)
        return [names[i.codepoint] for i in buffer.glyph_infos]

    bad = []

    def expect(name, text, test):
        got = shape(paths[name], text)
        if not test(got):
            bad.append((name, text, got))

    red = lambda got: sum(g.endswith(".red") for g in got)
    expect("swap", "cat", lambda g: g == ["c", "o", "t"])
    expect("ligature", "<3", lambda g: g == ["heart"])
    expect("colour", "lol lollipop", lambda g: red(g) == 6)
    expect("boundary", "cat concatenate scatter cat.", lambda g: red(g) == 6)
    expect("generated", "goose gooses banana", lambda g: red(g) == 11)
    for a in range(10):
        for b in range(10):
            expect("table", f"{a}+{b}=", lambda g: "".join(str(DIGITS.index(x.split(".")[0])) for x in g[4:]) == str(a + b))
    for n in range(1, 10):
        expect("counting", "|" * n + "=", lambda g: g[-1] == f"count{n}")
    wrong = 0
    for number in range(512):
        pixels = "".join("#" if number >> i & 1 else "." for i in range(9))
        total = BIAS + sum(w for p, w in zip(pixels, WEIGHTS) if p == "#")
        got = shape(paths["neuron"], pixels + "=")
        wrong += got[-1] != ("yes" if total > 0 else "no")
    if wrong:
        bad.append(("neuron", f"{wrong} of 512 grids wrong", []))
    for failure in bad[:8]:
        print("FAIL", failure)
    print(f"{len(bad)} failures")
    return not bad


if __name__ == "__main__":
    out = HERE / "fonts"
    out.mkdir(parents=True, exist_ok=True)
    index, paths = [], {}
    for number, (name, build, sample) in enumerate(EXAMPLES, 1):
        font = Font()
        rules = build(font)
        path = paths[name] = out / f"{number:02d}-{name}.ttf"
        font.save(rules, path)
        index.append({"name": name, "font": f"fonts/{path.name}", "sample": sample, "rules": rules,
                      "bytes": path.stat().st_size})
        print(f"{path.name:18} {path.stat().st_size // 1024} KB")
    (HERE / "examples.json").write_text(json.dumps(index, indent=1))
    sys.exit(0 if check(paths) else 1)
