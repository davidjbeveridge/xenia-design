/* Optional, deliberately synthesized reef ambience. It never starts by itself. */

const MOODS = {
  reef: { pad: [65.41, 77.78, 98, 146.83], tide: 0.055, bell: [261.63, 392, 523.25] },
  specimen: { pad: [65.41, 77.78, 116.54, 146.83], tide: 0.035, bell: [293.66, 349.23, 440] },
  bloom: { pad: [65.41, 98, 155.56, 196], tide: 0.075, bell: [261.63, 329.63, 493.88] }
};
const MAX_BELLS = 2;
const clamp = (value, min, max) => Math.max(min, Math.min(max, Number(value) || 0));

function getAudioContext(options) {
  const Ctor = options.AudioContext || globalThis.AudioContext || globalThis.webkitAudioContext;
  if (!Ctor) throw new Error('Web Audio is unavailable in this browser');
  return new Ctor();
}

export function createReefSound(options = {}) {
  let mood = MOODS[options.mood] ? options.mood : 'reef';
  let volume = clamp(options.volume ?? 1, 0, 1);
  let context = null;
  let master = null;
  let compressor = null;
  let pad = [];
  let tide = null;
  let bellTimer = null;
  let bells = new Set();
  let playing = false;
  let destroyed = false;
  let startToken = 0;
  let startContext = null;

  const now = () => context?.currentTime ?? 0;
  const setParam = (param, value, time = now()) => param?.setValueAtTime?.(value, time);
  const rampParam = (param, value, duration = 0.5) => {
    if (!param) return;
    param.cancelScheduledValues?.(now());
    param.linearRampToValueAtTime?.(value, now() + duration);
  };
  const outputLevel = () => 0.12 * volume;

  function updateMood() {
    if (!playing) return;
    const config = MOODS[mood];
    pad.forEach((voice, index) => {
      voice.osc.frequency.setTargetAtTime?.(config.pad[index], now(), 1.2);
      voice.osc.frequency.value = config.pad[index];
    });
    tide?.depth.setTargetAtTime?.(config.tide, now(), 1.2);
  }

  function createBell() {
    if (!playing || !context || bells.size >= MAX_BELLS) return;
    const osc = context.createOscillator();
    const gain = context.createGain();
    const t = now();
    const frequency = MOODS[mood].bell[bells.size % MOODS[mood].bell.length];
    osc.type = 'sine';
    setParam(osc.frequency, frequency, t);
    setParam(gain.gain, 0, t);
    gain.gain.linearRampToValueAtTime?.(0.025, t + 0.035);
    gain.gain.exponentialRampToValueAtTime?.(0.0001, t + 2.4);
    osc.connect(gain); gain.connect(master);
    const voice = { osc, gain };
    bells.add(voice);
    osc.onended = () => {
      bells.delete(voice);
      osc.disconnect?.(); gain.disconnect?.();
    };
    osc.start(t); osc.stop(t + 2.5);
  }

  function buildGraph() {
    context = getAudioContext(options);
    master = context.createGain();
    compressor = context.createDynamicsCompressor();
    setParam(master.gain, 0, now());
    setParam(compressor.threshold, -24); setParam(compressor.knee, 18);
    setParam(compressor.ratio, 3); setParam(compressor.attack, 0.03); setParam(compressor.release, 0.4);
    master.connect(compressor); compressor.connect(context.destination);

    const config = MOODS[mood];
    const tideDepth = context.createGain();
    setParam(tideDepth.gain, 1);
    const lfo = context.createOscillator();
    const depth = context.createGain();
    setParam(lfo.frequency, 0.055); setParam(depth.gain, config.tide);
    lfo.connect(depth); depth.connect(tideDepth.gain);
    lfo.start(); tide = { oscillator: lfo, gain: tideDepth, depth };
    config.pad.forEach((frequency, index) => {
      const osc = context.createOscillator();
      const gain = context.createGain();
      osc.type = index === 1 ? 'triangle' : 'sine';
      setParam(osc.frequency, frequency);
      setParam(gain.gain, [0.08, 0.045, 0.055, 0.035][index]);
      osc.connect(gain); gain.connect(tideDepth); tideDepth.connect(master);
      osc.start(); pad.push({ osc, gain });
    });
    rampParam(master.gain, outputLevel(), 1.4);
    bellTimer = setInterval(createBell, options.bellInterval ?? 5600);
  }

  async function stop() {
    startToken += 1;
    startContext = null;
    if (!context) { playing = false; return; }
    const oldContext = context;
    playing = false;
    if (bellTimer !== null) clearInterval(bellTimer);
    bellTimer = null;
    rampParam(master?.gain, 0, 0.35);
    const stopAt = (oldContext.currentTime || 0) + 0.4;
    [...pad.map(v => v.osc), tide?.oscillator, ...[...bells].map(v => v.osc)].filter(Boolean).forEach(voice => voice.stop?.(stopAt));
    pad.forEach(v => { v.osc.disconnect?.(); v.gain.disconnect?.(); });
    tide?.oscillator.disconnect?.(); tide?.depth.disconnect?.(); tide?.gain.disconnect?.();
    pad = []; tide = null; bells.clear();
    master?.disconnect?.(); compressor?.disconnect?.(); master = null; compressor = null;
    context = null;
    await oldContext.suspend?.();
    await oldContext.close?.();
  }

  async function toggle() {
    if (destroyed) return false;
    if (playing) { await stop(); return false; }
    if (startContext) { await stop(); return false; }
    buildGraph();
    const token = ++startToken;
    const current = context;
    startContext = current;
    try { await current.resume?.(); }
    catch (error) {
      if (context === current) { await stop(); throw error; }
      return false;
    }
    if (destroyed || token !== startToken || context !== current) return false;
    startContext = null;
    playing = true;
    return true;
  }

  const onDemo = event => {
    const requested = event?.detail?.mood;
    if (MOODS[requested]) { mood = requested; updateMood(); }
  };
  const onVisibility = () => {
    if (globalThis.document?.hidden) void stop();
  };
  globalThis.addEventListener?.('xenia:audio-demo', onDemo);
  globalThis.document?.addEventListener?.('visibilitychange', onVisibility);

  return {
    toggle,
    stop,
    setVolume(value) { volume = clamp(value, 0, 1); if (playing) rampParam(master?.gain, outputLevel(), 0.25); },
    setMood(value) { if (MOODS[value]) { mood = value; updateMood(); } },
    get isPlaying() { return playing; },
    destroy() { destroyed = true; globalThis.removeEventListener?.('xenia:audio-demo', onDemo); globalThis.document?.removeEventListener?.('visibilitychange', onVisibility); void stop(); }
  };
}

export { MOODS };
