// Playwright evaluates this in an isolated page. All font bytes are local.
async ({ fonts, cases, warmup, loads }) => {
  if (!crossOriginIsolated) throw Error("Expected high-resolution timers");
  const load = {};
  for (const [family, encoded] of Object.entries(fonts)) {
    const bytes = Uint8Array.from(atob(encoded), c => c.charCodeAt(0));
    const timings = [];
    for (let i = 0; i <= loads; i++) {
      const start = performance.now();
      const face = new FontFace(family, bytes);
      await face.load();
      timings.push((performance.now() - start) * 1000);
      if (i === loads) document.fonts.add(face);
    }
    load[family] = timings.slice(1);
  }

  const span = document.createElement("span");
  span.style.cssText = "position:absolute;white-space:pre;font-feature-settings:'calt' 1";
  document.body.append(span);
  function measure(font, text, size) {
    // Each run uses a fresh size for both fonts, even for one-digit repeats.
    span.textContent = "";
    span.style.fontFamily = font;
    span.style.fontSize = size + "px";
    span.getBoundingClientRect();
    const start = performance.now();
    span.textContent = text;
    const width = span.getBoundingClientRect().width;
    return { width, time: (performance.now() - start) * 1000 };
  }

  const shape = {};
  for (const [name, [font, texts]] of Object.entries(cases)) {
    const samples = { Inter: [], [font]: [] };
    for (const [i, text] of texts.entries()) {
      const pair = {};
      for (const family of i % 2 ? [font, "Inter"] : ["Inter", font]) {
        const { width, time } = measure(family, text, 24 + i / 8);
        pair[family] = width;
        if (i >= warmup) samples[family].push(time);
      }
      // A rejected GSUB table would otherwise produce deceptively fast times.
      if (font === "Abacus" && !text.startsWith("sort:") && pair[font] <= pair.Inter)
        throw Error("Missing arithmetic answer for " + text);
      if (font === "NeuralDigits" && pair[font] === pair.Inter)
        throw Error("Missing digit network for " + text);
    }
    shape[name] = [samples.Inter, samples[font]];
  }
  return { load, shape };
}
