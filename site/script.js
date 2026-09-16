import { mountCoral } from './coral.js';
import { mountAtlas } from './atlas.js';
import { createReefSound } from './sound.js';
const $ = s => document.querySelector(s);
const canvas = $('#reef-canvas'), reduced = matchMedia('(prefers-reduced-motion: reduce)');
const colony = mountCoral(canvas, { seed: 3847 }), sound = createReefSound({ volume: .35 });
let seed = 3847, mode = 'reef', paused = false, busy = false;
const saved = [];
const status = message => { $('#lab-status').textContent = message; };
function motionState() {
  const stopped = paused || reduced.matches;
  colony.setMotion(!stopped);
  document.body.classList.toggle('motion-off', stopped);
  document.body.classList.toggle('reduced-motion', reduced.matches);
  $('#motion-toggle').textContent = reduced.matches ? 'Reduced motion' : paused ? 'Resume motion' : 'Pause motion';
  $('#motion-toggle').setAttribute('aria-pressed', String(stopped));
  $('#motion-toggle').disabled = reduced.matches;
}
function updateColony(nextSeed = seed, nextMode = mode) {
  seed = nextSeed; mode = nextMode; colony.setSeed(seed); colony.setMode(mode); sound.setMood(mode);
  $('#seed-input').value = seed; $('#stage-seed').textContent = 'SEED ' + seed;
  document.querySelectorAll('[data-colony-mode]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.colonyMode === mode)));
}
document.querySelectorAll('[data-colony-mode]').forEach(b => b.addEventListener('click', () => updateColony(seed, b.dataset.colonyMode)));
$('#motion-toggle').addEventListener('click', () => { paused = !paused; motionState(); });
reduced.addEventListener('change', motionState); motionState();
$('#new-colony').addEventListener('click', () => { updateColony(crypto.getRandomValues(new Uint32Array(1))[0]); status('A new possibility: ' + mode + ', seed ' + seed + '. Keep it if it speaks to you.'); });
$('#replay-seed').addEventListener('click', () => {
  const value = Number($('#seed-input').value);
  if ($('#seed-input').value === '' || !Number.isInteger(value) || value < 0 || value > 4294967295) { status('Choose a whole-number seed between 0 and 4294967295.'); return; }
  updateColony(value); status('Replaying the structure of seed ' + seed + '.');
});
function soundState() { $('#sound-toggle').textContent = sound.isPlaying ? 'Sound on ≋' : 'Sound off ◌'; $('#sound-toggle').setAttribute('aria-pressed', String(sound.isPlaying)); }
async function changeSound(stop = false) {
  if (busy) return; busy = true; $('#sound-toggle').disabled = true;
  try { if (stop) await sound.stop(); else await sound.toggle(); }
  catch { status('Sound is unavailable here. The whole experience still works silently.'); }
  finally { busy = false; $('#sound-toggle').disabled = false; soundState(); }
}
$('#sound-toggle').addEventListener('click', () => changeSound());
$('#volume').addEventListener('input', e => sound.setVolume(Number(e.target.value) / 100));
document.addEventListener('visibilitychange', () => { if (document.hidden) soundState(); });
document.addEventListener('xenia:audio-demo', e => { if (e.detail?.action === 'stop') void changeSound(true); else { sound.setMood(e.detail?.mood || 'bloom'); if (!sound.isPlaying) void changeSound(); } });
function renderSaved() {
  $('#saved-colonies').replaceChildren(...saved.map(item => {
    const figure = document.createElement('figure'); figure.className = 'saved-colony';
    const image = document.createElement('img'); image.src = item.image; image.alt = item.mode + ' colony, seed ' + item.seed;
    const caption = document.createElement('figcaption'); caption.append(item.mode.toUpperCase() + ' / ' + item.seed);
    const restore = document.createElement('button'); restore.type = 'button'; restore.textContent = 'Restore structure';
    restore.addEventListener('click', () => { updateColony(item.seed, item.mode); status('Restored seed ' + item.seed + '.'); });
    const download = document.createElement('a'); download.href = item.image; download.download = 'xenia-' + item.mode + '-' + item.seed + '.png'; download.textContent = 'Download frame ↗';
    caption.append(restore, download); figure.append(image, caption); return figure;
  }));
}
$('#save-colony').addEventListener('click', () => {
  saved.push({ seed, mode, image: canvas.toDataURL('image/png') }); if (saved.length > 2) saved.shift();
  renderSaved(); status('Kept this frame. Your two most recent compositions stay until you leave or reload.');
});
mountAtlas($('#skill-atlas'));
const prompts = {
  launch: '$xenia Help me make a launch people remember. Find the human desire behind the offer, explore genuinely different directions, and prototype the defining moment before building the whole site.',
  product: '$xenia Help this product feel unmistakably ours. Understand our users and existing identity, explore a stronger visual direction, and prove the important flows without sacrificing clarity.',
  world: '$xenia Build an immersive world around my idea. Be ambitious and use real randomness to escape the obvious. Combine imagery, interaction and optional sound, preserve the strongest experiments, and test the result.'
};
const choosePrompt = () => { $('#starter-prompt').textContent = prompts[$('#starting-point').value]; };
$('#starting-point').addEventListener('change', choosePrompt); choosePrompt();
async function copy(text) { try { await navigator.clipboard.writeText(text); $('#copy-status').textContent = 'Copied. Bring it to your agent.'; } catch { $('#copy-status').textContent = 'Clipboard unavailable. Select and copy the text above.'; } }
$('#copy-install').addEventListener('click', () => copy($('.install-code code').textContent));
$('#copy-prompt').addEventListener('click', () => copy($('#starter-prompt').textContent));
