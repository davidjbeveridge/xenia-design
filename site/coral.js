/* Xenia coral: a small, deterministic 2D organism renderer. */
const MODES = {
  reef: { count: 30, spread: 1.18, scale: 1, camera: { x: 0, y: 0, zoom: 1 } },
  specimen: { count: 13, spread: .78, scale: 1.48, camera: { x: .08, y: .02, zoom: 1.12 } },
  bloom: { count: 19, spread: .98, scale: 1.2, camera: { x: -.02, y: -.08, zoom: 1.25 } }
};

const clamp = (n, a, b) => Math.max(a, Math.min(b, n));
function rng(seed) {
  let a = (Number(seed) >>> 0) || 1;
  return () => { a = (a * 1664525 + 1013904223) >>> 0; return a / 4294967296; };
}
function hashSeed(seed) { const n = Number(seed); return Number.isFinite(n) ? (n >>> 0) : 3847; }

/** Create stable geometry. Geometry is intentionally separate from drawing for replay/testing. */
export function buildColony(seed = 3847, mode = 'reef', width = 1000, height = 700) {
  const config = MODES[mode] || MODES.reef, random = rng(seed);
  const mobile = width < 560;
  const count = Math.max(7, Math.round(config.count * (mobile ? .23 : 1)));
  const branches = [];
  for (let i = 0; i < count; i++) {
    const layer = i % 3;
    const x = (.08 + random() * .84) * width;
    const base = height * (.9 + (random() - .5) * .12);
    // Leave enough stalk to lift the crowns into the water column; the crown is the hero.
    const heightRatio = (.3 + random() * .34) * config.scale * (layer === 0 ? .84 : layer === 2 ? 1.02 : 1);
    const stem = height * heightRatio;
    const lean = (random() - .5) * width * .24 * config.spread;
    // Xenia crowns read as a repeated eight-fold fan, rather than a loose spray.
    const arms = 8;
    const crownScale = layer === 2 ? 2.25 : layer === 1 ? 1.5 : 1.05;
    const tentacles = [];
    for (let j = 0; j < arms; j++) {
      const t = arms === 1 ? .5 : j / (arms - 1);
      const angle = Math.PI * 2 * t + (random() - .5) * .16;
      const len = (35 + random() * 48) * config.scale * crownScale * (1 - layer * .08);
      const spread = (random() - .5) * 13;
      const pinnules = [];
      for (let k = 0; k < 8; k++) {
        const at = .12 + k * .105 + random() * .035;
        // Two opposing leaflets at each node are the characteristic feathery edge.
        pinnules.push({ at, side: -1, size: 4 + random() * 3.5 });
        pinnules.push({ at, side: 1, size: 4 + random() * 3.5 });
      }
      tentacles.push({ angle, len, spread, phase: random() * Math.PI * 2, pinnules, crownScale });
    }
    branches.push({ x, base, stem, lean, width: (4 + random() * 8) * config.scale * (layer === 2 ? 1.22 : 1), layer, phase: random() * Math.PI * 2, arms: tentacles });
  }
  return { seed: hashSeed(seed), mode: MODES[mode] ? mode : 'reef', width, height, branches };
}

function pathRound(ctx, points) { ctx.beginPath(); ctx.moveTo(points[0][0], points[0][1]); for (let i = 1; i < points.length; i++) ctx.lineTo(points[i][0], points[i][1]); }
function drawBranch(ctx, b, time, intensity, pointer, config) {
  const pump = Math.sin(time * .00115 + b.phase) * .09 * intensity;
  const x = b.x + pointer.x * (1 - b.layer * .25), y = b.base;
  const top = [x + b.lean + pointer.x * 8, y - b.stem * (1 + pump)];
  const mid = [x + b.lean * .42, y - b.stem * .52];
  const alpha = [.23, .55, .82][b.layer];
  ctx.save();
  ctx.globalAlpha = alpha; ctx.lineCap = 'round';
  ctx.shadowBlur = b.layer === 2 ? 0 : 10; ctx.shadowColor = '#c995e7';
  const grad = ctx.createLinearGradient(x, y, top[0], top[1]);
  grad.addColorStop(0, '#553f83'); grad.addColorStop(.6, '#b88ad3'); grad.addColorStop(1, '#ffd0bf');
  ctx.strokeStyle = grad; ctx.lineWidth = b.width;
  ctx.beginPath(); ctx.moveTo(x, y); ctx.bezierCurveTo(x + b.lean * .08, y - b.stem * .2, mid[0] - b.lean * .18, mid[1] + b.stem * .12, mid[0], mid[1]); ctx.bezierCurveTo(mid[0] + b.lean * .18, mid[1] - b.stem * .12, top[0] - b.lean * .12, top[1] + b.stem * .12, top[0], top[1]); ctx.stroke();
  ctx.shadowBlur = 0; ctx.strokeStyle = 'rgba(255,205,196,.42)'; ctx.lineWidth = Math.max(1, b.width * .22);
  ctx.beginPath(); ctx.moveTo(x - b.width * .15, y); ctx.bezierCurveTo(mid[0] - b.lean * .1, mid[1] + b.stem * .12, top[0] - b.lean * .1, top[1] + b.stem * .08, top[0], top[1]); ctx.stroke();
  for (const arm of b.arms) {
    const openness = 1 + Math.sin(time * .00165 + arm.phase + b.phase) * .13 * intensity;
    const root = [top[0] + Math.cos(arm.angle) * b.width * .7, top[1] + Math.sin(arm.angle) * b.width * .7];
    const tip = [root[0] + Math.cos(arm.angle) * arm.len * openness + pointer.x * (7 - b.layer * 2), root[1] + Math.sin(arm.angle) * arm.len * openness * .62 + pointer.y * (7 - b.layer * 2)];
    ctx.strokeStyle = b.layer === 2 ? '#f7b0ad' : '#d9a8e7'; ctx.lineWidth = Math.max(2.2, b.width * .46); ctx.globalAlpha = alpha * .92;
    ctx.beginPath(); ctx.moveTo(root[0], root[1]); ctx.bezierCurveTo(root[0] + (tip[0] - root[0]) * .32 + arm.spread, root[1] + (tip[1] - root[1]) * .18 - 5, root[0] + (tip[0] - root[0]) * .75 - arm.spread, root[1] + (tip[1] - root[1]) * .82 + 5, tip[0], tip[1]); ctx.stroke();
    for (const p of arm.pinnules) {
      const px = root[0] + (tip[0] - root[0]) * p.at, py = root[1] + (tip[1] - root[1]) * p.at;
      const nx = -(tip[1] - root[1]) / Math.max(1, arm.len) * p.side, ny = (tip[0] - root[0]) / Math.max(1, arm.len) * p.side;
      const plen = p.size * 3.2 * (1 + Math.sin(time * .0014 + p.at * 6 + arm.phase) * .16 * intensity);
      // Filled, tapered leaflets: broad at the node, curling to a translucent point.
      const tx = (tip[0] - root[0]) / Math.max(1, arm.len), ty = (tip[1] - root[1]) / Math.max(1, arm.len);
      const leafWidth = Math.max(3.2, b.width * .42);
      ctx.fillStyle = p.side > 0 ? 'rgba(132,227,216,.78)' : 'rgba(247,192,174,.82)'; ctx.globalAlpha = alpha * .9;
      ctx.beginPath();
      ctx.moveTo(px - tx * leafWidth * .5, py - ty * leafWidth * .5);
      ctx.quadraticCurveTo(px + nx * plen * .62 - tx * leafWidth * .25, py + ny * plen * .62 - ty * leafWidth * .25, px + nx * plen, py + ny * plen);
      ctx.quadraticCurveTo(px + nx * plen * .72 + tx * leafWidth * .35, py + ny * plen * .72 + ty * leafWidth * .35, px + tx * leafWidth * .5, py + ty * leafWidth * .5);
      ctx.closePath(); ctx.fill();
      ctx.strokeStyle = 'rgba(255,239,224,.52)'; ctx.lineWidth = .7; ctx.globalAlpha = alpha * .7;
      ctx.beginPath(); ctx.moveTo(px, py); ctx.quadraticCurveTo(px + nx * plen * .55, py + ny * plen * .55, px + nx * plen * .82, py + ny * plen * .82); ctx.stroke();
    }
  }
  ctx.restore();
}

export function mountCoral(canvas, options = {}) {
  if (!canvas || typeof canvas.getContext !== 'function') return { setSeed() {}, setMode() {}, setMotion() {}, setIntensity() {}, destroy() {}, snapshotState: () => ({ seed: 3847, mode: 'reef', time: 0, camera: { x: 0, y: 0, zoom: 1 } }) };
  const ctx = canvas.getContext('2d'); if (!ctx) return { setSeed() {}, setMode() {}, setMotion() {}, setIntensity() {}, destroy() {}, snapshotState: () => ({ seed: 3847, mode: 'reef', time: 0, camera: { x: 0, y: 0, zoom: 1 } }) };
  let seed = hashSeed(options.seed ?? 3847), mode = MODES[options.mode] ? options.mode : 'reef', intensity = clamp(Number(options.intensity ?? 1) || 0, 0, 2), motion = options.motion !== false, destroyed = false, raf = 0, time = 0, lastFrame = null, width = 1, height = 1, dpr = 1, pointer = { x: 0, y: 0 }, colony;
  const mediaQuery = typeof matchMedia === 'function' ? matchMedia('(prefers-reduced-motion: reduce)') : null;
  let reduced = Boolean(mediaQuery?.matches);
  const canAnimate = () => motion && !reduced && !(typeof document !== 'undefined' && document.hidden) && !destroyed;
  const resize = () => { width = Math.max(1, canvas.clientWidth || canvas.width || 1); height = Math.max(1, canvas.clientHeight || canvas.height || 1); dpr = Math.min(2, globalThis.devicePixelRatio || 1); canvas.width = width * dpr; canvas.height = height * dpr; colony = buildColony(seed, mode, width, height); draw(); };
  const draw = () => { if (!colony) return; ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, width, height); ctx.save(); const c = MODES[mode].camera; ctx.translate(width * (.5 + c.x), height * (.5 + c.y)); ctx.scale(c.zoom, c.zoom); ctx.translate(-width / 2, -height / 2); for (let layer = 0; layer < 3; layer++) colony.branches.filter(b => b.layer === layer).forEach(b => drawBranch(ctx, b, time, intensity, pointer, MODES[mode])); ctx.restore(); };
  const frame = now => { raf = 0; if (!canAnimate()) { lastFrame = null; return; } if (lastFrame !== null) time += Math.min(80, Math.max(0, now - lastFrame)); lastFrame = now; draw(); raf = requestAnimationFrame(frame); };
  const restart = () => { if (!raf && canAnimate()) raf = requestAnimationFrame(frame); };
  const move = e => { const r = canvas.getBoundingClientRect(); pointer.x = clamp((e.clientX - r.left) / r.width * 2 - 1, -1, 1); pointer.y = clamp((e.clientY - r.top) / r.height * 2 - 1, -1, 1); if (!canAnimate()) draw(); };
  const visibility = () => { if (canAnimate()) restart(); else { lastFrame = null; if (raf) { cancelAnimationFrame(raf); raf = 0; } } };
  const reducedChange = event => { reduced = Boolean(event.matches); visibility(); };
  const observer = typeof ResizeObserver === 'function' ? new ResizeObserver(resize) : null; observer?.observe(canvas); canvas.addEventListener('pointermove', move, { passive: true }); if (typeof document !== 'undefined') document.addEventListener('visibilitychange', visibility); mediaQuery?.addEventListener?.('change', reducedChange); resize(); restart();
  return { setSeed(v) { seed = hashSeed(v); colony = buildColony(seed, mode, width, height); draw(); }, setMode(v) { if (MODES[v]) { mode = v; colony = buildColony(seed, mode, width, height); draw(); } }, setMotion(v) { motion = Boolean(v); if (motion) restart(); else { lastFrame = null; if (raf) { cancelAnimationFrame(raf); raf = 0; } } }, setIntensity(v) { intensity = clamp(Number(v) || 0, 0, 2); draw(); }, destroy() { destroyed = true; lastFrame = null; if (raf) cancelAnimationFrame(raf); observer?.disconnect(); canvas.removeEventListener('pointermove', move); if (typeof document !== 'undefined') document.removeEventListener('visibilitychange', visibility); mediaQuery?.removeEventListener?.('change', reducedChange); }, snapshotState() { return { seed, mode, time, camera: { ...MODES[mode].camera }, intensity, motion }; } };
}

export { MODES };
