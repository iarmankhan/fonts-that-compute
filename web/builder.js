// Talks to the build worker. Only the newest request matters, so anything older is dropped.

export function createBuilder({ onReady, onFailed }) {
  const worker = new Worker(new URL("./worker.js", import.meta.url), { type: "module" });
  let running = null;
  let waiting = null;

  function next() {
    running = waiting;
    waiting = null;
    if (running) worker.postMessage(running.request);
  }

  worker.onmessage = ({ data }) => {
    if (data.type === "ready") return onReady();
    if (data.type === "failed") return onFailed(data.error);
    running.resolve(waiting ? null : data);
    next();
  };
  worker.onerror = (event) => {
    event.preventDefault();
    onFailed("download failed");
  };

  /** Resolves with the build result, or null when a newer request replaced this one. */
  return function build(request) {
    return new Promise((resolve) => {
      waiting?.resolve(null);
      waiting = { request, resolve };
      if (!running) next();
    });
  };
}
