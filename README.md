# Fonts that compute

Fonts that do their work inside OpenType shaping rules, while the browser lays out text.

**Live demo: https://fonts.arman.wtf/**

- **Digit reader:** a neural network with 20 hidden neurons names a digit drawn on a 5×7 grid.
- **Math:** adds, subtracts, multiplies, divides and sorts, using substitution rules.
- **Voice font maker** ([https://fonts.arman.wtf/voice/](https://fonts.arman.wtf/voice/)): builds a font that underlines the phrases you never want to write. See [VOICE-FONT.md](VOICE-FONT.md).
- **Comic Words** ([fonts.arman.wtf/comic/](https://fonts.arman.wtf/comic/)): funny words turn comic as you type them. Built by `comic/build.py` from `comic/words.txt`.
- **Comma** ([fonts.arman.wtf/comma/](https://fonts.arman.wtf/comma/)): a small pet lives at the end of the line, eats what you type and reacts to how you feel. Built by `pet/build.py`.

Timings are in [BENCHMARKS.md](experiments/neural/BENCHMARKS.md).

## Build the fonts

```sh
cd experiments/neural
pip install fonttools uharfbuzz numpy
python digits.py
python abacus.py
python bench.py
```

The rule compiler is in `experiments/neural/`: `fontlab.py`, `mlp.py`, `digits.py` and `abacus.py`.

## Credits

Inspired by [Slop Sans](https://github.com/context-dot-dev/slopsans) and [Geist Mono Highlight](https://geist-mono-highlight.vercel.app). Letter outlines are [Inter](https://github.com/rsms/inter), under the SIL Open Font License (`web/fonts/Inter-OFL.txt`).

## Deploy

`./deploy.sh` publishes the site to Cloudflare.

## How it works

[A font can run code. Here's how.](https://arman.wtf/writing/a-font-can-run-code) walks through the ideas with eight tiny fonts you can type into. They are in `examples/fonts`, and `python examples/build.py` rebuilds them (needs fontTools and uharfbuzz).

## License

The code is under the [MIT License](LICENSE). The fonts built from Inter are not: they stay under the SIL Open Font License (`web/fonts/Inter-OFL.txt`).
