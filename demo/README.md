# Fonts that compute: demo page

Static files, no build step. Serve this folder:

    python3 -m http.server 8000

Then open http://localhost:8000/. Add `?manual` to stop the speech from starting by itself.

- `fonts/` has copies of the built fonts, plain Inter (used when the switch is off) and the Inter licence.
- `trace.js` is a recording of the neuron values for one `~`. It only feeds the "What one ~ does" section.
- Before sharing the link, change `og:image` in `index.html` to a full https address. X ignores relative ones.

Look: grey ground, one weight of Inter. Yellow means a font is switched on. Purple means a font computed it.
