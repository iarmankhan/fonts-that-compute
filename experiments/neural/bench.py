"""Measure the shipped fonts and regenerate BENCHMARKS.md. See that file to rerun."""

import base64
import gzip
import platform
import random
from importlib.metadata import version
from pathlib import Path
from time import perf_counter_ns

import numpy as np
import uharfbuzz as hb
from playwright.sync_api import sync_playwright

from digits import noisy
from fontlab import HERE, shaper
from mlp import predict, train

DEMO = HERE.parent.parent / "demo" / "fonts"
FONTS = {name: (DEMO / f"{stem}.ttf").read_bytes() for name, stem in
         [("Inter", "Inter-Regular"), ("NeuralDigits", "NeuralDigits"), ("Abacus", "Abacus")]}
WARMUP = 16
SAMPLES = 240
LOADS = 40
TOTAL = SAMPLES + WARMUP


def pixels(row):
    return "".join("#" if v else "." for v in row) + "="


def accuracy():
    net = train(*noisy(60000, 4, 1), hidden=20, classes=10)
    images, labels = noisy(2000, 3, 99)
    shape = shaper(FONTS["NeuralDigits"])
    correct = agree = 0
    for image, label in zip(images, labels):
        reference = predict(net, np.flatnonzero(image))
        result = shape(pixels(image))
        correct += len(result) == 37 and result[-1] == f"win.{label}"
        agree += len(result) == 37 and result[-1] == f"win.{reference}"
    return (f"The font classified **{correct:,}/{len(labels):,} ({correct/len(labels):.2%})** correctly "
            f"and agreed with the Python network on **{agree:,}/{len(labels):,}**.")


def workloads():
    rng = random.Random(77)
    images, _ = noisy(TOTAL, 3, 77)
    cases = {"5×7 digit": ("NeuralDigits", list(map(pixels, images)))}
    for size in (1, 4, 6, 20):
        pairs = [(rng.randrange(10**(size-1), 10**size), rng.randrange(10**(size-1), 10**size))
                 for _ in range(TOTAL)]
        unit = "digit" if size == 1 else "digits"
        for op in "+-×÷":
            cases[f"{op} ({size} {unit})"] = ("Abacus", [f"{a}{op}{b}=" for a, b in pairs])
    cases["÷ (20 digits by 1)"] = ("Abacus", ["9" * 20 + "/1="] * TOTAL)
    cases["÷ (zero divisor)"] = ("Abacus", [f"{i}/0=" for i in range(1000, 1000 + TOTAL)])
    for size in (5, 20):
        cases[f"Sort ({size} digits)"] = ("Abacus", [
            "sort:" + "".join(rng.choices("0123456789", k=size)) for _ in range(TOTAL)])
    return cases


def native(cases):
    fonts, load, shape = {}, {}, {}
    for family, data in FONTS.items():
        times = []
        for _ in range(LOADS + 1):
            start = perf_counter_ns()
            font = hb.Font(hb.Face(data))
            times.append((perf_counter_ns() - start) / 1000)
        fonts[family] = font
        load[family] = times[1:]
    for name, (family, texts) in cases.items():
        samples = []
        for font in (fonts["Inter"], fonts[family]):
            times = []
            for text in texts:
                buf = hb.Buffer()
                buf.add_str(text)
                buf.guess_segment_properties()
                start = perf_counter_ns()
                hb.shape(font, buf)
                times.append((perf_counter_ns() - start) / 1000)
            samples.append(times[WARMUP:])
        shape[name] = samples
    return {"load": load, "shape": shape}


def browser_run(engine, cases):
    with engine.launch() as browser:
        page = browser.new_page()
        # Fulfill locally. COOP and COEP enable finer performance.now resolution.
        url = "https://bench.invalid/"
        page.route(url, lambda route: route.fulfill(content_type="text/html", body="<body>", headers={
            "Cross-Origin-Opener-Policy": "same-origin", "Cross-Origin-Embedder-Policy": "require-corp"}))
        page.goto(url)
        result = page.evaluate((HERE / "bench.js").read_text(), {
            "fonts": {k: base64.b64encode(v).decode() for k, v in FONTS.items()},
            "cases": cases, "warmup": WARMUP, "loads": LOADS})
        return f"{engine.name.title()} {browser.version}", result


def stats(times):
    median, p95 = np.percentile(times, [50, 95])
    return f"{median:,.1f} / {p95:,.1f}"


def report(results, quality):
    cpu = platform.processor() or platform.machine()
    if Path("/proc/cpuinfo").exists():
        cpu = next((line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                    if line.startswith("model name")), cpu)
    lines = ["# Computing fonts in a single text run", "",
             f"{cpu}, {platform.system()} {platform.release()} ({platform.machine()}). "
             f"Python {platform.python_version()}, NumPy {np.__version__}, uharfbuzz {hb.__version__} "
             f"(HarfBuzz {hb.version_string()}), Playwright {version('playwright')}.", "",
             "## Digit recognition", "", quality, "",
             "The test set contains 2,000 synthetic 5×7 images from the ten templates in `digits.py`. "
             "Seed 99 chooses a uniform digit and flips zero to three distinct pixels uniformly. "
             "The reference uses the original training recipe with 60,000 images, up to four flips, "
             "data seed 1 and training seed 0. The results apply to these templates only.", "",
             "## File size and in-memory load", "",
             f"All timing pairs are **median / p95 in microseconds**. Each load uses resident bytes "
             f"and a new font object ({LOADS} samples after one warm-up). Native load constructs "
             "`hb.Face` and `hb.Font`, which defer some work to first use. Browser load runs from "
             "`new FontFace` through `await face.load()`, excluding network, decoding the base64 "
             "transport and first layout. Gzip uses level 9.", "",
             "| Font | TTF bytes | Gzip bytes | " + " | ".join(results) + " |",
             "|---|---:|---:|" + "---:|" * len(results)]
    for name, data in FONTS.items():
        times = " | ".join(stats(row["load"][name]) for row in results.values())
        lines.append(f"| {name} | {len(data):,} | {len(gzip.compress(data, 9)):,} | {times} |")
    lines += ["", "## Shaping and layout", "",
              f"Each row uses {SAMPLES} timed samples after {WARMUP} warm-ups. Each pair uses the same "
              "input and size in plain Inter and in the computing font. The last column subtracts "
              "the two medians. Each arithmetic operand has the stated length unless marked otherwise. "
              "Ordinary inputs use random positive integers of that length, seed 77. Dividing twenty "
              "nines by one exercises all nine successful subtractions per quotient digit.", "",
              "Native timings isolate `hb.shape` with a fresh, prepared buffer. Browser timings include "
              "updating a span and forcing layout via `getBoundingClientRect()`, excluding paint. "
              "Within a row, each pair uses a distinct CSS size from 24 to 55.875 px in ⅛ px steps so repeated text "
              "cannot reuse a shaped run. The empty span is laid out at the new size before timing, "
              "and font order alternates. Cross-origin isolation enables finer timers. Browser times "
              "include DOM and layout costs and are sensitive to timer resolution and system load."]
    for name, row in results.items():
        lines += ["", f"### {name}", "", "| Case | Inter (µs) | Computing font (µs) | Extra median (µs) |",
                  "|---|---:|---:|---:|"]
        for case, (base, font) in row["shape"].items():
            lines.append(f"| {case} | {stats(base)} | {stats(font)} | {np.median(font)-np.median(base):+,.1f} |")
    lines += ["", "## Reproduce", "", "From the repository root, using the fonts in `demo/fonts`.", "",
              "```sh", "python -m pip install numpy fonttools uharfbuzz playwright",
              "python -m playwright install chromium firefox", "python experiments/neural/bench.py", "```", ""]
    (HERE / "BENCHMARKS.md").write_text("\n".join(lines))


if __name__ == "__main__":
    quality = accuracy()
    print(quality)
    cases = workloads()
    results = {"HarfBuzz": native(cases)}
    with sync_playwright() as pw:
        for engine in (pw.chromium, pw.firefox):
            if engine == pw.firefox and not Path(engine.executable_path).exists():
                continue
            name, result = browser_run(engine, cases)
            results[name] = result
            print(name)
    report(results, quality)
