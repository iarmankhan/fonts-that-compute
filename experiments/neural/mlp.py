"""A binary-hidden-layer network with small integer weights, and its compiler to OpenType.

Inside the font every neuron is a glyph, and which glyph it is encodes its current value.
Adding a weight is a substitution. Argmax is a countdown from the highest value.
"""

import numpy as np

LIMIT = 63  # register range is -LIMIT..LIMIT


def train(X, y, hidden, classes, steps=4000, wmax=7, seed=0, batch=128):
    rng = np.random.default_rng(seed)
    p = [rng.normal(0, 2.0, (X.shape[1], hidden)), rng.normal(0, 1, hidden),
         rng.normal(0, 2.0, (hidden, classes)), np.zeros(classes)]
    m, v = [0 * a for a in p], [0 * a for a in p]
    for step in range(1, steps + 1):
        i = rng.integers(0, len(X), batch)
        q = [np.clip(np.round(a), -wmax, wmax) for a in p]
        pre = X[i] @ q[0] + q[1]
        h = (pre > 0).astype(float)
        logits = (h @ q[2] + q[3]) / 4.0
        probs = np.exp(logits - logits.max(1, keepdims=True))
        probs /= probs.sum(1, keepdims=True)
        probs[np.arange(batch), y[i]] -= 1
        d = probs / batch / 4.0
        dh = (d @ q[2].T) * (np.abs(pre) < 10) / 8.0
        grads = [X[i].T @ dh, dh.sum(0), h.T @ d, d.sum(0)]
        rate = 0.15 * (1 - 0.8 * step / steps)
        for k, g in enumerate(grads):
            m[k] = 0.9 * m[k] + 0.1 * g
            v[k] = 0.99 * v[k] + 0.01 * g * g
            p[k] = np.clip(p[k] - rate * m[k] / (np.sqrt(v[k]) + 1e-8), -wmax, wmax)
    return [np.clip(np.round(a), -wmax, wmax).astype(int) for a in p]


def _add(value, weight):
    return max(-LIMIT, min(LIMIT, value + weight))


def predict(net, active):
    """Reference forward pass, saturating in the same order the font does."""
    w1, b1, w2, b2 = net
    h = [_add(0, int(b)) for b in b1]
    for f in sorted(active):
        h = [_add(v, int(w1[f, j])) for j, v in enumerate(h)]
    out = [_add(0, int(b)) for b in b2]
    for j, v in enumerate(h):
        if v > 0:
            out = [_add(o, int(w2[j, c])) for c, o in enumerate(out)]
    return int(np.argmax(out))


def compile_network(lab, net, features, trigger_rules, winners, context, groups=None):
    """Return feature code for one forward pass.

    features[f] is (backtrack classes) that switch input f on; `trigger_rules` start with the
    marked trigger; winners[c] is the glyph that class c ends up as; `context` is unused glyph-free glue.
    """
    w1, b1, w2, b2 = net
    hidden, classes = len(b1), len(b2)
    values = [lab.glyph(f"v{n + LIMIT}", 0) for n in range(-LIMIT, LIMIT + 1)]
    on, off, flag = lab.glyph("on", 0), lab.glyph("off", 0), lab.glyph("flag", 0)
    val = lambda n: values[n + LIMIT]
    code = [f"@v = [{' '.join(values)}];", "@h = [on off];"]
    used = sorted({int(x) for x in np.concatenate([w1.ravel(), w2.ravel()]) if x})
    for w in used:
        shifted = " ".join(val(_add(n, w)) for n in range(-LIMIT, LIMIT + 1))
        code.append(f"lookup add{w + 20} {{ sub @v by [{shifted}]; }} add{w + 20};")

    program = []

    def lookup(name, lines):
        if lines:
            code.append(f"lookup {name} {{ {' '.join(lines)} }} {name};")
            program.append(name)

    # Lay out the registers: hidden neurons, winner flag, output neurons.
    registers = [val(_add(0, int(b))) for b in b1] + [flag] + [val(_add(0, int(b))) for b in b2]
    code.append(f"lookup spawn {{ sub {context} by {' '.join(registers)}; }} spawn;")
    lookup("start", [rule.format(spawn="spawn") for rule in trigger_rules])

    # Inputs that can never be on together (one letter per position) share a lookup.
    for g, group in enumerate(groups or [[f] for f in range(len(features))]):
        lookup(f"in{g}", [
            f"sub {features[f]} {'@v ' * j}@v' lookup add{int(w1[f, j]) + 20};"
            for f in group for j in range(hidden) if w1[f, j]
        ])
    squash = " ".join(on if n > 0 else off for n in range(-LIMIT, LIMIT + 1))
    code.append(f"lookup squash {{ sub @v by [{squash}]; }} squash;")
    lookup("activate", [f"sub @v' lookup squash {'@v ' * (hidden - 1 - j)}flag;" for j in range(hidden)])
    for j in range(hidden):
        lookup(f"out{j}", [
            f"sub on {'@h ' * (hidden - 1 - j)}flag {'@v ' * c}@v' lookup add{int(w2[j, c]) + 20};"
            for c in range(classes) if w2[j, c]
        ])
    for c in range(classes):
        code.append(f"lookup win{c} {{ sub flag by {winners[c]}; }} win{c};")
    # One lookup is a whole argmax: rules are tried from the highest value down, first match wins.
    lookup("argmax", [
        f"sub flag' lookup win{c} {'@v ' * c}{val(n)};"
        for n in range(LIMIT, -LIMIT - 1, -1) for c in range(classes)
    ])
    code.append("lookup drop { sub [@v on off] by NULL; } drop;")
    program.append("drop")
    code.append("feature calt { " + " ".join(f"lookup {n};" for n in program) + " } calt;")
    return "\n".join(code)
