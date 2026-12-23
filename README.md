# Fonts that compute

Fonts that do their work inside OpenType shaping rules, while the browser lays out text.

**Live demo: https://fonts.arman.wtf/**

- **Writer:** each `~` runs a small neural network and becomes one letter. It learned one 326-character speech by heart.
- **Digit reader:** a network with 20 hidden neurons names a digit drawn on a 5×7 grid.
- **Abacus:** adds numbers and sorts digits with substitution rules.
- **Voice font maker** ([https://fonts.arman.wtf/voice/](https://fonts.arman.wtf/voice/)): builds a font that underlines the phrases you never want to write. See [VOICE-FONT.md](VOICE-FONT.md).

Tested in Chrome and Firefox on Linux. Safari is untested.

## Build the fonts

```sh
cd experiments/neural
pip install fonttools uharfbuzz numpy
python digits.py
python abacus.py
python writer.py script.txt
```

The rule compiler is in `experiments/neural/`: `mlp.py`, `writer.py` and `pack.py`.

## Credits

Inspired by [Slop Sans](https://github.com/context-dot-dev/slopsans) and [Geist Mono Highlight](https://geist-mono-highlight.vercel.app). Letter outlines are [Inter](https://github.com/rsms/inter), under the SIL Open Font License (`web/fonts/Inter-OFL.txt`).

## Deploy

`./deploy.sh` publishes the site to Cloudflare.

## License

The code is under the [MIT License](LICENSE). The fonts built from Inter are not: they stay under the SIL Open Font License (`web/fonts/Inter-OFL.txt`).
