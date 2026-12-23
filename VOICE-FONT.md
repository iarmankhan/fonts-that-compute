# Voice Font

Make a TrueType font that squiggles your own list of phrases as you type.

## Run

Serve this folder (`voicefont/`, not `web/`):

```sh
python3 -m http.server 8000
```

Open http://localhost:8000/web/. There is no build step. To host it, upload this folder as static files.

The page loads Pyodide 0.29.3 and fontTools from jsDelivr, so the first visit needs a connection. Text and uploaded fonts are never sent anywhere.

## Layout

- `engine/voicefont.py` builds the font. The page runs this same file in a Web Worker.
- `engine/check.py` shapes test sentences with HarfBuzz. It needs `fonttools` and `uharfbuzz`.
- `presets/` holds the starter lists, in the format the page saves and opens.
- `web/phrases.js` lists the hits in a draft. It must follow the same matching rules as the engine.

## Design

The page is a type specimen for the font it makes: one weight of Inter, a large writing area first, the list beside it, then name, colour and download. The squiggle is the only accent colour. On a desktop the tool fits one screen, and on a phone it stacks in the same order.

References: Klim's Untitled Sans page (large type as the subject, plain grey ground), Hemingway Editor (draft with findings beside it) and the Google Fonts specimen page.
