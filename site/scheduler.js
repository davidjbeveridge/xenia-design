export function createScheduler({ shouldRun, onFrame, requestFrame = requestAnimationFrame, cancelFrame = cancelAnimationFrame }) {
  let frameId = null;
  let lastTime = null;
  function tick(time) {
    frameId = null;
    if (!shouldRun()) return;
    const delta = lastTime === null ? 0 : time - lastTime;
    lastTime = time;
    onFrame(time, delta);
    if (shouldRun()) frameId = requestFrame(tick);
  }
  return {
    restart() {
      if (frameId !== null) cancelFrame(frameId);
      frameId = null;
      lastTime = null;
      if (shouldRun()) frameId = requestFrame(tick);
    },
    stop() {
      if (frameId !== null) cancelFrame(frameId);
      frameId = null;
    },
    get lastTime() { return lastTime; },
    get pending() { return frameId !== null; }
  };
}
