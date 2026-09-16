import { skills, stages } from './skills-data.js';
import { mountSpecimen } from './specimens.js';

const el = (tag, attrs = {}, html = '') => { const node = document.createElement(tag); Object.entries(attrs).forEach(([key, value]) => { if (key === 'class') node.className = value; else if (key === 'text') node.textContent = value; else node.setAttribute(key, value); }); if (html) node.innerHTML = html; return node; };
const button = (text, attrs = {}) => el('button', { type: 'button', ...attrs }, text);
const result = (node, text) => { node.textContent = text; };

function demoMarkup(skill) {
  const n = '<span class="atlas-result" data-result aria-live="polite"></span>';
  const map = {
    entrypoint: `<label>Ask Xenia to <select data-entrypoint-job><option>reshape this page</option><option>find a stronger direction</option><option>prove this release</option></select></label><button data-action="entrypoint">Assemble route</button>${n}`,
    setup: `<label>Project shape <select data-setup><option>New identity</option><option>Existing system</option><option>Inherited repo</option></select></label><label>Constraint <select data-constraint><option>Local only</option><option>No spend</option><option>Needs browser proof</option></select></label><button data-action="setup">Build setup plan</button>${n}`,
    directions: `<div class="atlas-options" role="group" aria-label="Direction candidates"><button class="atlas-choice" aria-pressed="true" data-direction="tideline">TIDELINE</button><button class="atlas-choice" aria-pressed="false" data-direction="archive">ARCHIVE</button><button class="atlas-choice" aria-pressed="false" data-direction="signal">SIGNAL</button></div><div class="atlas-specimen" data-direction-result>Choose a direction to inspect its audience moment.</div>`,
    ambition: `<label>Ordinary input <select data-ambition-input><option>threshold</option><option>reciprocity</option><option>latency</option></select></label><button data-action="amplify">Amplify relationship</button>${n}`,
    lab: `<label>Density <input type="range" min="1" max="5" value="2" data-lab-density></label><button data-action="variant">Compare illustration</button><div class="atlas-meter"><i data-lab-meter></i></div>${n}`,
    media: `<label>Need <select data-media-need><option>Image</option><option>Motion</option><option>Music</option></select></label><label>Boundary <select data-media-boundary><option>Local and no-spend</option><option>Approved provider</option></select></label><button data-action="route">Route capability</button>${n}`,
    music: `<div class="atlas-options"><button data-action="audio">Cue tide transition</button><button data-action="audio-stop">Stop cue</button></div><p class="atlas-result" data-audio-result>No autoplay. A user action can dispatch <code>xenia:audio-demo</code>.</p>`,
    multimodal: `<div class="atlas-options" role="group" aria-label="Choose medium"><button class="atlas-choice" data-medium="Web" aria-pressed="true">Web</button><button class="atlas-choice" data-medium="Print" aria-pressed="false">Print</button><button class="atlas-choice" data-medium="Motion" aria-pressed="false">Motion</button></div><div class="atlas-specimen" data-medium-result>Web / coral line / generous rest</div>`,
    brief: `<label>Audience <input data-brief-audience value="curious funders"></label><label>Feeling <input data-brief-feeling value="quiet urgency"></label><button data-action="brief">Forge brief</button>${n}`,
    entropy: `<label>Label <input data-seed value="tide-01"></label><button data-action="entropy">Draw real entropy</button><div class="atlas-demo-note">Each draw uses browser crypto; the label is not a replay seed.</div><div class="atlas-swatches" data-entropy-result aria-live="polite"></div>`,
    director: `<label>Brief <input data-director-brief value="coral story"></label><button data-action="director">Route brief</button><div class="atlas-specimen" data-director-result>Setup → direction → proof</div>`,
    imagery: `<label>Crop <select data-crop><option value="wide">Wide / horizon</option><option value="close">Close / texture</option><option value="portrait">Portrait / witness</option></select></label><button data-action="crop">Apply treatment</button><div class="atlas-image-frame"><img src="assets/coral-hero.png" alt="Coral reef detail used as an image-enrichment illustration" data-crop-image></div><div class="atlas-specimen" data-crop-result>Wide / horizon · image carries the story</div>`,
    motion: `<div class="atlas-control-row"><button data-action="motion">Pulse</button><label><input type="checkbox" data-reduced> reduced motion</label></div><div class="atlas-pulse" data-pulse aria-label="Motion illustration"></div>`,
    subtraction: `<button data-action="subtract">Subtract low-value elements</button><div class="atlas-clutter" data-clutter><span>signal</span><span>badge</span><span>evidence</span><span>sparkle</span><span>action</span><span>duplicate</span></div>`,
    tell: `<button data-action="tell">Run pattern pass</button><div data-tell-result>${['Centered hero: keep if intentional','Repeated pills: reduce','Glow without state: investigate'].map(x => `<div class="atlas-annotation">${x}</div>`).join('')}</div>`,
    copy: `<label>Before <input data-copy value="We help brands grow online."></label><button data-action="copy">Polish copy</button><div class="atlas-specimen" data-copy-result>Next action will appear here.</div>`,
    proof: `<label>Viewport <select data-viewport><option>1440 × 900</option><option>390 × 844</option></select></label><button data-action="proof">Preview checklist</button><div class="atlas-demo-note">Illustrative checklist only; no browser inspection runs here.</div>${n}`,
    critic: `<button data-action="critic">Annotate candidate</button><div data-critic-result><div class="atlas-annotation">Hierarchy: make the first decision visible.</div></div>`,
    gate: `<div class="atlas-checks"><label class="atlas-check"><input type="checkbox" data-gate> Functional evidence</label><label class="atlas-check"><input type="checkbox" data-gate> Narrow render</label><label class="atlas-check"><input type="checkbox" data-gate> Accessibility names</label></div><button data-action="gate">Compile declared checks</button>${n}`
  };
  return map[skill.demo] || '<p class="atlas-empty">This illustration has no controls.</p>';
}

function wireDemo(demo, skill) {
  const $ = s => demo.querySelector(s); const $$ = s => [...demo.querySelectorAll(s)];
  const out = $('[data-result]');
  if (skill.demo === 'imagery') { const frame = $('[data-crop-image]')?.parentElement; const image = $('[data-crop-image]'); if (frame && image) { frame.style.cssText = 'width:min(100%,34rem);aspect-ratio:16/7;overflow:hidden;background:#18343a;margin:.8rem 0'; image.style.cssText = 'display:block;width:100%;height:100%;object-fit:cover;object-position:50% 42%;transition:object-position .35s'; } }
  demo.addEventListener('click', event => {
    const target = event.target.closest('button'); if (!target) return;
    if (target.dataset.direction) { $$('[data-direction]').forEach(x => x.setAttribute('aria-pressed', String(x === target))); const copy = { tideline: 'TIDELINE · scroll as current · the page changes with a witness', archive: 'ARCHIVE · labeled fragments · the audience assembles the evidence', signal: 'SIGNAL · one clear pulse · urgency arrives before explanation' }; $('[data-direction-result]').textContent = copy[target.dataset.direction]; }
    if (target.dataset.medium) { $$('[data-medium]').forEach(x => x.setAttribute('aria-pressed', String(x === target))); $('[data-medium-result]').textContent = `${target.dataset.medium} / coral line / ${target.dataset.medium === 'Print' ? 'ink spread' : target.dataset.medium === 'Motion' ? 'time as material' : 'generous rest'}`; }
    const action = target.dataset.action;
    if (action === 'setup') result(out, `Inspect ${$('select[data-setup]').value}; record ${$('select[data-constraint]').value}; defer credentials.`);
    if (action === 'entrypoint') result(out, `Xenia route: setup → invention → shape → proof for ${$('select[data-entrypoint-job]').value}.`);
    if (action === 'amplify') result(out, `${$('select[data-ambition-input]').value} becomes a behavior: the interface waits, answers, and remembers.`);
    if (action === 'variant') { $('[data-lab-meter]').style.width = `${Number($('[data-lab-density]').value) * 18 + 10}%`; result(out, 'Illustrative candidate compared at a matched density; no archive is written by this demo.'); }
    if (action === 'route') result(out, `${$('select[data-media-need]').value} → ${$('select[data-media-boundary]').value}; no provider call made.`);
    if (action === 'audio') { result($('[data-audio-result]'), 'Cue plan armed; dispatching a local, user-initiated event.'); demo.dispatchEvent(new CustomEvent('xenia:audio-demo', { bubbles: true, detail: { cue: 'tide-transition', action: 'start', mood: 'quiet urgency' } })); }
    if (action === 'audio-stop') { result($('[data-audio-result]'), 'Cue stopped; the visual remains fully usable without sound.'); demo.dispatchEvent(new CustomEvent('xenia:audio-demo', { bubbles: true, detail: { cue: 'tide-transition', action: 'stop', mood: 'quiet urgency' } })); }
    if (action === 'brief') result(out, `Brief: ${$('input[data-brief-audience]').value} / ${$('input[data-brief-feeling]').value} / one defining moment / reduced motion included.`);
    if (action === 'entropy') { const seed = $('input[data-seed]').value; const bytes = new Uint8Array(6); crypto.getRandomValues(bytes); const destination = $('[data-entropy-result]'); destination.replaceChildren(...[...bytes].map((v, i) => { const swatch = el('span', { class: 'atlas-swatch' }); swatch.style.background = `hsl(${v * 1.4} 55% 68%)`; swatch.append(document.createTextNode(`${seed}-${i + 1}`), document.createElement('br'), document.createTextNode(String(v))); return swatch; })); }
    if (action === 'director') $('[data-director-result]').textContent = `“${$('input[data-director-brief]').value}” → setup → directions → proof (orchestrated locally).`;
    if (action === 'crop') { const crop = $('select[data-crop]').value; const image = $('[data-crop-image]'); const treatments = { wide: ['Wide / horizon', '50% 42%', '16 / 7'], close: ['Close / texture', '68% 54%', '4 / 3'], portrait: ['Portrait / witness', '34% 50%', '3 / 4'] }; const [label, position, ratio] = treatments[crop]; image.style.objectPosition = position; image.parentElement.style.aspectRatio = ratio; $('[data-crop-result]').textContent = `${label} · object-position ${position} · crop carries the focal job.`; }
    if (action === 'motion') $('[data-pulse]').classList.toggle('atlas-still', $('[data-reduced]').checked);
    if (action === 'subtract') $('[data-clutter]').classList.toggle('atlas-reduced');
    if (action === 'tell') $('[data-tell-result]').insertAdjacentHTML('beforeend', '<div class="atlas-annotation">Vague CTA: replace with the next action.</div>');
    if (action === 'copy') $('[data-copy-result]').textContent = `Before: “${$('input[data-copy]').value}” → After: “Make the launch they talk about.”`;
    if (action === 'proof') result(out, `${$('select[data-viewport]').value}: illustrative checklist preview — overflow, names, and visible copy are not actually inspected here.`);
    if (action === 'critic') $('[data-critic-result]').insertAdjacentHTML('beforeend', '<div class="atlas-annotation">Contrast: preserve the coral accent, shorten the paragraph.</div>');
    if (action === 'gate') { const checks = $$('[data-gate]'); result(out, checks.every(c => c.checked) ? 'PASS · only the three declared checks are supplied.' : `FAIL · ${checks.filter(c => !c.checked).length} declared check(s) remain unproven.`); }
  });
  demo.querySelectorAll('input[data-reduced]').forEach(input => input.addEventListener('change', () => { $('[data-pulse]').classList.toggle('atlas-still', input.checked); }));
}

const outcomes = {
  entrypoint: ['Your idea.', 'More alive.', 'Start with a feeling. Bring a whole creative practice to making it real.'],
  director: ['Different talents.', 'One direction.', 'Find the right collaborators for the thing you want to make.'],
  setup: ['Less setup.', 'More starting.', 'Know what is available, what matters, and what comes next.'],
  brief: ['Find the heart.', 'Then build.', 'Turn a promising thought into a direction you can actually follow.'],
  directions: ['One idea.', 'Other worlds.', 'Change the visual language. See how differently the same idea can feel.'],
  ambition: ['Good is a start.', 'Go further.', 'Find the relationship that turns a nice surface into an experience.'],
  entropy: ['Break the habit.', 'Find the spark.', 'Real randomness opens a door. Your taste decides what gets through.'],
  lab: ['Try the strange.', 'Keep the strong.', 'Compare possibilities before polishing the wrong one.'],
  media: ['The idea first.', 'The medium next.', 'Choose images, motion or sound for what they make possible.'],
  music: ['Give the moment', 'a heartbeat.', 'A little sound can change the whole atmosphere. Silence stays an option.'],
  multimodal: ['One identity.', 'Everywhere.', 'A visual idea should still feel like yours when it changes medium.'],
  imagery: ['Make them', 'feel it.', 'Framing, texture and light turn a picture into a point of view.'],
  motion: ['Not just moving.', 'Meaningful.', 'Use rhythm and response to make the interface feel alive.'],
  subtraction: ['Lose the noise.', 'Keep the nerve.', 'Make the important thing impossible to miss.'],
  tell: ['Less default.', 'More you.', 'Catch the patterns that make good work feel interchangeable.'],
  copy: ['Less explaining.', 'More feeling.', 'Say what people want to hear—and what they need to do next.'],
  proof: ['Beautiful here.', 'Works there.', 'Carry the idea into real screens, real states and real use.'],
  critic: ['A fresh pair', 'of eyes.', 'See the gap between what you intended and what actually lands.'],
  gate: ['Ready to show.', 'Ready to use.', 'Bring the evidence together. Know what is done and what is not.']
};

export function mountAtlas(container) {
  if (!container) throw new Error('mountAtlas requires a container');
  container.replaceChildren(); container.className = 'atlas-root';
  const toolbar = el('div', { class: 'atlas-toolbar' });
  const nav = el('nav', { class: 'atlas-categories', 'aria-label': 'Creative stages' });
  const browse = el('details', { class: 'atlas-browse' });
  const summary = el('summary', { text: 'All 19 skills ↗' });
  const menu = el('div', { class: 'atlas-menu' });
  const search = el('input', { type: 'search', class: 'atlas-search', placeholder: 'Find your next creative move', 'aria-label': 'Search skills' });
  const list = el('div', { class: 'atlas-skill-list' });
  const empty = el('p', { class: 'atlas-empty', text: 'No match. Try image, motion or direction.', hidden: '' });
  menu.append(search, list, empty); browse.append(summary, menu);
  toolbar.append(nav, browse);
  const main = el('div', { class: 'atlas-main', id: 'atlas-selected' });
  container.append(toolbar, main);
  let selected = skills[0], specimen;
  const categoryButtons = [];
  let activeStage = 'all';
  function readControls(demo) {
    const values = {};
    demo.querySelectorAll('input,select').forEach(input => {
      for (const key of Object.keys(input.dataset)) values[key] = input.type === 'checkbox' ? input.checked : input.value;
    });
    values.direction = demo.querySelector('[data-direction][aria-pressed=true]')?.dataset.direction;
    values.medium = demo.querySelector('[data-medium][aria-pressed=true]')?.dataset.medium;
    values.checked = [...demo.querySelectorAll('[data-gate]')].every(c => c.checked);
    values.reduced = demo.querySelector('[data-clutter]')?.classList.contains('atlas-reduced') || Boolean(demo.querySelector('[data-reduced]')?.checked);
    values.step = demo.querySelector('select')?.selectedIndex || 0;
    if (demo.querySelector('.atlas-swatch')) values.seed = [...demo.querySelectorAll('.atlas-swatch')].map(s => s.textContent).join('|');
    return values;
  }
  function render(skill, scroll = false) {
    selected = skill; specimen?.destroy(); main.replaceChildren();
    list.querySelectorAll('button').forEach(b => b.setAttribute('aria-current', String(b.dataset.skill === skill.id)));
    const [first, second, deck] = outcomes[skill.demo];
    const feature = el('article', { class: 'atlas-feature', 'data-stage': skill.stage, 'data-demo': skill.demo });
    const visual = el('div', { class: 'atlas-art', 'aria-hidden': 'true' });
    const heading = el('div', { class: 'atlas-heading' });
    heading.append(el('p', { class: 'atlas-index', text: String(skills.indexOf(skill) + 1).padStart(2, '0') + ' / ' + skill.name }),
      el('h3', { class: 'atlas-title' }, first + '<br><em>' + second + '</em>'),
      el('p', { class: 'atlas-intro', text: deck }));
    const stepper = el('div', { class: 'atlas-stepper' });
    const prev = button('←', { 'aria-label': 'Previous skill' }), next = button('→', { 'aria-label': 'Next skill' });
    function step(delta) { const group = activeStage === 'all' ? skills : skills.filter(s => s.stage === activeStage); const index = group.indexOf(selected); render(group[(index + delta + group.length) % group.length]); }
    prev.addEventListener('click', () => step(-1)); next.addEventListener('click', () => step(1));
    stepper.append(prev, el('span', { text: 'Explore the colony' }), next); heading.append(stepper);
    feature.append(visual, heading); main.append(feature);
    specimen = mountSpecimen(visual, skill);
    const demo = el('section', { class: 'atlas-demo', 'aria-label': skill.name + ' interactive illustration' },
      '<div class="atlas-demo-head"><span class="atlas-demo-label">TRY THE IDEA</span><span class="atlas-demo-note">Local illustration · no agent or provider call</span></div>' + demoMarkup(skill));
    wireDemo(demo, skill);
    specimen.update('rest', readControls(demo));
    const react = event => { const b = event.target.closest('button'); specimen.update(b?.dataset.action || b?.dataset.direction || b?.dataset.medium || 'change', readControls(demo)); };
    demo.addEventListener('click', react); demo.addEventListener('input', react); demo.addEventListener('change', react);
    main.append(demo);
    const detail = el('details', { class: 'atlas-depth' });
    detail.append(el('summary', {}, 'Inside ' + skill.name + ' <span>What it does, when it helps, and a prompt to try ↗</span>'));
    const grid = el('div', { class: 'atlas-copy-grid' });
    [['The problem it solves', skill.pain], ['What it makes possible', skill.purpose], ['How it works', skill.how], ['What you leave with', skill.output], ['When to use it', skill.when]].forEach(([h, text]) => grid.append(el('section', {}, '<h4>' + h + '</h4><p>' + text + '</p>')));
    detail.append(grid, el('p', { class: 'atlas-prompt', text: skill.prompt })); main.append(detail);
    browse.open = false;
    if (scroll) container.scrollIntoView({ block: 'start', behavior: 'instant' });
  }
  for (const stage of [{ id: 'all', label: 'Explore' }, ...stages]) {
    const b = button(stage.label, { 'aria-pressed': String(stage.id === 'all') });
    b.addEventListener('click', () => { activeStage = stage.id; categoryButtons.forEach(x => x.button.setAttribute('aria-pressed', String(x.id === activeStage))); render(activeStage === 'all' ? skills[0] : skills.find(s => s.stage === activeStage)); });
    categoryButtons.push({ id: stage.id, button: b }); nav.append(b);
  }
  for (const skill of skills) {
    const b = button(skill.name, { class: 'atlas-skill-button', 'data-skill': skill.id, 'aria-current': 'false' });
    b.addEventListener('click', () => { activeStage = 'all'; categoryButtons.forEach(x => x.button.setAttribute('aria-pressed', String(x.id === 'all'))); render(skill, true); });
    list.append(b);
  }
  const filterSkills = () => { const q = search.value.trim().toLowerCase(); let visible = 0; for (const b of list.children) { const skill = skills.find(s => s.id === b.dataset.skill); b.hidden = !(skill.name + ' ' + skill.summary).toLowerCase().includes(q); if (!b.hidden) visible++; } empty.hidden = visible > 0; }; search.addEventListener('input', filterSkills); search.addEventListener('search', filterSkills);
  const escape = event => { if (event.key === 'Escape' && browse.open) { event.preventDefault(); search.value = ''; filterSkills(); browse.open = false; summary.focus(); } };
  container.addEventListener('keydown', escape);
  render(skills[0]);
  return { destroy() { specimen?.destroy(); container.replaceChildren(); }, skills };
}
