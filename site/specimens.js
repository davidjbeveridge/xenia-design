const NS = 'http://www.w3.org/2000/svg';
const C = { ink: '#102a31', teal: '#4dc7bd', coral: '#ff9d8c', lavender: '#b4a7f5', mint: '#c8f1df', paper: '#f5eee3', dim: '#789196' };
const esc = v => String(v ?? '');
const el = (tag, attrs = {}, parent) => { const n = document.createElementNS(NS, tag); Object.entries(attrs).forEach(([k, v]) => n.setAttribute(k, v)); parent?.append(n); return n; };
const text = (parent, value, attrs = {}) => { const n = el('text', attrs, parent); n.textContent = esc(value); return n; };
const line = (p, x1, y1, x2, y2, attrs = {}) => el('line', { x1, y1, x2, y2, ...attrs }, p);
const rect = (p, x, y, w, h, attrs = {}) => el('rect', { x, y, width: w, height: h, ...attrs }, p);
const circle = (p, cx, cy, r, attrs = {}) => el('circle', { cx, cy, r, ...attrs }, p);
const path = (p, d, attrs = {}) => el('path', { d, ...attrs }, p);
const group = (p, attrs = {}) => el('g', attrs, p);
const seed = value => { let n = 0; for (const c of esc(value)) n = (n * 31 + c.charCodeAt(0)) >>> 0; return () => ((n = (n * 1664525 + 1013904223) >>> 0) / 4294967296); };

function base(kind, skill) {
  const svg = el('svg', { class: `specimen-svg specimen-${kind}`, viewBox: kind === 'directions' ? '0 65 720 350' : '0 0 720 480', 'aria-hidden': 'true', focusable: 'false' });
  rect(svg, 0, 0, 720, 480, { class: 'specimen-bg' });
  return svg;
}
function frame() {}
function dots(svg, points, attrs = {}) { points.forEach(([x, y, r = 4]) => circle(svg, x, y, r, attrs)); }
function crown(svg, x, y, scale = 1, fill = C.coral) { const g = group(svg, { transform: `translate(${x} ${y}) scale(${scale})` }); path(g, 'M0 45 C8 0 20 0 28 34 C39 -7 53 -5 60 34 C76 4 89 11 92 45 Z', { fill, class: 'specimen-crown' }); circle(g, 46, 49, 8, { fill: C.mint }); return g; }
function render(kind, svg, state, skill) {
  const active = state.action || 'rest'; const value = state.controls || {};
  const job = value.entrypointJob || active;
  const setupChoice = value.constraint ?? value.index ?? 0;
  const ambitionLevel = active === 'amplify' ? 4 : ({threshold:1,reciprocity:2,latency:3}[value.ambitionInput] ?? value.level ?? 1);
  const labDensity = value.labDensity ?? value.density ?? 1;
  const mediaChoice = {Image:'image',Motion:'film',Music:'wave'}[value.mediaNeed] || value.media || 'image';
  const seedValue = value.seed || 'tide-01';
  svg.querySelectorAll('.specimen-layer').forEach(n => n.remove()); const g = group(svg, { class: 'specimen-layer' });
  if (kind === 'entrypoint' || kind === 'director') {
    const opened = active !== 'rest';
    const form = group(g, { transform: 'translate(430 242) scale(' + (opened ? 1.25 : 1.10) + ')' });
    const defs = el('defs',{},form);
    const grad = el('linearGradient',{id:'petal-light',x1:'0',y1:'1',x2:'1',y2:'0'},defs);
    el('stop',{offset:'0%','stop-color':'#e57d89','stop-opacity':'.2'},grad);
    el('stop',{offset:'55%','stop-color':'#ffb899','stop-opacity':'.7'},grad);
    el('stop',{offset:'100%','stop-color':'#c5f5df'},grad);
    const pearl=el('radialGradient',{id:'pearl-light',cx:'.32',cy:'.28'},defs);
    el('stop',{offset:'0%','stop-color':'#fff8df'},pearl);
    el('stop',{offset:'65%','stop-color':'#e6afa5'},pearl);
    el('stop',{offset:'100%','stop-color':'#774e70'},pearl);
    path(form,'M-5 5 C-35 140 -5 185 -38 300',{fill:'none',stroke:'#b68fa5','stroke-width':15,opacity:'.35'});
    for(let i=0;i<8;i++){
      const petal=group(form,{transform:'rotate('+(i*45+(opened?14:0))+')'});
      path(petal,'M0 0 C-85 -30 -88 -135 0 -200 C88 -135 85 -30 0 0',{fill:'url(#petal-light)',stroke:'#ffd2b5','stroke-width':'.7',opacity:'.68'});
      path(petal,'M0 0 Q-15 -90 0 -200',{fill:'none',stroke:'#d7f4df','stroke-width':1.5,opacity:'.8'});
      for(let k=1;k<14;k++){
        const y=-k*13, w=Math.sin(k/14*Math.PI)*57;
        for(const sign of[-1,1])path(petal,'M0 '+y+' Q'+(sign*w*.45)+' '+(y-15)+' '+(sign*w)+' '+(y-21),{fill:'none',stroke:k%2?'#b9f1dd':'#ffc3a1','stroke-width':1.3,opacity:'.72'});
      }
    }
    circle(form,0,0,35,{fill:'url(#pearl-light)',stroke:'#ffe1c0','stroke-width':'.8'});
    circle(form,-10,-12,5,{fill:'#fff4d7',opacity:'.9'});
  } else if (kind === 'setup' || kind === 'brief') {
    rect(g, 82, 92, 556, 300, { rx: 10, fill: C.paper, class: 'specimen-card' }); rect(g, 112, 125, 110, 9, { fill: C.coral }); text(g, kind === 'brief' ? 'VISUAL CONTRACT' : 'PROJECT PASSPORT', { x: 112, y: 165, class: 'specimen-card-title' }); const rows = kind === 'brief' ? ['identity invariant', 'signature moment', 'proof condition'] : ['capabilities', 'constraints', 'unknowns']; rows.forEach((r, i) => { const y = 216 + i * 48; line(g, 112, y, 592, y, { stroke: '#d7cec1' }); text(g, r, { x: 112, y: y + 27, class: 'specimen-card-text' }); circle(g, 568, y + 20, 7, { fill: i === (Number(value.index) || 0) ? C.coral : C.teal }); }); frame(svg, 'MAKE THE ROOM INSPECTABLE', active === 'rest' ? 'facts → decisions' : `marked: ${value.index ?? 0}`);
  } else if (kind === 'directions') {
    const modes = ['tideline', 'archive', 'signal']; const selected = value.direction || active || 'tideline'; modes.forEach((m, i) => { const x = 32 + i * 230; rect(g, x, 90, 205, 300, { rx: 4, class: `specimen-poster poster-${m}`, opacity: selected === m ? 1 : .48 }); if (m === 'tideline') { path(g, `M${x + 18} 300 Q${x + 80} 195 ${x + 185} 270`, { fill: 'none', stroke: C.coral, 'stroke-width': 18 }); circle(g, x + 105, 175, 48, { fill: C.mint }); } if (m === 'archive') { for (let j = 0; j < 5; j++) rect(g, x + 25 + j * 31, 140, 20, 180 - j * 20, { fill: j % 2 ? C.lavender : C.coral }); } if (m === 'signal') { for (let j = 0; j < 8; j++) line(g, x + 30, 140 + j * 24, x + 175, 140 + j * 24, { stroke: j % 2 ? C.teal : C.lavender, 'stroke-width': j === 3 ? 8 : 2 }); } text(g, m.toUpperCase(), { x: x + 20, y: 365, class: 'specimen-poster-label' }); }); frame(svg, 'THREE MATERIAL FUTURES', `selected: ${selected}`);
  } else if (kind === 'ambition') {
    const level = Math.max(0, Math.min(4, Number(ambitionLevel))); line(g, 100, 340, 620, 340, { stroke: C.dim, 'stroke-width': 2 }); for (let i = 0; i < 5; i++) { const x = 120 + i * 120; circle(g, x, 340, 11, { fill: i <= level ? C.coral : C.lavender }); text(g, ['brief', 'gesture', 'relationship', 'world', 'icon'][i], { x, y: 378, 'text-anchor': 'middle', class: 'specimen-small-label' }); } crown(g, 220, 95, 2.4 + level * .3, level > 2 ? C.coral : C.lavender); frame(svg, 'AMPLITUDE IS A DECISION', `${level}/4 · relationship → transformation`);
  } else if (kind === 'lab') {
    [0, 1].forEach(i => { const x = 45 + i * 320; rect(g, x, 90, 280, 292, { class: 'specimen-diptych' }); const density = i ? Number(labDensity ?? 3) : 1; for (let j = 0; j < density * 4 + 2; j++) circle(g, x + 35 + (j * 43) % 210, 145 + ((j * 61) % 170), 10 + i * 5, { fill: j % 2 ? C.coral : C.teal, opacity: .5 + i * .1 }); text(g, i ? 'CANDIDATE' : 'BASELINE', { x: x + 20, y: 125, class: 'specimen-poster-label' }); }); frame(svg, 'MATCHED MEMORY / VISIBLE DELTA', `density ${labDensity ?? 1}`);
  } else if (kind === 'media') {
    const mode = mediaChoice || 'image'; const items = ['image', 'film', 'wave']; items.forEach((m, i) => { const x = 120 + i * 122, y = 120 + (i % 2) * 52; rect(g, x, y, 250, 190, { rx: 10, class: `media-panel media-${m}`, opacity: mode === m ? 1 : .62 }); text(g, m.toUpperCase(), { x: x + 18, y: y + 30, class: 'specimen-panel-label' }); if (m === 'image') { circle(g, x + 130, y + 110, 47, { fill: C.coral }); crown(g, x + 95, y + 60, .45, C.mint); } if (m === 'film') { for (let j = 0; j < 5; j++) rect(g, x + 22 + j * 42, y + 80, 28, 48, { fill: j === 2 ? C.coral : C.lavender }); } if (m === 'wave') { path(g, `M${x + 20} ${y + 110} Q${x + 60} ${y + 70} ${x + 100} ${y + 110} T${x + 180} ${y + 110} T${x + 230} ${y + 105}`, { fill: 'none', stroke: C.teal, 'stroke-width': 5 }); } }); frame(svg, 'CAPABILITY ≠ PROVIDER', `route: ${mode}`);
  } else if (kind === 'music') {
    const cue = active === 'audio' || value.cue === 'start'; for (let i = 0; i < 32; i++) { const h = (cue ? 20 + (i % 5) * 11 : 9 + (i % 3) * 5); rect(g, 90 + i * 17, 250 - h / 2, 7, h, { rx: 3, fill: i % 3 ? C.lavender : C.coral, class: cue ? 'wave-active' : '' }); } circle(g, 360, 140, cue ? 28 : 19, { fill: C.mint, class: 'specimen-pulse' }); text(g, cue ? 'CUE ARMED' : 'REST STATE', { x: 360, y: 145, 'text-anchor': 'middle', class: 'specimen-node-label' }); frame(svg, 'SOUND HAS A JOB', cue ? 'user-initiated transition' : 'no autoplay / no wallpaper');
  } else if (kind === 'multimodal') {
    const medium = value.medium || active || 'Web'; const specs = { Web: [80, 110, 560, 280], Print: [155, 75, 410, 350], Motion: [125, 100, 470, 290] }; const [x, y, w, h] = specs[medium] || specs.Web; rect(g, x, y, w, h, { rx: medium === 'Motion' ? 18 : 3, class: 'specimen-medium' }); line(g, x + 28, y + h - 58, x + w - 28, y + h - 58, { stroke: C.coral, 'stroke-width': 8 }); crown(g, x + w / 2 - 40, y + 50, .72, C.coral); text(g, medium.toUpperCase(), { x: x + 25, y: y + 32, class: 'specimen-poster-label' }); frame(svg, 'ONE IDENTITY / MANY SURFACES', `medium: ${medium}`);
  } else if (kind === 'entropy') {
    const r = seed(seedValue); for (let i = 0; i < 34; i++) { const x = 70 + r() * 580, y = 90 + r() * 290, rr = 4 + r() * 20; circle(g, x, y, rr, { fill: [C.coral, C.teal, C.lavender][i % 3], opacity: .35 + r() * .55 }); } frame(svg, 'REAL ENTROPY / REPLAYABLE LABEL', `seed: ${seedValue}`);
  } else if (kind === 'imagery') {
    const crop = value.crop || 'wide'; const boxes = {wide:'0 0 1536 1024',close:'650 120 760 500',portrait:'400 0 600 1024'}; const viewport = el('svg',{x:62,y:70,width:596,height:340,viewBox:boxes[crop],preserveAspectRatio:'xMidYMid slice',overflow:'hidden'},g); el('image',{x:0,y:0,width:1536,height:1024,href:'assets/coral-hero.png','data-crop':crop},viewport);
  } else if (kind === 'motion') {
    const moving = !state.reduced && (active === 'motion' || value.explicitPulse === true); for (let i = 0; i < 8; i++) circle(g, 360, 240, 26 + i * 22, { class: moving ? 'motion-ring' : 'motion-ring motion-still', fill: 'none', stroke: i % 2 ? C.coral : C.teal, 'stroke-width': 2, opacity: .65 - i * .06 }); circle(g, 360, 240, 18, { fill: C.mint }); frame(svg, 'MOTION WITH A REST STATE', moving ? 'pulse on' : 'reduced motion / still');
  } else if (kind === 'subtraction') {
    const reduced = value.reduced === true || active === 'reduce'; const blocks = ['glow', 'badge', 'aside', 'label', 'repeat', 'core']; blocks.forEach((b, i) => { if (reduced && [0, 1, 3, 4].includes(i)) return; const x = 100 + (i % 3) * 180, y = 130 + Math.floor(i / 3) * 115; rect(g, x, y, 140, 76, { rx: 5, fill: i === 5 ? C.coral : C.lavender, opacity: i === 5 ? 1 : .55 }); text(g, b, { x: x + 70, y: y + 45, 'text-anchor': 'middle', class: 'specimen-small-label' }); }); frame(svg, reduced ? 'AFTER / ATTENTION RETURNS' : 'BEFORE / EVERYTHING COMPETES', reduced ? '4 elements removed' : 'busy composition');
  } else if (kind === 'tell' || kind === 'critic') {
    rect(g, 78, 96, 564, 275, { fill: C.paper, class: 'specimen-card' }); const marks = kind === 'critic' ? [[145, 155, 'keep'], [360, 205, 'question'], [520, 290, 'replace']] : [[160, 165, 'earned'], [350, 170, 'repeat'], [530, 280, 'glow']]; marks.forEach(([x, y, label], i) => { circle(g, x, y, 18, { fill: i === 1 ? C.coral : C.teal }); line(g, x, y + 19, x, y + 48, { stroke: C.coral, 'stroke-width': 2 }); text(g, label, { x: x + 26, y: y + 6, class: 'specimen-annotation' }); }); frame(svg, kind === 'critic' ? 'CRITIQUE AS A MATERIAL DECISION' : 'VISIBLE PATTERN / DESIGN COST', active === 'rest' ? 'inspect the cluster' : `action: ${active}`);
  } else if (kind === 'copy') {
    const after = active === 'copy' || value.after; const lines = after ? ['Make the launch','they talk about.'] : ['We help brands','grow online.']; lines.forEach((s,i)=>text(g,s,{x:80,y:195+i*70,class:'specimen-big-copy'})); line(g,80,300,635,300,{stroke:after?C.coral:C.lavender,'stroke-width':5});
  } else if (kind === 'proof') {
    const narrow = String(value.viewport || '').includes('390') || active === 'mobile'; rect(g, 80, 82, narrow ? 220 : 560, 310, { rx: narrow ? 24 : 4, class: 'specimen-viewport' }); if (!narrow) rect(g, 115, 125, 130, 12, { fill: C.coral }); for (let i = 0; i < 4; i++) line(g, narrow ? 110 : 115, 190 + i * 42, narrow ? 270 : 590, 190 + i * 42, { stroke: i === 2 ? C.coral : C.lavender, 'stroke-width': i === 2 ? 8 : 3 }); text(g, narrow ? '390 × 844' : '1440 × 900', { x: narrow ? 190 : 360, y: 420, 'text-anchor': 'middle', class: 'specimen-small-label' }); frame(svg, 'PROOF THE VIEWPORT PEOPLE SEE', narrow ? 'mobile checks' : 'desktop checks');
  } else if (kind === 'gate') {
    const checked = value.checked ?? (active === 'gate' || active === 'check'); const items = ['functional evidence', 'narrow render', 'accessible names']; items.forEach((item, i) => { const y = 125 + i * 57; rect(g, 170, y, 380, 34, { rx: 17, fill: i < (checked ? 3 : 0) ? C.mint : 'none', stroke: i < (checked ? 3 : 0) ? C.teal : C.lavender, 'stroke-width': 2 }); text(g, i < (checked ? 3 : 0) ? '✓' : '·', { x: 194, y: y + 23, class: 'specimen-check' }); text(g, item, { x: 226, y: y + 23, class: 'specimen-card-text' }); }); frame(svg, 'SHIP WHAT YOU CAN PROVE', checked ? 'gate passed' : '2 / 4 signals');
  } else { text(g, 'A SMALL SURFACE WITH A POINT OF VIEW', { x: 360, y: 245, 'text-anchor': 'middle', class: 'specimen-big-copy' }); frame(svg, 'XENIA / LOCAL SPECIMEN', skill.demoLabel || 'rest'); }
}

export function mountSpecimen(host, skill) {
  if (!host || !skill) throw new TypeError('mountSpecimen(host, skill) requires both arguments');
  host.replaceChildren(); host.classList.add('specimen-host'); const state = { action: 'rest', controls: {}, reduced: false }; const svg = base(skill.demo, skill); host.append(svg);
  const draw = () => render(skill.demo, svg, state, skill); draw();
  return { update(action = 'rest', controls = {}) { state.action = action; state.controls = controls && typeof controls === 'object' ? { ...controls } : {}; state.reduced = Boolean(state.controls.reducedMotion || state.controls.reduced); draw(); }, destroy() { host.replaceChildren(); host.classList.remove('specimen-host'); } };
}
