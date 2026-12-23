# Fonts that compute: demo page

Static files, no build step. Serve this folder:

    python3 -m http.server 8000

Then open http://localhost:8000/. Add `?manual` to stop the font switch from turning on by itself.

- `fonts/` has copies of the built fonts, plain Inter (used when the switch is off) and the Inter licence.
- `NeuralDigits.ttf` is a neural network that reads a 5 by 7 drawing typed as `#` and `.`.
- `Abacus.ttf` is a set of rules for `a+b=`, `a-b=`, `a*b=`, `a/b=` (also `×` and `÷`) and `sort:digits`.
- `app.js` only types characters, draws the grid and flips the switch. `DIGITS` and `SORT_DIGITS` set how much you can type; the font itself takes 20 digits on each side.
- The numbers in "Reading a 7" are what HarfBuzz held in memory while it shaped that drawing with this font. Record them again if the network is retrained.

Look: grey ground, one weight of Inter. Yellow means a font is switched on. Purple means a font computed it.
