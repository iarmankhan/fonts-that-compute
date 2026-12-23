# Computing fonts in a single text run

Intel(R) Core(TM) i9-9900K CPU @ 3.60GHz, Linux 6.8.0-139-generic (x86_64). Python 3.14.9, NumPy 2.5.5, uharfbuzz 0.57.0 (HarfBuzz 15.0.0), Playwright 1.66.1.

## Digit recognition

The font classified **1,999/2,000 (99.95%)** correctly and agreed with the Python network on **2,000/2,000**.

The test set contains 2,000 synthetic 5×7 images from the ten templates in `digits.py`. Seed 99 chooses a uniform digit and flips zero to three distinct pixels uniformly. The reference uses the original training recipe with 60,000 images, up to four flips, data seed 1 and training seed 0. The results apply to these templates only.

## File size and in-memory load

All timing pairs are **median / p95 in microseconds**. Each load uses resident bytes and a new font object (40 samples after one warm-up). Native load constructs `hb.Face` and `hb.Font`, which defer some work to first use. Browser load runs from `new FontFace` through `await face.load()`, excluding network, decoding the base64 transport and first layout. Gzip uses level 9.

| Font | TTF bytes | Gzip bytes | HarfBuzz | Chromium 161.0.8219.4 | Firefox 162.0.1 |
|---|---:|---:|---:|---:|---:|
| Inter | 324,820 | 153,284 | 11.5 / 28.7 | 780.0 / 1,065.3 | 1,820.0 / 2,222.0 |
| NeuralDigits | 426,176 | 182,894 | 14.0 / 33.4 | 1,052.5 / 1,472.5 | 2,120.0 / 2,570.0 |
| Abacus | 413,040 | 174,273 | 13.3 / 45.7 | 1,432.5 / 2,056.5 | 2,040.0 / 2,607.0 |

## Shaping and layout

Each row uses 240 timed samples after 16 warm-ups. Each pair uses the same input and size in plain Inter and in the computing font. The last column subtracts the two medians. Each arithmetic operand has the stated length unless marked otherwise. Ordinary inputs use random positive integers of that length, seed 77. Dividing twenty nines by one exercises all nine successful subtractions per quotient digit.

Native timings isolate `hb.shape` with a fresh, prepared buffer. Browser timings include updating a span and forcing layout via `getBoundingClientRect()`, excluding paint. Within a row, each pair uses a distinct CSS size from 24 to 55.875 px in ⅛ px steps so repeated text cannot reuse a shaped run. The empty span is laid out at the new size before timing, and font order alternates. Cross-origin isolation enables finer timers. Browser times include DOM and layout costs and are sensitive to timer resolution and system load.

### HarfBuzz

| Case | Inter (µs) | Computing font (µs) | Extra median (µs) |
|---|---:|---:|---:|
| 5×7 digit | 15.9 / 31.6 | 1,890.7 / 2,699.3 | +1,874.9 |
| + (1 digit) | 1.6 / 1.7 | 436.4 / 715.0 | +434.8 |
| - (1 digit) | 1.6 / 1.7 | 372.3 / 528.8 | +370.7 |
| × (1 digit) | 1.6 / 1.7 | 402.9 / 620.7 | +401.3 |
| ÷ (1 digit) | 1.6 / 1.9 | 682.5 / 976.1 | +680.9 |
| + (4 digits) | 2.5 / 2.8 | 410.3 / 572.0 | +407.9 |
| - (4 digits) | 2.5 / 2.7 | 380.6 / 540.6 | +378.0 |
| × (4 digits) | 2.5 / 2.6 | 467.2 / 689.7 | +464.7 |
| ÷ (4 digits) | 3.9 / 4.8 | 715.5 / 989.5 | +711.6 |
| + (6 digits) | 4.7 / 5.4 | 452.9 / 671.6 | +448.2 |
| - (6 digits) | 3.1 / 3.6 | 394.3 / 575.3 | +391.2 |
| × (6 digits) | 3.1 / 3.3 | 503.3 / 733.2 | +500.2 |
| ÷ (6 digits) | 3.0 / 3.2 | 725.2 / 1,029.3 | +722.1 |
| + (20 digits) | 10.5 / 13.1 | 455.7 / 681.4 | +445.3 |
| - (20 digits) | 6.8 / 7.5 | 432.7 / 523.6 | +425.9 |
| × (20 digits) | 6.8 / 7.1 | 805.7 / 1,026.7 | +799.0 |
| ÷ (20 digits) | 6.8 / 7.5 | 778.3 / 851.1 | +771.6 |
| ÷ (20 digits by 1) | 4.3 / 4.3 | 1,353.3 / 1,546.0 | +1,349.0 |
| ÷ (zero divisor) | 2.3 / 4.1 | 347.8 / 424.8 | +345.5 |
| Sort (5 digits) | 2.1 / 2.3 | 36.2 / 51.3 | +34.1 |
| Sort (20 digits) | 4.1 / 4.3 | 112.0 / 154.0 | +107.9 |

### Chromium 161.0.8219.4

| Case | Inter (µs) | Computing font (µs) | Extra median (µs) |
|---|---:|---:|---:|
| 5×7 digit | 70.0 / 145.3 | 1,910.0 / 2,458.0 | +1,840.0 |
| + (1 digit) | 35.0 / 65.0 | 562.5 / 740.5 | +527.5 |
| - (1 digit) | 30.0 / 60.0 | 495.0 / 720.0 | +465.0 |
| × (1 digit) | 30.0 / 70.0 | 600.0 / 925.8 | +570.0 |
| ÷ (1 digit) | 27.5 / 55.0 | 800.0 / 840.3 | +772.5 |
| + (4 digits) | 30.0 / 50.0 | 485.0 / 555.0 | +455.0 |
| - (4 digits) | 25.0 / 30.3 | 457.5 / 545.0 | +432.5 |
| × (4 digits) | 25.0 / 45.3 | 570.0 / 720.0 | +545.0 |
| ÷ (4 digits) | 25.0 / 40.0 | 815.0 / 865.5 | +790.0 |
| + (6 digits) | 35.0 / 60.0 | 500.0 / 590.0 | +465.0 |
| - (6 digits) | 25.0 / 50.3 | 480.0 / 655.2 | +455.0 |
| × (6 digits) | 25.0 / 40.0 | 605.0 / 700.2 | +580.0 |
| ÷ (6 digits) | 25.0 / 40.0 | 830.0 / 1,020.0 | +805.0 |
| + (20 digits) | 35.0 / 70.0 | 565.0 / 730.2 | +530.0 |
| - (20 digits) | 30.0 / 50.0 | 520.0 / 625.0 | +490.0 |
| × (20 digits) | 30.0 / 60.3 | 920.0 / 1,301.8 | +890.0 |
| ÷ (20 digits) | 35.0 / 70.0 | 1,005.0 / 1,305.0 | +970.0 |
| ÷ (20 digits by 1) | 30.0 / 45.0 | 1,562.5 / 1,700.0 | +1,532.5 |
| ÷ (zero divisor) | 25.0 / 40.0 | 430.0 / 495.0 | +405.0 |
| Sort (5 digits) | 30.0 / 55.3 | 85.0 / 130.0 | +55.0 |
| Sort (20 digits) | 30.0 / 60.0 | 180.0 / 240.3 | +150.0 |

### Firefox 162.0.1

| Case | Inter (µs) | Computing font (µs) | Extra median (µs) |
|---|---:|---:|---:|
| 5×7 digit | 100.0 / 180.0 | 1,940.0 / 2,540.0 | +1,840.0 |
| + (1 digit) | 80.0 / 120.0 | 480.0 / 620.0 | +400.0 |
| - (1 digit) | 60.0 / 120.0 | 460.0 / 702.0 | +400.0 |
| × (1 digit) | 60.0 / 100.0 | 520.0 / 702.0 | +460.0 |
| ÷ (1 digit) | 60.0 / 120.0 | 760.0 / 920.0 | +700.0 |
| + (4 digits) | 80.0 / 120.0 | 500.0 / 580.0 | +420.0 |
| - (4 digits) | 60.0 / 100.0 | 420.0 / 600.0 | +360.0 |
| × (4 digits) | 60.0 / 81.0 | 550.0 / 680.0 | +490.0 |
| ÷ (4 digits) | 60.0 / 100.0 | 760.0 / 940.0 | +700.0 |
| + (6 digits) | 60.0 / 120.0 | 480.0 / 600.0 | +420.0 |
| - (6 digits) | 60.0 / 81.0 | 420.0 / 540.0 | +360.0 |
| × (6 digits) | 60.0 / 80.0 | 540.0 / 640.0 | +480.0 |
| ÷ (6 digits) | 80.0 / 140.0 | 980.0 / 1,763.0 | +900.0 |
| + (20 digits) | 80.0 / 141.0 | 550.0 / 780.0 | +470.0 |
| - (20 digits) | 60.0 / 120.0 | 520.0 / 680.0 | +460.0 |
| × (20 digits) | 60.0 / 160.0 | 900.0 / 1,261.0 | +840.0 |
| ÷ (20 digits) | 60.0 / 141.0 | 900.0 / 1,220.0 | +840.0 |
| ÷ (20 digits by 1) | 60.0 / 120.0 | 1,440.0 / 1,940.0 | +1,380.0 |
| ÷ (zero divisor) | 60.0 / 100.0 | 460.0 / 601.0 | +400.0 |
| Sort (5 digits) | 60.0 / 120.0 | 120.0 / 200.0 | +60.0 |
| Sort (20 digits) | 60.0 / 81.0 | 180.0 / 280.0 | +120.0 |

## Reproduce

From the repository root, using the fonts in `demo/fonts`.

```sh
python -m pip install numpy fonttools uharfbuzz playwright
python -m playwright install chromium firefox
python experiments/neural/bench.py
```
