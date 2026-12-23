"""Draw a digit as 35 pixels (# and .), type =, and a neural network in the font names it."""

import numpy as np

from fontlab import Lab, shaper
from mlp import compile_network, predict, train

SHAPES = [
    ".###. #...# #..## #.#.# ##..# #...# .###.", "..#.. .##.. ..#.. ..#.. ..#.. ..#.. .###.",
    ".###. #...# ....# ...#. ..#.. .#... #####", "##### ...#. ..#.. ...#. ....# #...# .###.",
    "...#. ..##. .#.#. #..#. ##### ...#. ...#.", "##### #.... ####. ....# ....# #...# .###.",
    "..##. .#... #.... ####. #...# #...# .###.", "##### ....# ...#. ..#.. .#... .#... .#...",
    ".###. #...# #...# .###. #...# #...# .###.", ".###. #...# #...# .#### ....# ...#. .##..",
]
CLEAN = np.array([[c == "#" for c in s.replace(" ", "")] for s in SHAPES], float)


def noisy(count, flips, seed):
    rng = np.random.default_rng(seed)
    y = rng.integers(0, 10, count)
    X = CLEAN[y].copy()
    for row in X:
        k = rng.integers(0, flips + 1)
        at = rng.choice(35, k, replace=False)
        row[at] = 1 - row[at]
    return X, y


if __name__ == "__main__":
    X, y = noisy(60000, 4, 1)
    net = train(X, y, hidden=20, classes=10)
    test, truth = noisy(2000, 3, 99)
    guesses = [predict(net, np.flatnonzero(x)) for x in test]
    print(f"network accuracy with up to 3 flipped pixels: {np.mean(np.array(guesses) == truth):.1%}")

    lab = Lab()
    on_pixel, off_pixel = lab.cmap[ord("#")], lab.cmap[ord(".")]

    def square(filled):
        def draw(pen):
            def box(a, b, c, d, hole=False):
                points = [(a, b), (a, d), (c, d), (c, b)]
                if hole:
                    points.reverse()
                pen.moveTo(points[0])
                for point in points[1:]:
                    pen.lineTo(point)
                pen.closePath()
            box(60, 0, 560, 500)
            if not filled:
                box(100, 40, 520, 460, hole=True)
        return draw

    px1, px0 = lab.glyph("px1", 620, square(True)), lab.glyph("px0", 620, square(False))
    winners = [lab.glyph(f"win.{d}", 0, component=lab.cmap[ord(str(d))], color=0) for d in range(10)]
    pixel = f"[{px1} {px0}]"
    features = [f"{px1} {(pixel + ' ') * (34 - i)}equal" for i in range(35)]
    # Pixels are typed as # and . and first turned into squares.
    prelude = (f"lookup squares {{ sub {on_pixel} by {px1}; sub {off_pixel} by {px0}; }} squares;\n"
               "feature calt { lookup squares; } calt;\n")
    body = compile_network(lab, net, features, ["sub equal equal' lookup {spawn};"], winners, "equal")
    # "=" stays visible: it is doubled first, and the second copy becomes the registers.
    prelude += "lookup twice { sub equal by equal equal; } twice;\n"
    body = body.replace("feature calt { ", "feature calt { lookup double; ")
    prelude += f"lookup double {{ sub {(pixel + ' ') * 4}equal' lookup twice; }} double;\n"
    data = lab.compile(prelude + body, "NeuralDigits")

    shape = shaper(data)
    wrong = 0
    for x, want in zip(test[:600], guesses[:600]):
        out = shape("".join("#" if v else "." for v in x) + "=")
        got = out[-1]
        wrong += got != f"win.{want}" or len(out) != 37
    print(f"{len(data) // 1024} KB; font agrees with the Python network on {600 - wrong}/600 images")
    print("sample output:", shape("".join("#" if v else "." for v in CLEAN[7]) + "=")[-3:])
