"""A font that does sums (347+589= shows 936) and sorts whatever follows "sort:"."""

import random

from fontlab import Lab, shaper

PLACES = 6  # operands up to six digits

lab = Lab()
digit = [lab.cmap[ord(str(d))] for d in range(10)]
plus, equals = lab.cmap[ord("+")], lab.cmap[ord("=")]
ink = [lab.glyph(f"ink{d}", 0, component=digit[d], color=0) for d in range(10)]
# One register per place of the answer. Its glyph is its value, 0..19.
reg = [ink[v] if v < 10 else lab.glyph(f"big{v}", 0, component=digit[v - 10], color=0) for v in range(20)]
end = lab.glyph("end", 0)
# Sorted digits need their own glyphs, or the sorter would also reorder answers.
sink = [lab.glyph(f"sorted{d}", 0, component=digit[d], color=0) for d in range(10)]

every = " ".join(reg)
code = [f"@d = [{' '.join(digit)}];", f"@r = [{every}];"]
program = []


def lookup(name, lines):
    code.append(f"lookup {name} useExtension {{ {' '.join(lines)} }} {name};")


for n in range(1, 11):
    shifted = " ".join(reg[min(v + n % 10, 19)] if n < 10 else reg[min(v + 1, 19)] for v in range(20))
    lookup(f"add{n}", [f"sub @r by [{shifted}];"])
lookup("mod", [f"sub [{' '.join(reg[10:])}] by [{' '.join(reg[:10])}];"])
lookup("gone", ["sub @r by NULL;", f"sub {end} by NULL;"])
lookup("spawn", [f"sub {equals} by {equals} {' '.join([reg[0]] * (PLACES + 1))} {end};"])

lookup("start", [f"sub @d {equals}' lookup spawn;"])
program.append("start")
# Registers run most significant first: place p has PLACES - p registers before it.
for p in range(PLACES):
    skip = "@d " * p
    before = "@r " * (PLACES - p)
    lookup(f"right{p}", [f"sub {digit[d]} {skip}{equals} {before}@r' lookup add{d};" for d in range(1, 10)])
    lookup(f"left{p}", [
        f"sub {digit[d]} {skip}{plus} {'@d ' * size}{equals} {before}@r' lookup add{d};"
        for size in range(1, PLACES + 1) for d in range(1, 10)
    ])
    program += [f"right{p}", f"left{p}"]
for p in range(PLACES):
    after = "@r " * p
    lookup(f"carry{p}", [f"sub @r' lookup add10 [{' '.join(reg[10:])}] {after}{end};"])
    lookup(f"wrap{p}", [f"sub [{' '.join(reg[10:])}]' lookup mod {after}{end};"])
    program += [f"carry{p}", f"wrap{p}"]
for p in range(PLACES):
    lookup(f"trim{p}", [f"sub {equals} {reg[0]}' lookup gone @r;"])
    program.append(f"trim{p}")
lookup("tidy", [f"sub {end}' lookup gone;"])
program.append("tidy")

# Sorting: repeated passes that swap any neighbouring pair that is out of order.
s, o, r, t, colon = (lab.cmap[ord(c)] for c in "sort:")
for d in range(10):
    lookup(f"mark{d}", [f"sub {digit[d]} by {sink[d]};"])
lookup("begin", [f"sub {s} {o} {r} {t} {colon} {digit[d]}' lookup mark{d};" for d in range(10)])
program.append("begin")
lookup("spread", [f"sub [{' '.join(sink)}] {digit[d]}' lookup mark{d};" for d in range(10)])
program.append("spread")
pairs = [(a, b) for a in range(10) for b in range(10) if a > b]
join = []
for a, b in pairs:
    name = lab.glyph(f"pair{a}{b}", 0)
    join.append(f"sub {sink[a]} {sink[b]} by {name};")
    lookup(f"split{a}{b}", [f"sub {name} by {sink[b]} {sink[a]};"])
lookup("join", join)
lookup("swap", [f"sub pair{a}{b}' lookup split{a}{b};" for a, b in pairs])
program += ["join", "swap"]
code.append("feature calt { " + " ".join(f"lookup {n};" for n in program) + " } calt;")

# The sorting passes are repeated after compiling, like the writer's steps.
data = lab.compile("\n".join(code), "Abacus")

# Bubble passes: append copies of join+swap.
import copy, io
from fontTools.ttLib import TTFont

font = TTFont(io.BytesIO(data))
table = font["GSUB"].table
record = table.FeatureList.FeatureRecord[0].Feature
lookups = table.LookupList.Lookup
tail = list(record.LookupListIndex)[-2:]
for _ in range(20):
    for index in tail:
        record.LookupListIndex.append(len(lookups))
        lookups.append(copy.copy(lookups[index]))
record.LookupCount = len(record.LookupListIndex)
table.LookupList.LookupCount = len(lookups)
font.save("Abacus.ttf")
data = open("Abacus.ttf", "rb").read()

shape = shaper(data)


def read(text):
    out = ""
    for g in shape(text):
        for i in range(10):
            if g in (digit[i], ink[i], sink[i], reg[10 + i]):
                out += str(i)
                break
        else:
            out += {plus: "+", equals: "=", colon: ":", s: "s", o: "o", r: "r", t: "t"}.get(g, "?")
    return out


random.seed(3)
good = 0
for _ in range(2000):
    a, b = (random.randrange(10 ** random.randint(1, PLACES)) for _ in range(2))
    got = read(f"{a}+{b}=")
    good += got == f"{a}+{b}={a + b}"
    if got != f"{a}+{b}={a + b}" and good < 3:
        print("bad", got)
print(f"addition: {good}/2000 correct")
for case in ["347+589=", "999999+999999=", "0+0="]:
    print(case, "->", read(case))
ok = 0
for _ in range(500):
    n = "".join(random.choice("0123456789") for _ in range(random.randint(2, 20)))
    ok += read("sort:" + n) == "sort:" + "".join(sorted(n))
print(f"sorting: {ok}/500 correct")
