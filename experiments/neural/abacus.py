"""Compile a decimal calculator and a digit sorter into Abacus's calt feature."""

import itertools
import random

from fontlab import Lab, shaper

# The longest backtrack (reading the left operand) is 3 * PLACES + 3.
# Including its target, 20 places use all 64 glyphs in a HarfBuzz context.
PLACES = 20
SORT_LIMIT = 20
D = range(10)
lab = Lab()
code = []
program = []


def glyph(c):
    return lab.cmap[ord(c)]


def group(items):
    return "[" + " ".join(items) + "]"


def define(name, items):
    code.append(f"@{name} = {group(items)};")


def lookup(name, rules):
    code.append(f"lookup {name} useExtension {{ {' '.join(rules)} }} {name};")


def step(rules):
    """Schedule a distinct lookup. Shapers coalesce repeated lookup indices."""
    name = f"step{len(program)}"
    lookup(name, rules)
    program.append(name)


def states(name, *axes):
    """A distinct zero-width glyph for each tuple of register values."""
    values = {k: lab.glyph(name + "".join(map(str, k)), 0) for k in itertools.product(*axes)}
    define(name, values.values())
    return values


def mapping(values, fn):
    return group(fn(*key) for key in values)


digits = list(map(glyph, "0123456789"))
define("digits", digits)
ink = {c: lab.glyph(f"ink.{glyph(c)}", 0, component=glyph(c), color=0)
       for c in dict.fromkeys("0123456789-rundefined")}
ink[" "] = lab.glyph("ink.space", lab.font["hmtx"][glyph(" ")][0])
out = [ink[str(i)] for i in D]
define("out", out)
left = [lab.glyph(f"left{i}", 0) for i in D]
define("left", left)
ops = {"add": "+", "diff": "-", "mul": "*×", "div": "/÷"}
define("ops", map(glyph, "".join(ops.values())))
markers = {op: lab.glyph(f"start{op}", 0) for op in ops}
define("markers", markers.values())
# A register holds one digit of the right operand and one working digit.
reg = {op: states(op, D, D) for op in ops}
define("reg", ["@" + op for op in ops])
equal = glyph("=")

# After expansion the buffer reads:
#   a  op  [padding + b]  =  marker  [registers]  [left digit queue]
# Bracketed fields each span PLACES glyphs.
# Pad the right operand temporarily. This lines up every input digit at a
# fixed distance from its destination, regardless of either operand's length.
pad = lab.glyph("pad", 0)
define("rhs", ["@digits", pad])
for n in range(1, PLACES):
    lookup(f"pad{n}", [f"sub {glyph(c)} by {glyph(c)} {'pad ' * (PLACES-n)};"
                       for c in "".join(ops.values())])
step([f"sub @ops' lookup pad{n} {'@digits ' * n}{equal};" for n in range(1, PLACES)])
for op, chars in ops.items():
    define(op + "sign", map(glyph, chars))
    initial = [markers[op]] + [reg[op][0, 0]] * PLACES + [left[0]] * PLACES
    lookup("spawn" + op, [f"sub {equal} by {equal} {' '.join(initial)};"])
step([f"ignore sub {'@digits ' * (PLACES + 1)}@ops {'@rhs ' * PLACES}{equal}';"] +
     [f"sub @digits @{op}sign {'@rhs ' * PLACES}{equal}' lookup spawn{op};" for op in ops])
for d in range(1, 10):
    lookup(f"right{d}", [f"sub {regs[0, 0]} by {regs[d, 0]};" for regs in reg.values()])
    lookup(f"left{d}", [f"sub {left[0]} by {left[d]};"])
define("between", ["@rhs", equal, "@markers", "@reg"])
define("across", ["@between", "@ops", "@left"])
step([f"sub {digits[d]} {'@between ' * (PLACES+1)}@reg' lookup right{d};" for d in range(1, 10)])
step([f"sub {digits[d]} {'@across ' * (3*PLACES+2)}@left' lookup left{d};" for d in range(1, 10)])
step(["sub pad by NULL;"])

# Addition and subtraction. Reverse chaining (GSUB 8) propagates the carry
# or borrow from right to left in one pass. A final borrow means the result
# is the ten's complement of its magnitude, so negate it once more.
for d in D:
    lookup(f"load{d}", [f"sub {reg[op][b, 0]} by {reg[op][b, d]};"
                        for op in ("add", "diff") for b in D])
step([f"sub [@add @diff]' lookup load{d} {'[@add @diff @left] ' * (PLACES-1)}{left[d]};"
      for d in D])
result = states("sum", range(2), D)
define("carry", [result[1, d] for d in D])


def sum_digit(value):
    carry, digit = divmod(value, 10)
    return result[abs(carry), digit]


for op, sign in [("add", 1), ("diff", -1)]:
    rules = []
    for carry, context in [(1, "@carry"), (0, "[@sum @left]")]:
        values = mapping(reg[op], lambda b, a: sum_digit(a + sign * (b + carry)))
        rules.append(f"rsub @{op}' {context} by {values};")
    step(rules)
neg = states("negative", D)
lookup("negate", [f"sub @sum by {mapping(result, lambda c, d: neg[d,])};"])
lookup("minus", [f"sub startdiff by {ink['-']};"])
lookup("oneMore", [f"sub startadd by {out[1]};"])
step(["sub startadd' lookup oneMore @carry;", "sub startdiff' lookup minus @carry;",
      f"sub [{ink['-']} @negative] @sum' lookup negate;"])
step([f"rsub @negative' {context} by {mapping(neg, lambda d: sum_digit(-d - c))};"
      for c, context in [(1, "@carry"), (0, "[@sum @left]")]])

# Multiplication uses Horner's rule. For each digit x of the left operand,
# shift the accumulator left, add x times the right operand, then carry.
mul = reg["mul"]
product = states("prod", D, D, D)
carried = states("carried", D, D, D)
division = reg["div"]
q = [lab.glyph(f"quot{i}", 0) for i in D]
stopped = [lab.glyph(f"stop{i}", 0) for i in D]
define("quot", q)
define("stopped", stopped)
# Reject a zero divisor before the long division loop.
undefined = lab.glyph("undefined", 0)
discard = lab.glyph("discard", 0)
lookup("error", ["sub startdiv by undefined;"])
lookup("discardAll", [f"sub @div by {group([discard] * len(division))};"])
step([f"sub startdiv' lookup error {(division[0, 0] + ' ') * PLACES};",
      "sub [undefined discard] @div' lookup discardAll;"])
step([f"sub startmul by {' '.join([mul[0, 0]] * PLACES)};", f"sub startdiv by {q[0]};"])
for d in D:
    define(f"next{d}", [regs[b, d] for regs in (mul, division) for b in D])
    lookup(f"shift{d}", [f"sub @{op} by {mapping(reg[op], lambda b, r: reg[op][b, d])};"
                         for op in ("mul", "div")])
    define(f"factor{d}", [left[d]] + [product[d, b, r] for b in D for r in D])
    define(f"carry{d}", [carried[d, b, r] for b in D for r in D])
# Deleting directly would match again at the same position, eating the
# entire queue. Mark one digit per round, then delete it in a separate pass.
used = lab.glyph("used", 0)
lookup("dropLeft", [f"sub @left by {group([used] * 10)};"])

# Long division. A trial digit remembers enough to undo the subtraction.
# On underflow freeze the entire remainder until the next shift. Otherwise
# increment the current quotient digit and try subtracting again.
trial = states("trial", range(2), D, D)
frozen = states("frozen", D, D)
define("borrow", [g for (c, b, r), g in trial.items() if r < b + c])
lookup("increment", [f"sub @quot by {group(q[1:] + q[-1:])};"])
lookup("stop", ["sub @quot by @stopped;"])
lookup("commit", [f"sub @trial by {mapping(trial, lambda c, b, r: division[b, (r-b-c) % 10])};"])
lookup("freeze", [f"sub @trial by {mapping(trial, lambda c, b, r: frozen[b, r])};"])
lookup("appendZero", [f"sub {g} by {g} {q[0]};" for g in q])
for place in range(PLACES):
    step([f"sub @div' lookup shift{d} {left[d]};" for d in D] + ["sub @mul' lookup shift0 @left;"] +
         [f"sub [@mul @div]' lookup shift{d} @next{d};" for d in D])
    step([f"rsub @mul' @factor{x} by {mapping(mul, lambda b, r: product[x, b, r])};" for x in D])
    step([f"rsub @prod' {context} by "
          f"{mapping(product, lambda x, b, r: carried[(x*b+r+c)//10, b, (x*b+r+c)%10])};"
          for c, context in [(i, f"@carry{i}") for i in D] + [(0, "@left")]])
    step([f"sub @carried by {mapping(carried, lambda c, b, r: mul[b, r])};"])
    for _ in range(9):
        step([f"rsub @div' {context} by {mapping(division, lambda b, r: trial[c, b, r])};"
              for c, context in [(1, "@borrow"), (0, "[@trial @left]")]])
        step(["sub @quot' lookup stop @borrow;", "sub @quot' lookup increment @trial;",
              "sub [@stopped @frozen] @trial' lookup freeze;",
              "sub [@quot @div] @trial' lookup commit;"])
    step(["sub @stopped by @quot;", "sub @frozen by @div;"])
    if place < PLACES - 1:
        step(["sub @quot' lookup appendZero @div;"])
    step(["sub [@mul @div] @left' lookup dropLeft;"])
    step(["sub used by NULL;"])

# Format quotient, optional remainder and divide-by-zero result.
define("zeroRem", [division[b, 0] for b in D])
rem = lab.glyph("remainder", 0)
lookup("remainder", [f"sub {g} by {g} {rem};" for g in q])
step([f"sub @quot @zeroRem' lookup discardAll {'@zeroRem ' * (PLACES-1)};",
      "sub discard @div' lookup discardAll;"])
step(["sub @quot' lookup remainder @div;"])
step(["sub @quot by @out;", f"sub @sum by {mapping(result, lambda c, d: out[d])};",
      *[f"sub @{op} by {mapping(reg[op], lambda b, r: out[r])};" for op in ("mul", "div")]])
step(["sub [@left startadd startdiff discard] by NULL;"])
lookup("gone", [f"sub {out[0]} by NULL;"])
step([f"sub [{equal} {ink['-']} remainder] {out[0]}' lookup gone @out;"])
step([f"sub undefined by {' '.join(ink[c] for c in 'undefined')};",
      f"sub remainder by {ink[' ']} {ink['r']};"])

# Odd-even transposition sort. Keep position parity on the glyphs so the
# pairs compared in one phase are disjoint. N phases sort N inputs.
sorted_digits = [lab.glyph(f"sorted{d}", 0, component=digits[d], color=0) for d in D]
slots = states("slot", range(2), D)
for parity in range(2):
    define(f"row{parity}", [slots[parity, d] for d in D])
    lookup(f"mark{parity}", [f"sub @digits by @row{parity};"])
step(["sub s o r t colon @digits' lookup mark0;",
      "sub @row0 @digits' lookup mark1;", "sub @row1 @digits' lookup mark0;"])
pairs = {(a, b): lab.glyph(f"pair{a}{b}", 0) for a in D for b in range(a)}
for phase in range(SORT_LIMIT):
    i = phase % 2
    step([f"sub {slots[i, a]} {slots[1-i, b]} by {g};" for (a, b), g in pairs.items()])
    step([f"sub {g} by {slots[i, b]} {slots[1-i, a]};" for (a, b), g in pairs.items()])
step([f"sub @slot by {mapping(slots, lambda i, d: sorted_digits[d])};"])

code.append("feature calt { " + " ".join(f"lookup {name};" for name in program) + " } calt;")
data = lab.compile("\n".join(code), "Abacus")
shape = shaper(data)


def answer(a, op, b):
    if op == "+":
        return str(a + b)
    if op == "-":
        return str(a - b)
    if op in "*×":
        return str(a * b)
    if b == 0:
        return "undefined"
    quotient, remainder = divmod(a, b)
    return str(quotient) + (f" r{remainder}" if remainder else "")


def verify():
    rng = random.Random(3)
    maximum = 10**PLACES - 1
    boundary = [0, 1, 2, 9, 10, 11, 9999, 10**(PLACES-1), maximum-1, maximum]
    for op in "".join(ops.values()):
        cases = list(itertools.product(boundary, repeat=2))
        cases += [("000", "001"), ("000003", "000000"), (17, 5), (347, 589)]
        for _ in range(3000):
            cases.append(tuple(rng.randrange(10**rng.randint(1, PLACES)) for _ in range(2)))
        for a, b in cases:
            text = f"{a}{op}{b}="
            result = answer(int(a), op, int(b))
            expected = list(map(glyph, text)) + [ink[c] for c in result]
            got = shape(text)
            if got != expected:
                raise AssertionError((text, result, got))
        print(f"{op} passed {len(cases)} cases")

    sorts = ["9" * (SORT_LIMIT-1) + "0", "9876543210" * 2, "67191781466822149270"]
    sorts.extend("".join(rng.choices("0123456789", k=rng.randint(1, SORT_LIMIT))) for _ in range(3000))
    for text in sorts:
        expected = list(map(glyph, "sort:")) + [sorted_digits[int(c)] for c in sorted(text)]
        got = shape("sort:" + text)
        if got != expected:
            raise AssertionError((text, got))
    print(f"sort passed {len(sorts)} cases")


if __name__ == "__main__":
    verify()
