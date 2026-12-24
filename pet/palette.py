"""Colours. The first palette is the default; the others are the coats a page can pick with CSS font-palette."""

BASE = {
    "fur": "#ff6f4d", "shade": "#e24a33", "oldfur": "#f39a80", "oldshade": "#d97660",
    "cream": "#ffe7cc", "creamshade": "#efc39d", "ink": "#2b1630", "white": "#ffffff", "blush": "#ff3f6c70",
    "mouth": "#6b1233", "tongue": "#ff8fa3", "heart": "#ff2e63", "tear": "#5cc8ff", "zed": "#7a6cf0",
    "dust": "#2b163024", "shell": "#fff1d6", "spot": "#ff9d6e", "glint": "#ffffff70",
    "gold": "#ffc531", "golddark": "#ec9a12", "party": "#3f7cf4", "partydot": "#ffffff", "leaf": "#2f9e5b", "petal": "#ffffff",
    "flame": "#ff8a1f", "flamecore": "#ffe04a", "hot": "#e8232f", "hotshade": "#b01024", "green": "#8fc65a", "greenshade": "#649c3c",
    "pale": "#c9c6ee", "paleshade": "#9d97d4",
}
COATS = [
    {},
    {"fur": "#3fb9a3", "shade": "#1f8f80", "oldfur": "#8accc0", "oldshade": "#62a99d", "spot": "#6fd0bd"},
    {"fur": "#9a7bf2", "shade": "#7450d6", "oldfur": "#bbaaee", "oldshade": "#9883d0", "spot": "#b8a2f8", "zed": "#4b3a9e"},
    {"fur": "#f58ab4", "shade": "#d95c90", "oldfur": "#f2b3cc", "oldshade": "#d58ba9", "spot": "#f9a8c6"},
    {"fur": "#4d8df6", "shade": "#2a66cf", "oldfur": "#97b9ee", "oldshade": "#6d94d0", "spot": "#86b1f8", "zed": "#1f3f8a"},
]
NAMES = list(BASE)
PALETTES = [[{**BASE, **coat}[name] for name in NAMES] for coat in COATS]
