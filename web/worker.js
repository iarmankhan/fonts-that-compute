// Runs engine/voicefont.py off the main thread. One request in, one reply out.
import { loadPyodide } from "https://cdn.jsdelivr.net/pyodide/v0.29.3/full/pyodide.mjs";

const ENGINE_URL = new URL("../engine/voicefont.py", import.meta.url);

async function start() {
  const [pyodide, response] = await Promise.all([loadPyodide(), fetch(ENGINE_URL, { cache: "no-cache" })]);
  if (!response.ok) throw new Error(`engine/voicefont.py returned ${response.status}. Serve the project folder, not web/.`);
  await pyodide.loadPackage("fonttools", { messageCallback: () => {} });
  pyodide.FS.writeFile("voicefont.py", await response.text());
  return pyodide.runPython(`
import sys
sys.path.insert(0, ".")
from voicefont import VoiceFontError, build_font

def build(base, phrases, family, color, license_text):
    try:
        data, report = build_font(base.to_bytes(), phrases.to_py(), family, color, license_text)
        return {"ok": True, "data": data, **report}
    except VoiceFontError as error:
        return {"ok": False, "error": str(error)}
    except Exception:
        return {"ok": False, "error": "This font could not be built. The base font may be damaged, or the list too long for it."}
build
`);
}

const engine = start();
engine.then(
  () => postMessage({ type: "ready" }),
  (error) => postMessage({ type: "failed", error: error.message }),
);

onmessage = async ({ data: request }) => {
  const build = await engine;
  const proxy = build(new Uint8Array(request.base), request.phrases, request.family, request.color, request.licenseText);
  const result = proxy.toJs({ dict_converter: Object.fromEntries });
  proxy.destroy();
  postMessage({ type: "built", ...result }, result.ok ? [result.data.buffer] : []);
};
