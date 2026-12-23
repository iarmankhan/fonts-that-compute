"""Each "~" runs one forward pass of a character-level network inside the font and becomes one letter.

Network: last BACK characters (one-hot) -> HIDDEN step neurons -> BITS step neurons, and the
bit pattern names a letter. Weights are small integers. The layout is shaped by one HarfBuzz
limit: it rejects a font with more than 16384 subtables across its lookup list, and every
generated letter needs its own copy of the program.

Usage: python writer.py corpus.md
"""

import pathlib
import re
import sys
import time

import numpy as np

from fontlab import Lab, shaper

VOCAB = "abcdefghijklmnopqrstuvwxyz .,"
BACK = 6
HIDDEN = 32
BITS = 10
STEPS = 52
LIMIT = 63
WMAX = 7

CODES = np.random.default_rng(5).integers(0, 2, (len(VOCAB), BITS)) * 2 - 1
PATTERNS = ((np.arange(2**BITS)[:, None] >> np.arange(BITS)[::-1]) & 1) * 2 - 1


def corpus(path):
    lines = pathlib.Path(path).read_text().lower().splitlines()
    text = " ".join([l.lstrip("> ") for l in lines if l.startswith(">")] or lines)
    return re.sub(r"\s+", " ", re.sub(f"[^{re.escape(VOCAB)}]", " ", text)).strip()


def active(context):
    return [d * len(VOCAB) + VOCAB.index(c) for d, c in enumerate(reversed(context[-BACK:])) if c in VOCAB]


def train(text, steps=30000, batch=128, seed=0):
    rng = np.random.default_rng(seed)
    X = np.zeros((len(text), BACK * len(VOCAB)))
    y = np.array([VOCAB.index(c) for c in text])
    for i in range(len(text)):
        X[i, active(text[:i])] = 1
    p = [rng.normal(0, 2, (X.shape[1], HIDDEN)), rng.normal(0, 1, HIDDEN),
         rng.normal(0, 2, (HIDDEN, BITS)), np.zeros(BITS)]
    m, v = [0 * a for a in p], [0 * a for a in p]
    weight = np.ones(len(X))
    for step in range(1, steps + 1):
        if step % 500 == 0:  # drill the letters it still gets wrong
            q = [np.clip(np.round(a), -WMAX, WMAX) for a in p]
            out = ((X @ q[0] + q[1]) > 0) @ q[2] + q[3]
            wrong = DECODE[(out > 0) @ (1 << np.arange(BITS)[::-1])] != y
            if not wrong.any():
                return [a.astype(int) for a in q]
            weight = 1 + (weight - 1) * 0.7 + 8 * wrong
        i = rng.choice(len(X), batch, p=weight / weight.sum())
        q = [np.clip(np.round(a), -WMAX, WMAX) for a in p]
        pre = X[i] @ q[0] + q[1]
        h = (pre > 0).astype(float)
        out = h @ q[2] + q[3]
        soft = np.tanh(out / 8)
        logits = soft @ CODES.T
        probs = np.exp(logits - logits.max(1, keepdims=True))
        probs /= probs.sum(1, keepdims=True)
        probs[np.arange(batch), y[i]] -= 1
        d = (probs / batch) @ CODES * (1 - soft**2) / 8
        dh = (d @ q[2].T) * (np.abs(pre) < 10) / 8
        grads = [X[i].T @ dh, dh.sum(0), h.T @ d, d.sum(0)]
        rate = 0.15 * (1 - 0.85 * step / steps)
        for k, g in enumerate(grads):
            m[k] = 0.9 * m[k] + 0.1 * g
            v[k] = 0.99 * v[k] + 0.01 * g * g
            p[k] = np.clip(p[k] - rate * m[k] / (np.sqrt(v[k]) + 1e-8), -WMAX, WMAX)
    return [np.clip(np.round(a), -WMAX, WMAX).astype(int) for a in p]


def clamp(n):
    return max(-LIMIT, min(LIMIT, n))


DECODE = np.argmax(PATTERNS @ CODES.T, axis=1)


def predict(net, context):
    w1, b1, w2, b2 = net
    h = [clamp(int(b)) for b in b1]
    for f in active(context):  # nearest character first, like the font
        h = [clamp(v + int(w1[f, j])) for j, v in enumerate(h)]
    out = [clamp(int(b)) for b in b2]
    for j, v in enumerate(h):
        if v > 0:
            out = [clamp(o + int(w2[j, k])) for k, o in enumerate(out)]
    return VOCAB[DECODE[int("".join("1" if o > 0 else "0" for o in out), 2)]]


def generate(net, prompt, count):
    for _ in range(count):
        prompt += predict(net, prompt)
    return prompt


def build(net):
    w1, b1, w2, b2 = net
    lab = Lab()
    cmap = lab.cmap
    ghost = {c: lab.glyph(f"ghost.{cmap[ord(c)]}", 0, component=cmap[ord(c)], color=0) for c in VOCAB}
    values = [lab.glyph(f"v{n}", 0) for n in range(2 * LIMIT + 1)]
    val = lambda n: values[clamp(n) + LIMIT]
    empty, flag = lab.glyph("empty", 0), lab.glyph("flag", 0)
    carriers = [lab.glyph(f"carry{i}", 0) for i in range(len(VOCAB))]
    off = [lab.glyph(f"off{j}", 0) for j in range(HIDDEN)]
    on = [lab.glyph(f"on{j}", 0) for j in range(HIDDEN)]
    bit = [lab.glyph("bit0", 0), lab.glyph("bit1", 0)]
    tilde = cmap[ord("~")]

    def cls(glyphs):
        return "[" + " ".join(glyphs) + "]"

    letter = {c: sorted({cmap[ord(c)], cmap[ord(c.upper())], ghost[c]}) for c in VOCAB}
    code = [f"@v = {cls(values)};", f"@any = {cls(sorted({g for gs in letter.values() for g in gs}))};"]
    program = []

    def lookup(name, lines, runs=True):
        code.append(f"lookup {name} {{ {' '.join(lines)} }} {name};")
        if runs:
            program.append(name)

    for w in sorted({int(x) for x in np.concatenate([w1.ravel(), w2.ravel()]) if x}):
        lookup(f"add{w + 20}", [f"sub @v by {cls(val(n + w) for n in range(-LIMIT, LIMIT + 1))};"], runs=False)
    for i in range(len(VOCAB)):
        lookup(f"take{i}", [f"sub {cls([empty, *carriers])} by {carriers[i]};"], runs=False)
    lookup("clear", [f"sub {cls(carriers)} by {empty};"], runs=False)

    # Registers: carrier, hidden neurons, flag, output bits.
    registers = [empty] + [val(int(b)) for b in b1] + [flag] + [val(int(b)) for b in b2]
    lookup("spawn", [f"sub {tilde} by {' '.join(registers)};"], runs=False)
    # A register right before a "~" means an earlier "~" is still being computed.
    lookup("start", [f"ignore sub {tilde} {tilde}';", f"ignore sub @v {tilde}';", f"sub {tilde}' lookup spawn;"])

    for d in range(BACK):
        lookup(f"reset{d}", [f"sub {cls(carriers)}' lookup clear;"])
        for i, c in enumerate(VOCAB):
            lookup(f"load{d}_{i}", [f"sub {cls(letter[c])} {'@any ' * d}{empty}' lookup take{i};"])
        lookup(f"feed{d}", [
            f"sub {carriers[i]} {'@v ' * j}@v' lookup add{int(w1[d * len(VOCAB) + i, j]) + 20};"
            for i in range(len(VOCAB)) for j in range(HIDDEN) if w1[d * len(VOCAB) + i, j]
        ])
    for j in range(HIDDEN):
        lookup(f"squash{j}", [f"sub @v by {cls([off[j]] * (LIMIT + 1) + [on[j]] * LIMIT)};"], runs=False)
    lookup("activate", [f"sub @v' lookup squash{j} {'@v ' * (HIDDEN - 1 - j)}{flag};" for j in range(HIDDEN)])
    for j in range(HIDDEN):
        others = cls(g for k in range(HIDDEN) if k != j for g in (on[k], off[k]))
        others = cls([*others[1:-1].split(), off[j]])
        lines = [
            f"sub {on[j]} {(others + ' ') * (HIDDEN - 1 - j)}{flag} {'@v ' * k}@v' lookup add{int(w2[j, k]) + 20};"
            for k in range(BITS) if w2[j, k]
        ]
        if lines:
            lookup(f"out{j}", lines)
    # Only the output neurons are still numbers here; their signs are the letter's code.
    lookup("bits", [f"sub @v by {cls([bit[0]] * (LIMIT + 1) + [bit[1]] * LIMIT)};"])
    for i, c in enumerate(VOCAB):
        lookup(f"emit{i}", [f"sub {flag} by {ghost[c]};"], runs=False)
    lookup("decode", [
        f"sub {flag}' lookup emit{DECODE[p]} {' '.join(bit[(p >> (BITS - 1 - k)) & 1] for k in range(BITS))};"
        for p in range(2**BITS)
    ])
    lookup("drop", [f"sub {cls([empty, *carriers, *off, *on, *bit])} by NULL;"])
    code.append("feature calt { " + " ".join(f"lookup {n};" for n in program) + " } calt;")
    data = lab.compile("\n".join(code), "NeuralWriter", repeat=STEPS)
    back = {g: c for c, g in ghost.items()} | {cmap[ord(c)]: c for c in VOCAB} | {tilde: "~"}
    return data, back


if __name__ == "__main__":
    text = corpus(sys.argv[1])
    start = time.time()
    net = train(text)
    hits = np.mean([predict(net, text[:i]) == text[i] for i in range(len(text))])
    print(f"{len(text)} characters, trained in {time.time() - start:.0f}s, next-letter accuracy {hits:.1%}")
    start = time.time()
    data, back = build(net)
    print(f"{len(data) // 1024} KB, compiled in {time.time() - start:.0f}s")
    shape = shaper(data)
    # HarfBuzz budgets its work by text length, so a long run of "~" needs text before it.
    pad = "this first part gives the font room to think. "
    for prompt in ["hello, ", "there is ", "each time ", "i learned ", "fonts were "]:
        for lead in ["", pad]:
            full = lead + prompt
            start = time.time()
            try:
                got = "".join(back.get(g, "?") for g in shape(full + "~" * STEPS))[len(lead):]
            except MemoryError:
                print(f"lead={len(lead)} {prompt!r}: work budget exceeded")
                continue
            same = got == generate(net, full, STEPS)[len(lead):]
            print(f"lead={len(lead)} {got!r}  matches python: {same}  {1000 * (time.time() - start):.0f}ms")
