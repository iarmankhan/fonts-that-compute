"""Comma, drawn in code: ears are closing quotes, the tail is a comma.

pet(stage, tier, mood, life, blink) returns flat colour layers. Every drawing with the same
stage, tier and mood has the same points in the same order for any `life` and `blink`, so the
font can turn those two numbers into variation axes.
"""

from math import atan2, cos, hypot, pi, radians, sin

STAGES = ["egg", "crack", "baby", "kid", "grown", "elder"]
TIERS = 5
MOODS = [
    "chomp", "chew", "smile", "blep", "drowsy", "nap", "sleep", "jump", "jump2", "curious", "loud", "loud2",
    "love", "sad", "laugh", "drool", "fire", "cool", "sick", "hello", "bliss",
    "happy", "excited", "proud", "shy", "surprised", "scared", "nervous", "bored", "confused", "angry",
]
HATS = ["crown", "party", "flower"]

K = 0.5522847498
SCALE = 1.24  # of the numbers below, in font units (1000 to the em)
Seg = tuple  # four points of a cubic


# --- geometry -------------------------------------------------------------------------------

def smooth(points, tension=1.0):
    """A closed curve through the points."""
    n, out = len(points), []
    for i in range(n):
        a, b, c, d = (points[(i + j) % n] for j in (-1, 0, 1, 2))
        k = tension / 6
        out.append((b, (b[0] + (c[0] - a[0]) * k, b[1] + (c[1] - a[1]) * k),
                    (c[0] - (d[0] - b[0]) * k, c[1] - (d[1] - b[1]) * k), c))
    return out


def polygon(points):
    out = []
    for i, a in enumerate(points):
        b = points[(i + 1) % len(points)]
        out.append((a, (a[0] + (b[0] - a[0]) / 3, a[1] + (b[1] - a[1]) / 3),
                    (a[0] + (b[0] - a[0]) * 2 / 3, a[1] + (b[1] - a[1]) * 2 / 3), b))
    return out


def ellipse(x, y, rx, ry, turn=0):
    raw = []
    corners = [(1, 0), (0, 1), (-1, 0), (0, -1)]
    for i in range(4):
        (ax, ay), (bx, by) = corners[i], corners[(i + 1) % 4]
        raw.append(((ax, ay), (ax + bx * K, ay + by * K), (bx + ax * K, by + ay * K), (bx, by)))
    c, s = cos(radians(turn)), sin(radians(turn))
    return [tuple((x + px * rx * c - py * ry * s, y + px * rx * s + py * ry * c) for px, py in seg) for seg in raw]


def stroke(points, widths, steps=6):
    """A round-ended stroke along a quadratic curve. widths(t) is the half width."""
    (x0, y0), (x1, y1), (x2, y2) = points
    left, right = [], []
    for i in range(steps + 1):
        t = i / steps
        x = (1 - t) ** 2 * x0 + 2 * t * (1 - t) * x1 + t * t * x2
        y = (1 - t) ** 2 * y0 + 2 * t * (1 - t) * y1 + t * t * y2
        dx = 2 * (1 - t) * (x1 - x0) + 2 * t * (x2 - x1)
        dy = 2 * (1 - t) * (y1 - y0) + 2 * t * (y2 - y1)
        size = hypot(dx, dy) or 1
        dx, dy, w = dx / size, dy / size, widths(t)
        left.append((x - dy * w, y + dx * w))
        right.append((x + dy * w, y - dx * w))
        if i == 0:
            start = (x - dx * w, y - dy * w)
        if i == steps:
            end = (x + dx * w, y + dy * w)
    return smooth([start, *right, end, *reversed(left)])


def line(points, w):
    return stroke(points, lambda t: w)


def comma(x, y, length, ball, root, angle, bend):
    """The shape ears and tail are made of: a ball at the tip and a stem that thins towards the root."""
    a = radians(angle)
    tip = (x + cos(a) * length, y + sin(a) * length)
    mid = (x + cos(a) * length * 0.5 - sin(a) * bend, y + sin(a) * length * 0.5 + cos(a) * bend)
    return [stroke([(x, y), mid, tip], lambda t: root + (ball * 0.9 - root) * t ** 1.8, 6), ellipse(*tip, ball, ball)]


def heart(x, y, s):
    def p(px, py):
        return (x + px * s, y + py * s)
    half = [((0, -1), (0.35, -0.65), (1.05, -0.2), (1.05, 0.35)), ((1.05, 0.35), (1.05, 0.95), (0.25, 1.05), (0, 0.45))]
    out = [tuple(p(*q) for q in seg) for seg in half]
    return out + [tuple(p(-q[0], q[1]) for q in reversed(seg)) for seg in reversed(half)]


def drop(x, y, s):
    return smooth([(x, y + s * 1.5), (x + s * 0.55, y + s * 0.45), (x + s * 0.85, y - s * 0.3), (x, y - s),
                   (x - s * 0.85, y - s * 0.3), (x - s * 0.55, y + s * 0.45)])


def zed(x, y, s, turn=10):
    t = 0.34
    pts = [(-1, 1), (1, 1), (1, 1 - t * 1.3), (-0.3, -1 + t), (1, -1 + t), (1, -1), (-1, -1), (-1, -1 + t * 1.3), (0.3, 1 - t), (-1, 1 - t)]
    c, n = cos(radians(turn)), sin(radians(turn))
    return polygon([(x + (px * c - py * n) * s, y + (px * n + py * c) * s) for px, py in pts])


def star(x, y, s, turn=0):
    return polygon([(x + s * k * sin(radians(turn + i * 36)), y + s * k * cos(radians(turn + i * 36))) for i in range(10) for k in (0.5 if i % 2 else 1,)])


def question(x, y, s=1.0, turn=0):
    c, n = cos(radians(turn)) * s, sin(radians(turn)) * s
    at = lambda *points: [(x + px * c - py * n, y + px * n + py * c) for px, py in points]
    return (line(at((-46, 62), (-40, 122), (8, 122)), 18 * s), line(at((8, 122), (56, 122), (50, 66)), 18 * s),
            line(at((50, 66), (44, 26), (4, -14)), 18 * s), ellipse(*at((2, -78))[0], 23 * s, 23 * s))


# --- the drawing surface --------------------------------------------------------------------

class Sheet:
    def __init__(self):
        self.layers = []  # (colour, contours, part of the silhouette?)
        self.matrix = (1, 0, 0, 1, 0, 0)
        self.turn = 0

    def put(self, color, *contours, solid=True, soft=False):
        """soft shapes squash with the body. The rest only move and turn, so poses can share their outlines."""
        a, b, c, d, e, f = self.matrix
        if not soft:
            at = [p for contour in contours for p, *_ in contour]
            x, y = (sum(p[i] for p in at) / len(at) for i in (0, 1))
            turn = cos(self.turn), sin(self.turn)
            e, f = a * x + c * y + e, b * x + d * y + f
            a, b, c, d = turn[0], turn[1], -turn[1], turn[0]
            e, f = e - a * x - c * y, f - b * x - d * y
        moved = [[tuple((a * x + c * y + e, b * x + d * y + f) for x, y in seg) for seg in contour] for contour in contours]
        self.layers.append((color, moved, solid))

    def pose(self, dy=0, turn=0, sx=1, sy=1, dx=0, pivot=0):
        self.turn = radians(turn)
        c, s = cos(self.turn), sin(self.turn)
        self.matrix = (sx * c, sx * s, -sy * s, sy * c, dx + pivot * s, dy + pivot * (1 - c))


# --- anatomy --------------------------------------------------------------------------------

BODY = {  # height, head half width, belly half width, ear length, tail length, eye size
    "baby": (500, 262, 272, 92, 70, 1.0),
    "kid": (640, 296, 312, 196, 190, 1.06),
    "grown": (760, 322, 356, 276, 300, 1.12),
    "elder": (735, 326, 380, 262, 290, 1.08),
}
HEAD_GROWS = [1, 1.1, 1.24, 1.4, 1.6]
BELLY_GROWS = [1, 1.18, 1.42, 1.72, 2.08]
TALLER = [1, 1, 1.03, 1.08, 1.16]

# mood -> eyes, mouth, arms, ears, pose
LOOK = {
    "chomp": ("open", "chomp", "reach", "perk", dict(turn=5, sy=1.03, sx=0.99)),
    "chew": ("happy", "chew", "hold", "perk", dict(sy=0.94, sx=1.045)),
    "smile": ("open", "smile", "rest", "perk", {}),
    "blep": ("open", "blep", "rest", "perk", dict(turn=3)),
    "drowsy": ("half", "small", "rest", "droop", {}),
    "nap": ("closed", "small", "rest", "droop", dict(sy=0.95, sx=1.03)),
    "sleep": ("closed", "snore", "rest", "flop", dict(sy=0.86, sx=1.08)),
    "jump": ("wide", "gasp", "up", "up", dict(dy=190, sy=1.06, sx=0.97)),
    "jump2": ("squeeze", "laugh", "up", "up", dict(dy=330, sy=1.0, sx=1.0, turn=-7)),
    "curious": ("look", "o", "chin", "cock", dict(turn=9)),
    "loud": ("squeeze", "grit", "ears", "flat", dict(sy=0.92, sx=1.04, turn=-4)),
    "loud2": ("squeeze", "gasp", "ears", "flat", dict(sy=0.97, sx=1.01, turn=5)),
    "love": ("heart", "grin", "clasp", "perk", {}),
    "sad": ("teary", "frown", "rest", "flop", dict(sy=0.95, sx=1.02)),
    "laugh": ("happy", "laugh", "belly", "up", dict(turn=-6)),
    "drool": ("star", "drool", "clasp", "up", dict(turn=3)),
    "fire": ("squeeze", "roar", "back", "back", dict(turn=5)),
    "cool": ("shades", "smirk", "rest", "perk", dict(turn=-3)),
    "sick": ("dizzy", "wave", "belly", "flop", dict(sy=0.95, sx=1.02)),
    "hello": ("open", "grin", "wave", "perk", dict(turn=-4)),
    "bliss": ("closedup", "smile", "clasp", "droop", dict(sy=0.97, sx=1.02)),
    # feelings people type about themselves
    "happy": ("closedup", "beam", "dance", "up", dict(turn=9)),
    "excited": ("starry", "laugh", "up", "up", dict(dy=150, sy=1.05, sx=0.98)),
    "proud": ("smug", "smirk", "hips", "up", dict(sy=1.08, sx=0.98, turn=-5)),
    "shy": ("open", "wobble", "cover", "droop", dict(sy=0.94, sx=1.02, turn=5)),
    "surprised": ("wide", "oh", "cheeks", "spike", dict(sy=1.1, sx=0.93)),
    "scared": ("tiny", "quake", "chatter", "flop", dict(sy=0.88, sx=0.95)),
    "nervous": ("shifty", "grimace", "fidget", "droop", dict(sx=0.97)),
    "bored": ("dull", "flat", "prop", "flop", dict(sy=0.8, sx=1.12, turn=6)),
    "confused": ("uneven", "skew", "scratch", "split", dict(turn=-9)),
    "angry": ("glare", "snarl", "hips", "horns", dict(sy=0.95, sx=1.05)),
}
EARS = {  # angle and bend of the back ear (right) and the front ear (left), measured from upright
    "perk": (-34, -4), "up": (-16, 8), "droop": (-66, 48), "flop": (-112, 112), "flat": (-84, 84),
    "cock": (-20, 78), "back": (-62, -40), "spike": (-4, 4), "split": (-108, 4), "horns": (-46, 46),
}


def egg(sheet, cracked, life):
    sheet.pose(turn=(-5 if cracked else -3) + life * 9, sy=1 - life * 0.02)
    body = smooth([(0, 560), (150, 490), (232, 270), (205, 80), (0, -22), (-205, 80), (-232, 270), (-150, 490)])
    sheet.put("shell", body, soft=True)
    sheet.put("spot", ellipse(118, 150, 50, 42), ellipse(-62 if not cracked else -128, 392 if not cracked else 86, 34, 30), ellipse(70, 452, 32, 24), ellipse(-20, 70, 30, 22), solid=False)
    if not cracked:
        sheet.put("white", ellipse(-150, 268, 20, 52, -14), solid=False)
        return
    # A window in the shell with someone looking out
    hole = [(-196, 330), (-150, 372), (-108, 338), (-54, 386), (0, 344), (58, 384), (104, 334), (150, 356), (172, 276),
            (128, 200), (74, 226), (18, 172), (-40, 218), (-92, 176), (-142, 220), (-190, 214)]
    sheet.put("mouth", polygon(hole), solid=False)
    for x in (-88, 34):
        sheet.put("white", ellipse(x, 278, 38, 42), solid=False)
        sheet.put("ink", ellipse(x - 8, 278, 25, 32), solid=False)
        sheet.put("white", ellipse(x - 16, 292, 10, 11), solid=False)


def pet(stage, tier, mood, life=0.0, blink=0.0):
    """Returns (layers, advance width, where a hat goes)."""
    sheet = Sheet()
    if stage in ("egg", "crack"):
        egg(sheet, stage == "crack", life)
        return finish(sheet, -236, 236, (0, 545, 0, 0.62))

    h, hw, bw, ear, tail, eye = BODY[stage]
    baby, elder = stage == "baby", stage == "elder"
    h, hw, bw = h * TALLER[tier], hw * HEAD_GROWS[tier], bw * BELLY_GROWS[tier]
    eyes, mouth, arms, ears, pose = LOOK[mood]
    face = 1 if mood != "fire" else -1  # fire is the only time it turns away from the text
    pose = dict(sx=1, sy=1, dy=0, turn=0) | pose
    if tier >= 3:
        pose["turn"] *= 0.5
    pose["sx"] *= 1 + life * 0.022
    pose["sy"] *= 1 - life * 0.04
    if mood in ("jump", "jump2"):
        pose["dy"] += life * 60
    if mood in ("laugh", "hello"):
        pose["turn"] += life * 6
    if mood == "excited":
        pose["dy"] += life * 110
    if mood == "happy":
        pose["turn"] -= life * 16
    if mood in ("scared", "angry"):  # trembling
        pose["dx"] = life * 16
    pose["turn"] *= face
    sheet.pose(**pose)
    fur, shade = {"fire": ("hot", "hotshade"), "sick": ("green", "greenshade"), "angry": ("hot", "hotshade"), "scared": ("pale", "paleshade")}.get(mood, ("fur", "shade"))
    if elder and fur == "fur":
        fur, shade = "oldfur", "oldshade"
    small = 0.8 if baby else 1.0

    # Tail: a comma, tip in cream
    tx, ty = face * (bw - BODY[stage][2] * 0.28), h * 0.17
    lift = {"droop": -26, "flop": -34, "up": 14, "flat": -30, "spike": 34, "horns": 22}.get(ears, 0) + life * 13
    angle = 38 + lift
    length = tail + BODY[stage][2] * 0.28
    ball = 34 + tail * 0.2
    if face < 0:
        angle = 180 - angle
    sheet.put(shade, *comma(tx, ty, length, ball, ball * 0.5, angle, -face * tail * 0.4))
    if not baby:
        a = radians(angle)
        sheet.put("cream", ellipse(tx + cos(a) * length, ty + sin(a) * length, ball * 0.6, ball * 0.6))

    # Ears: closing quotes
    back, front = EARS[ears]
    sway = life * 7
    for side, tilt, layer in ((1, back - sway, 0), (-1, front + sway, 1)):
        a = 90 + tilt * face
        x, y = side * face * hw * 0.5, h * 0.86
        size = ear + BODY[stage][0] * 0.08
        r = 42 + ear * 0.13
        hangs = ears in ("flop", "flat", "droop")
        bend = (side if hangs else 1) * face * size * 0.24
        sheet.put(fur, *comma(x, y, size, r, r * 0.55, a, bend))
        t = radians(a)
        if side < 0:
            ear_left = min(0, x + cos(t) * size - r)
        if not baby:
            sheet.put(shade, ellipse(x + cos(t) * size, y + sin(t) * size, r * 0.58, r * 0.58))

    # Feet, then the one-piece body
    lifted = mood in ("jump", "jump2", "excited")
    for side in (-1, 1):
        fx = side * bw * 0.44 - face * bw * 0.08
        sheet.put(shade, ellipse(fx, -34 if lifted else 8, 82 * small, (62 if lifted else 40) * small, side * 14 if lifted else 0))
    chew = mood == "chew"
    top, puff = 0.985, 1.1 if chew else 1.0
    upper, middle = max(hw * 0.97, bw * 0.8), max(hw * puff, bw * 0.985)
    sheet.put(fur, smooth([
        (0, h * top), (hw * 0.6, h * 0.915), (upper, h * 0.69), (middle, h * 0.42), (bw, h * 0.21), (bw * 0.7, h * 0.025),
        (0, 0), (-bw * 0.7, h * 0.025), (-bw, h * 0.21), (-middle, h * 0.42), (-upper, h * 0.69), (-hw * 0.6, h * 0.915)]), soft=True)
    sheet.put("cream", ellipse(-face * bw * 0.1, h * 0.215, bw * 0.62, h * 0.2), solid=False, soft=True)
    if tier >= 3:  # a belly button, once there is enough belly
        cx = -face * bw * 0.1
        sheet.put("creamshade", line([(cx - 20, h * 0.2), (cx, h * 0.17), (cx + 20, h * 0.2)], 9), solid=False)

    draw_face(sheet, eyes, mouth, face, h, hw, eye, baby, elder, life, blink, fur)
    draw_arms(sheet, arms, shade, face, h, hw, bw, small, life)
    draw_extras(sheet, mood, face, h, hw, bw, baby, life)
    a, b, c, d, e, f = sheet.matrix
    if baby:  # still wearing the top of the egg
        y = h * (0.88 if eyes in ("tiny", "shifty", "uneven", "wide") and mood != "jump" else 0.8)
        rim = hw * 0.93
        sheet.put("shell", smooth_then_zigzag(rim, y, h * 0.31))
        sheet.put("spot", ellipse(rim * 0.42, y + h * 0.13, 34, 26, -20), ellipse(-rim * 0.36, y + h * 0.19, 24, 19, 20), solid=False)
    crown = h * (1.09 if baby else 0.955)
    hat = (c * crown + e, d * crown + f, pose["turn"], hw / 322)
    reach = abs(tx) + cos(radians(38)) * length + ball if not baby else bw + 70
    left, right = (min(-bw, ear_left + 50), max(bw, reach)) if face > 0 else (-max(bw, reach), bw + 500)
    if mood == "chomp":  # room for the crumbs, and for leaning in
        left -= 44
    if arms in ("dance", "hips"):  # and for elbows
        left -= 70 if arms == "dance" else 40
    return finish(sheet, left * pose["sx"], right * pose["sx"], hat)


def smooth_then_zigzag(rim, y, tall):
    dome = smooth([(rim, y), (rim * 0.86, y + tall * 0.55), (0, y + tall), (-rim * 0.86, y + tall * 0.55), (-rim, y), (0, y - tall * 0.2)])[:4]
    teeth = [(-rim, y)] + [(-rim + 2 * rim * i / 8, y - (46 if i % 2 else 2)) for i in range(1, 8)] + [(rim, y)]
    return dome + polygon(teeth)[:-1]


def draw_face(sheet, eyes, mouth, face, h, hw, size, baby, elder, life, blink, fur):
    cx = -face * hw * 0.14
    ey = h * (0.56 if baby else 0.655)
    gap = hw * 0.46
    lid = 1 - blink * 0.86
    put = lambda color, *shapes: sheet.put(color, *shapes, solid=False)
    s = size

    for side in (-1, 1):  # cheeks
        put("blush", ellipse(cx + side * hw * 0.72 + (face * 8), ey - 74 * s, 50 * s, 32 * s))
    if mouth == "wobble":  # blushing hard
        for side in (-1, 1):
            x, y = cx + side * hw * 0.68, ey - 96 * s
            put("heart", ellipse(x, y, 66 * s, 40 * s))
            put("blush", *(line([(x + (i * 30 - 10) * s, y - 16 * s), (x + i * 30 * s, y), (x + (i * 30 + 10) * s, y + 16 * s)], 6 * s) for i in (-1, 0, 1)))

    def each(draw):
        for side in (-1, 1):
            draw(cx + side * gap, side)

    if eyes in ("open", "wide", "look", "half", "teary"):
        big = {"wide": 1.2, "teary": 1.12, "look": 1.08}.get(eyes, 1)
        dx, dy = {"look": (-9, 16)}.get(eyes, (0, 0))

        def draw(x, side):
            rx, ry = 45 * s * big, 60 * s * big
            if eyes == "wide":
                put("white", ellipse(x, ey, rx * 1.22, ry * 1.18 * lid))
                rx, ry = rx * 0.78, ry * 0.8
            put("ink", ellipse(x, ey + dy, rx, ry * lid))
            put("white", ellipse(x - rx * 0.32 + dx, ey + dy + ry * 0.36 * lid, rx * 0.4, ry * 0.34 * (1 - blink)),
                ellipse(x + rx * 0.36, ey + dy - ry * 0.42 * lid, rx * 0.2, ry * 0.16 * (1 - blink)))
            if eyes == "half":
                put("shade" if not elder else "oldshade", smooth([
                    (x - rx * 1.25, ey + 2), (x, ey + 6), (x + rx * 1.25, ey + 2), (x + rx, ey + ry * 1.0), (x, ey + ry * 1.3), (x - rx, ey + ry * 1.0)]))
            if eyes == "teary":
                put("tear", ellipse(x, ey - ry * 0.74, rx * 0.8, ry * 0.26))
        each(draw)
    elif eyes in ("happy", "closedup"):
        each(lambda x, side: put("ink", line([(x - 46 * s, ey - 20), (x, ey + 62 * s), (x + 46 * s, ey - 20)], 14 * s)))
    elif eyes == "closed":
        each(lambda x, side: put("ink", line([(x - 46 * s, ey + 6), (x, ey - 48 * s), (x + 46 * s, ey + 6)], 13 * s)))
    elif eyes == "squeeze":
        def draw(x, side):
            put("ink", line([(x + side * 40 * s, ey + 40 * s), (x, ey + 20 * s), (x - side * 38 * s, ey)], 13 * s),
                line([(x + side * 40 * s, ey - 40 * s), (x, ey - 20 * s), (x - side * 38 * s, ey)], 13 * s))
        each(draw)
    elif eyes == "heart":
        each(lambda x, side: put("heart", heart(x, ey, (62 + life * 9) * s)))
    elif eyes == "star":
        def draw(x, side):
            put("ink", ellipse(x, ey, 56 * s, 68 * s))
            r, q = (40 + life * 8) * s, 13 * s
            put("white", polygon([(x, ey + r), (x + q, ey + q), (x + r, ey), (x + q, ey - q), (x, ey - r), (x - q, ey - q), (x - r, ey), (x - q, ey + q)]))
        each(draw)
    elif eyes == "dizzy":
        def draw(x, side):
            r = 34 * s
            put("ink", line([(x - r, ey + r), (x, ey), (x + r, ey - r)], 13 * s), line([(x - r, ey - r), (x, ey), (x + r, ey + r)], 13 * s))
        each(draw)

    elif eyes == "starry":
        def draw(x, side):
            put("ink", star(x, ey, 90 * s, side * 6))
            put("gold", star(x, ey, (62 + life * 8) * s, side * 6))
        each(draw)
    elif eyes == "smug":
        each(lambda x, side: put("ink", line([(x - 46 * s, ey + 14 + side * 8), (x, ey - 34 * s), (x + 46 * s, ey + 14 + side * 8)], 14 * s)))
    elif eyes == "tiny":
        def draw(x, side):
            put("white", ellipse(x, ey, 64 * s, 80 * s * lid))
            put("ink", ellipse(x + 6 * s, ey - 6 * s, 15 * s, 18 * s * lid))
            put("ink", line([(x + side * 58 * s, ey + 84 * s), (x + side * 10 * s, ey + 104 * s), (x - side * 34 * s, ey + 132 * s)], 11 * s))
        each(draw)
    elif eyes == "shifty":  # looking for the way out
        def draw(x, side):
            put("white", ellipse(x, ey, 56 * s, 62 * s * lid))
            put("ink", ellipse(x + (28 - life * 56) * s, ey, 25 * s, 32 * s * lid))
            put("ink", line([(x + side * 54 * s, ey + 74 * s), (x + side * 8 * s, ey + 92 * s), (x - side * 34 * s, ey + 114 * s)], 11 * s))
        each(draw)
    elif eyes == "dull":
        def draw(x, side):
            put("white", ellipse(x, ey, 60 * s, 58 * s))
            put("ink", ellipse(x + 20 * s, ey - 14 * s, 27 * s, 34 * s))
            low = ey - blink * 40 * s
            put(fur, polygon([(x - 68 * s, low), (x + 68 * s, low), (x + 66 * s, ey + 66 * s), (x - 66 * s, ey + 66 * s)]))
            put("ink", line([(x - 62 * s, low), (x, low), (x + 62 * s, low)], 12 * s))
        each(draw)
    elif eyes == "uneven":
        x, z = cx - gap, cx + gap
        put("white", ellipse(x, ey + 6, 68 * s, 80 * s * lid))
        put("ink", ellipse(x + 10 * s, ey + 14 * s, 30 * s, 37 * s * lid))
        put("white", ellipse(z, ey, 42 * s, 44 * s * lid))
        put("ink", ellipse(z - 6 * s, ey, 18 * s, 22 * s * lid))
        put("ink", line([(x - 56 * s, ey + 100 * s), (x, ey + 150 * s), (x + 50 * s, ey + 112 * s)], 13 * s),
            line([(z - 50 * s, ey + 52 * s), (z, ey + 58 * s), (z + 52 * s, ey + 76 * s)], 13 * s))
    elif eyes == "glare":
        def draw(x, side):
            put("white", ellipse(x, ey - 4 * s, 56 * s, 58 * s))
            put("ink", ellipse(x - side * 14 * s, ey - 14 * s, 26 * s, 32 * s))
            low = -blink * 34 * s
            put(fur, polygon([(x + side * 72 * s, ey + 58 * s + low), (x - side * 60 * s, ey - 6 * s + low), (x - side * 60 * s, ey + 70 * s), (x + side * 72 * s, ey + 84 * s)]))
            put("ink", line([(x + side * 78 * s, ey + 74 * s + low), (x + side * 8 * s, ey + 36 * s + low), (x - side * 56 * s, ey - 2 * s + low)], 19 * s))
        each(draw)

    my = ey - 78 * s
    if mouth == "smile":
        put("ink", line([(cx - 34, my + 8), (cx, my - 32), (cx + 34, my + 8)], 10))
    elif mouth == "small":
        put("ink", line([(cx - 17, my), (cx, my - 12), (cx + 17, my)], 9))
    elif mouth == "smirk":
        put("ink", line([(cx - 44, my - 4), (cx + 8, my - 26), (cx + 40, my + 20)], 11))
    elif mouth == "frown":
        put("ink", line([(cx - 32, my - 26), (cx, my + 14), (cx + 32, my - 26)], 10))
    elif mouth == "chew":
        put("ink", line([(cx - 42, my - 6), (cx - 20, my - 30), (cx, my - 4)], 10), line([(cx, my - 4), (cx + 20, my - 30), (cx + 42, my - 6)], 10))
    elif mouth == "o":
        put("mouth", ellipse(cx, my - 8, 21, 26))
    elif mouth == "gasp":
        put("mouth", ellipse(cx, my - 26, 44, 52))
        put("tongue", ellipse(cx, my - 52, 27, 20))
    elif mouth == "wave":
        put("ink", line([(cx - 58, my - 14), (cx - 32, my + 16), (cx - 6, my - 12)], 10), line([(cx - 6, my - 12), (cx + 20, my - 38), (cx + 50, my - 8)], 10))
    elif mouth == "snore":
        put("mouth", ellipse(cx, my - 14, 26 + life * 8, 20 + life * 10))
    elif mouth == "blep":
        put("tongue", smooth([(cx - 28, my - 10), (cx + 28, my - 10), (cx + 30, my - 62), (cx, my - 86 - life * 10), (cx - 30, my - 62)]))
        put("ink", line([(cx - 48, my + 8), (cx, my - 26), (cx + 48, my + 8)], 10))
    elif mouth == "grit":
        put("ink", smooth([(cx - 56, my + 4), (cx, my + 12), (cx + 56, my + 4), (cx + 54, my - 40), (cx, my - 48), (cx - 54, my - 40)]))
        put("white", polygon([(cx - 42, my - 6), (cx + 42, my - 6), (cx + 40, my - 30), (cx - 40, my - 30)]))
    elif mouth in ("grin", "laugh", "drool"):
        w, d = {"grin": (62, 66), "laugh": (76, 98), "drool": (66, 72)}[mouth]
        if mouth == "drool":
            put("tear", smooth([(cx + 24, my - 20), (cx + 60, my - 20), (cx + 62, my - 96 - life * 40), (cx + 43, my - 122 - life * 52), (cx + 25, my - 96 - life * 40)]))
        put("mouth", smooth([(cx - w, my + 14), (cx, my + 6), (cx + w, my + 14), (cx + w * 0.66, my - d * 0.6), (cx, my - d), (cx - w * 0.66, my - d * 0.6)]))
        put("tongue", ellipse(cx, my - d * 0.64, w * 0.44, d * 0.24))
    elif mouth == "beam":
        w, d = 88, 92
        put("mouth", smooth([(cx - w, my + 24), (cx, my + 4), (cx + w, my + 24), (cx + w * 0.7, my - d * 0.6), (cx, my - d), (cx - w * 0.7, my - d * 0.6)]))
        put("white", smooth([(cx - w * 0.76, my + 12), (cx, my + 0), (cx + w * 0.76, my + 12), (cx + w * 0.6, my - 14), (cx, my - 24), (cx - w * 0.6, my - 14)]))
        put("tongue", ellipse(cx, my - d * 0.68, w * 0.42, d * 0.22))
    elif mouth == "wobble":
        put("ink", *(line([(cx + a, my - 30), (cx + a + 14, my - 30 + bump), (cx + a + 28, my - 30)], 9) for a, bump in ((-42, 26), (-14, -26), (14, 26))))
    elif mouth == "oh":
        put("mouth", ellipse(cx, my - 40, 40, 62))
        put("tongue", ellipse(cx, my - 76, 24, 18))
    elif mouth == "quake":
        put("mouth", smooth([(cx - 70, my - 34), (cx - 42, my + 4), (cx - 14, my - 10), (cx + 14, my + 4), (cx + 42, my - 10), (cx + 70, my - 34), (cx + 42, my - 62), (cx + 14, my - 48), (cx - 14, my - 64), (cx - 42, my - 52)]))
    elif mouth == "flat":
        put("ink", line([(cx - 44, my - 28), (cx, my - 25), (cx + 44, my - 18)], 11))
    elif mouth == "skew":
        put("ink", line([(cx - 60, my - 44), (cx - 34, my + 10), (cx - 4, my - 22)], 11), line([(cx - 4, my - 22), (cx + 22, my - 50), (cx + 56, my - 4)], 11))
    elif mouth in ("grimace", "snarl"):
        w, high, low, droop = (92, my + 10, my - 54, 0) if mouth == "grimace" else (84, my - 8, my - 78, 22)
        frame = lambda g: smooth([(cx - w + g, high - droop - g), (cx, high - g), (cx + w - g, high - droop - g), (cx + w + 6 - g, (high + low) / 2 - droop), (cx + w - g, low - droop + g), (cx, low + g), (cx - w + g, low - droop + g), (cx - w - 6 + g, (high + low) / 2 - droop)], 0.7)
        put("ink", frame(0))
        put("white", frame(13))
        put("ink", line([(cx - w + 12, (high + low) / 2 - droop), (cx, (high + low) / 2 + droop * 0.9), (cx + w - 12, (high + low) / 2 - droop)], 5),
            *(line([(cx + a, high - 8 - droop * abs(a) / w), (cx + a, (high + low) / 2), (cx + a, low + 8 - droop * abs(a) / w)], 5) for a in (-46, 0, 46)))
    elif mouth == "chomp":
        x = cx - 20
        r = hw * 0.44
        put("mouth", smooth([(x - r, my + 6), (x - r * 0.5, my + 40), (x + r * 0.5, my + 34), (x + r * 0.96, my - 6), (x + r * 0.72, my - r * 0.86), (x, my - r * 1.12), (x - r * 0.82, my - r * 0.8)]))
        put("white", polygon([(x - r * 0.42, my + 40), (x - r * 0.1, my + 42), (x - r * 0.13, my + 8), (x - r * 0.38, my + 6)]),
            polygon([(x + r * 0.0, my + 42), (x + r * 0.32, my + 39), (x + r * 0.29, my + 6), (x + r * 0.03, my + 8)]))
        put("tongue", ellipse(x - 4, my - r * 0.72, r * 0.5, r * 0.28))
    elif mouth == "roar":
        r = hw * 0.36
        x = cx + 24
        put("mouth", ellipse(x, my - 26, r, r * 0.8))

    if eyes == "shades":
        for side in (-1, 1):
            x = cx + side * (gap + 2)
            put("ink", smooth([(x - 98 * s, ey + 44), (x - 70 * s, ey + 62), (x + 70 * s, ey + 62), (x + 98 * s, ey + 44), (x + 88 * s, ey - 26), (x + 46 * s, ey - 66), (x - 46 * s, ey - 66), (x - 88 * s, ey - 26)]))
        put("ink", line([(cx - 60, ey + 40), (cx, ey + 50), (cx + 60, ey + 40)], 15))
        for side in (-1, 1):
            x = cx + side * gap + life * 26
            put("glint", polygon([(x - 48, ey + 34), (x - 22, ey + 36), (x - 50, ey - 26), (x - 68, ey - 14)]))
    if elder:  # brows and a moustache
        for side in (-1, 1):
            x = cx + side * gap
            up = 26 if eyes in ("wide", "look", "star", "starry", "tiny", "shifty") else 0
            if eyes == "glare":
                put("white", line([(x + side * 84, ey + 118), (x + side * 10, ey + 84), (x - side * 60, ey + 40)], 24))
                continue
            put("white", line([(x - 62, ey + 84 + up - side * 8), (x, ey + 122 + up), (x + 62, ey + 84 + up + side * 8)], 24))
        low = my + (22 if mouth in ("chomp", "roar", "laugh", "grin", "gasp", "beam", "oh", "grimace") else 12)
        for side in (-1, 1):
            put("white", stroke([(cx + side * 8, low + 8), (cx + side * 70, low + 26), (cx + side * 128, low - 44)], lambda t: 31 - 22 * t))


def draw_arms(sheet, arms, shade, face, h, hw, bw, small, life):
    w = 34 * small
    side_x, y = max(hw * 0.93, bw * 0.8), h * 0.4

    def arm(side, elbow, hand):
        sheet.put(shade, line([(side * side_x, y), (side * elbow[0], elbow[1]), (side * hand[0], hand[1])], w))

    n = side_x
    if arms == "rest":
        poses = [((n * 1.0, y - 70), (n * 0.78, y - 96))] * 2
    elif arms == "hold":
        poses = [((n * 0.9, y - 60), (n * 0.42, y - 26))] * 2
    elif arms == "reach":
        poses = [((n * 1.12, y + 10), (n * 1.16, y + 66)), ((n * 0.9, y - 40), (n * 0.56, y - 10))]
    elif arms == "up":
        poses = [((n * 1.2, y + 50), (n * 1.24, y + 170 + life * 24))] * 2
    elif arms == "chin":
        poses = [((n * 0.94, y - 60), (n * 0.52, y + 34)), ((n * 1.0, y - 70), (n * 0.78, y - 96))]
    elif arms == "clasp":
        poses = [((n * 0.8, y - 70), (n * 0.2, y - 32 + life * 14))] * 2
    elif arms == "belly":
        poses = [((n * 1.02, y - 90), (n * 0.46, y - 104))] * 2
    elif arms == "ears":  # hands over its ears
        poses = [((n * 1.36, y + h * 0.14), (hw * 0.8, h * 0.86))] * 2
    elif arms == "back":
        poses = [((n * 1.14, y - 16), (n * 1.2, y - 70))] * 2
    elif arms == "wave":
        poses = [((n * 1.0, y - 70), (n * 0.78, y - 96)), ((n * 1.22, y + 40), (n * (1.12 + life * 0.3), y + 230 - life * 36))]
    elif arms == "dance":
        poses = [((n * 1.3, y + 20), (n * 1.3, y + 190 - life * 90)), ((n * 1.3, y + 20), (n * 1.3, y + 100 + life * 90))]
    elif arms == "hips":
        poses = [((n * 1.62, y + 10), (n * 0.86, y - 116))] * 2
    elif arms == "cheeks":
        poses = [((n * 1.3, y + h * 0.05), (hw * 0.82, h * 0.56))] * 2
    elif arms == "chatter":  # fingers in its mouth
        low = 90 if small < 1 else 0
        poses = [((n * 1.0, y - 30 - low), (n * 0.34, h * 0.45 - low + life * 8))] * 2
    elif arms == "fidget":
        low = 70 if small < 1 else 0
        poses = [((n * 0.86, y - 80 - low), (n * 0.13, y - 60 - low + life * 22)), ((n * 0.86, y - 80 - low), (n * 0.13, y - 38 - low - life * 22))]
    elif arms == "prop":  # chin in hand
        poses = [((n * 1.1, y - 20), (hw * 0.86, h * 0.5)), ((n * 1.0, y - 90), (n * 0.5, y - 130))]
    elif arms == "scratch":
        poses = [((n * 1.0, y - 70), (n * 0.78, y - 96)), ((n * 1.75, h * 0.66), (hw * (0.62 + life * 0.14), h * 0.9))]
    elif arms == "cover":  # hands over its eyes, peeking when it breathes in
        ey, gap, cx = h * (0.56 if small < 1 else 0.655), hw * 0.46, -hw * 0.14
        poses = [((n * 1.2, y + 10), (gap + side * cx, ey - 34 - life * 100)) for side in (-1, 1)]
    for side, (elbow, hand) in zip((-1, 1), poses):
        arm(side * face, elbow, hand)
        if arms == "cover":
            x, r = side * hand[0], 1 if small == 1 else 0.88
            sheet.put(shade, *(ellipse(x + i * 46 * r, hand[1] + (66 - abs(i) * 14) * r, 30 * r, 64 * r, -i * 12) for i in (-1, 0, 1)), ellipse(x, hand[1] + 8 * r, 80 * r, 58 * r))


def pose_y(sheet):
    return sheet.matrix[5] / sheet.matrix[3]


def draw_extras(sheet, mood, face, h, hw, bw, baby, life):
    put = sheet.put
    top = h * (1.16 if baby else 1.0)
    if mood == "chomp":  # crumbs in the text's own colour
        edge = -max(hw, bw * 0.84)
        for x, y, r in ((edge - 16, h * 0.78 + life * 14, 25), (edge * 0.74, h * 0.3 - life * 26, 19), (edge - 34, h * 0.58 - life * 20, 17)):
            put("text", ellipse(x, y, r, r * 0.8, 20))
    elif mood == "love":
        put("heart", heart(hw * 0.98, top * 0.98 + life * 60, 58))
        put("heart", heart(hw * 1.34, top * 0.78 + life * 80, 36 + life * 8))
        put("heart", heart(-hw * 0.98, top * 1.02 + life * 46, 40))
    elif mood == "nap":
        put("zed", zed(hw * 1.12, top * 0.96 + life * 24, 42))
    elif mood == "sleep":
        put("zed", zed(hw * 1.0, top * 0.98 + life * 20, 42))
        put("zed", zed(hw * 1.36, top * 1.14 + life * 34, 58, 14))
        put("zed", zed(hw * 1.84, top * 1.32 + life * 50, 74, 18))
    elif mood in ("jump", "jump2", "excited"):
        for x in (-0.52, 0, 0.52):
            put("dust", ellipse(bw * x, 0 - pose_y(sheet), 74 - abs(x) * 30, 13))
    elif mood == "curious":
        put("zed", *question(hw * 1.28, top * 1.12 + life * 16))
    elif mood == "confused":
        put("zed", *question(hw * 1.16, top * 1.26 + life * 22, 1.25, -14))
        put("zed", *question(hw * 0.28, top * 1.36 - life * 18, 0.95, 10))
    elif mood in ("loud", "loud2"):
        for side in (-1, 1):
            for i, (dx, dy) in enumerate(((1.72, 1.2), (1.98, 1.0))):
                x, y = side * hw * dx * (1 + life * 0.03), h * dy
                if side > 0:
                    put("zed", line([(x, y), (x + side * 36, y + 14 - i * 14), (x + side * 78, y + 34 - i * 30)], 13))
    elif mood == "sad":
        put("tear", drop(-face * hw * 0.14 - hw * 0.62, h * 0.50 - life * 90, 34))
    elif mood == "laugh":
        put("tear", drop(-hw * 0.92, h * 0.70 + life * 24, 25), drop(hw * 0.8, h * 0.74 + life * 24, 25))
    elif mood == "fire":
        x, y = hw * 0.36, h * (0.56 if baby else 0.655) - 108
        n = 500 + life * 90
        flame = lambda k, w: smooth([(x, y), (x + n * 0.26 * k, y + 78 * w), (x + n * 0.56 * k, y + 142 * w), (x + n * 0.62 * k, y + 92 * w), (x + n * 0.92 * k, y + 118 * w),
                                     (x + n * 0.86 * k, y + 40 * w), (x + n * 1.12 * k, y - 4), (x + n * 0.86 * k, y - 48 * w), (x + n * 0.9 * k, y - 112 * w), (x + n * 0.58 * k, y - 96 * w), (x + n * 0.26 * k, y - 66 * w)], 0.8)
        put("flame", flame(1, 1.15))
        put("flamecore", flame(0.66, 0.62))
        put("white", ellipse(x + 78, y, 58, 24))
    elif mood == "happy":
        for x, y, size in ((hw * 1.42, top * 1.02 + life * 50, 1.25), (hw * 0.16, top * 1.3 - life * 30, 0.95)):
            put("zed", ellipse(x, y, 34 * size, 26 * size, 20), line([(x + 28 * size, y + 6), (x + 28 * size, y + 60 * size), (x + 28 * size, y + 118 * size)], 9 * size),
                line([(x + 28 * size, y + 116 * size), (x + 62 * size, y + 104 * size), (x + 66 * size, y + 62 * size)], 11 * size))
    elif mood == "proud":  # first prize
        x, y = -hw * 0.14, h * (0.15 if baby else 0.3)
        put("party", polygon([(x - 46, y), (x - 66, y - 118), (x - 34, y - 96), (x - 4, y - 122), (x + 4, y - 122), (x + 34, y - 96), (x + 66, y - 118), (x + 46, y)]))
        put("golddark", ellipse(x, y, 82, 82))
        put("gold", ellipse(x, y, 66, 66))
        put("white", star(x, y, 42))
        for x, y, r in ((hw * 1.34, top * 0.98, 62 + life * 16), (hw * 1.62, top * 0.76, 40 - life * 12)):
            q = r * 0.24
            put("white", polygon([(x, y + r), (x + q, y + q), (x + r, y), (x + q, y - q), (x, y - r), (x - q, y - q), (x - r, y), (x - q, y + q)]))
    elif mood == "surprised":
        for x, y, turn, size in ((hw * 0.98, top * 1.3, -16, 1.0), (hw * 1.42, top * 1.16, -32, 0.85)):
            size *= 1 + life * 0.1
            a = radians(90 + turn)
            put("hot", stroke([(x, y), (x + cos(a) * 60 * size, y + sin(a) * 60 * size), (x + cos(a) * 124 * size, y + sin(a) * 124 * size)], lambda t: (15 + 11 * t) * size),
                ellipse(x - cos(a) * 58 * size, y - sin(a) * 58 * size, 22 * size, 22 * size))
    elif mood == "scared":
        put("tear", drop(hw * 0.72, h * 0.98 - life * 20, 34), drop(-hw * 0.72, h * 0.99 - life * 20, 28))
        for x in (1.14, 1.38):  # shivers
            x, y = hw * x, top * 1.36
            put("zed", *(line([(x, y - i * 58), (x + (22 if i % 2 else -22), y - 29 - i * 58), (x, y - 58 - i * 58)], 9) for i in range(3)))
    elif mood == "nervous":
        put("tear", drop(hw * 0.86, h * 0.78 - life * 70, 42))
        put("tear", drop(-hw * 0.8, h * 0.9 - life * 40, 30), drop(hw * 0.2, top * 1.16 - life * 24, 27))
    elif mood == "bored":
        for i in range(3):
            put("zed", ellipse(hw * 0.86 + i * 84, top * 1.22 + (life * 40 if i % 2 else -life * 10), 27, 27))
    elif mood == "angry":  # steam
        for side in (-1, 1):
            x, y = side * hw * 0.52, top * 1.1 + life * 60
            put("white", ellipse(x, y, 40, 34), ellipse(x + side * 52, y + 52, 54, 46), ellipse(x + side * 6, y + 84, 44, 40))
        x, y = hw * 1.5, h * 0.98  # and a vein
        put("hotshade", *(line([(x + a * 62, y + b * 22), (x + a * 22, y + b * 22), (x + a * 22, y + b * 62)], 13) for a in (-1, 1) for b in (-1, 1)))
    elif mood == "bliss":
        put("heart", heart(hw * 0.1, top * 1.2 + life * 60, 50))
    elif mood == "sick":
        for i, (dx, dy) in enumerate(((0.98, 0.98), (1.22, 1.08))):
            put("green", ellipse(hw * dx, top * dy + life * 40, 24 + i * 9, 24 + i * 9))
    if mood == "excited":
        for x, y, size, turn in ((hw * 1.5, h * 1.02 + life * 30, 62, 14), (hw * 1.36, h * 0.24, 40, -10), (-hw * 0.1, h * 1.3 + life * 40, 46, -14)):
            put("golddark", star(x, y, size * 1.3, turn + life * 20))
            put("gold", star(x, y, size, turn + life * 20))


def hat(kind, anchor, life=0.0):
    """A hat glyph, drawn at the anchor pet() returned."""
    x, y, turn, size = anchor
    sheet = Sheet()
    c, s = cos(radians(turn + life * 3)) * size, sin(radians(turn + life * 3)) * size
    sheet.matrix = (c, s, -s, c, x, y)
    put = lambda color, *shapes: sheet.put(color, *shapes, soft=True)
    if kind == "crown":
        put("gold", polygon([(-150, -22), (-172, 158), (-78, 84), (0, 200), (78, 84), (172, 158), (150, -22)]))
        put("gold", ellipse(-172, 164, 24, 24), ellipse(0, 208, 26, 26), ellipse(172, 164, 24, 24))
        put("golddark", polygon([(-150, -22), (-152, 14), (152, 14), (150, -22)]))
        put("heart", ellipse(0, 62, 25, 27))
    elif kind == "party":
        put("party", polygon([(-128, -26), (10, 312), (128, -26)]))
        put("partydot", ellipse(-34, 48, 23, 23), ellipse(44, 66, 21, 21), ellipse(2, 150, 19, 19), ellipse(70, 0, 16, 16))
        put("gold", *(ellipse(10 + 34 * cos(i * pi / 3 + life * 0.5), 318 + 34 * sin(i * pi / 3 + life * 0.5), 25, 25) for i in range(6)))
    elif kind == "flower":
        put("leaf", line([(0, -30), (-22, 40), (0, 104)], 13), ellipse(48, 30, 46, 20, 28))
        put("petal", *(ellipse(56 * cos(i * 2 * pi / 5 + 0.3), 158 + 56 * sin(i * 2 * pi / 5 + 0.3), 46, 46) for i in range(5)))
        put("gold", ellipse(0, 158, 34, 34))
    return sheet.layers


def finish(sheet, left, right, anchor):
    gap = 86
    move = gap - left
    layers = [(color, [[tuple(((x + move) * SCALE, y * SCALE) for x, y in seg) for seg in contour] for contour in contours], solid) for color, contours, solid in sheet.layers]
    return layers, round((right - left + gap + 40) * SCALE), ((anchor[0] + move) * SCALE, anchor[1] * SCALE, anchor[2], anchor[3] * SCALE)
