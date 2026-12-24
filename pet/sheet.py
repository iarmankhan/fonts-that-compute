"""Draws every pose to one HTML page, for looking at while designing."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import creature as c
from palette import BASE

def svg(layers, w, size=150):
    out = [f'<svg viewBox="-150 -1400 {w+350} 1720" height="{size*1.72}">', '<path d="M-150 0H4000" stroke="#0002" stroke-width="6"/>']
    for color, contours, _ in layers:
        d = "".join("M%.0f %.0f" % (k[0][0][0], -k[0][0][1]) + "".join("C%.0f %.0f %.0f %.0f %.0f %.0f" % tuple(v for p in s[1:] for v in (p[0], -p[1])) for s in k) + "Z" for k in contours)
        out.append(f'<path fill="{BASE.get(color, "#111")}" d="{d}"/>')
    return "".join(out) + "</svg>"

def cell(stage, tier, mood, hat=None, life=0, blink=0):
    layers, w, a = c.pet(stage, tier, mood, life, blink)
    if hat: layers = layers + c.hat(hat, a, life)
    return f'<div>{svg(layers, w, S)}<br>{stage} {tier} {mood}</div>'

S = 130
h = ['<body style="background:#fff7e8;font:12px sans-serif"><style>div{display:inline-block;text-align:center}</style>']
h += [cell(s, 0, "smile") for s in c.STAGES] + ["<br>"]
h += [cell("grown", 0, m) for m in c.MOODS] + ["<br>"]
h += [cell("grown", t, "chew") for t in range(5)] + [cell("baby", t, "chomp") for t in range(5)] + ["<br>"]
h += [cell("elder", 0, m) for m in ("chomp", "smile", "sleep", "love")] + [cell("kid", 1, "smile", x) for x in c.HATS] + [cell("baby", 0, "hello", "party"), cell("kid", 0, "smile", None, 1), cell("kid", 0, "smile", None, 0, 1)]
pathlib.Path(sys.argv[1]).write_text("".join(h))
