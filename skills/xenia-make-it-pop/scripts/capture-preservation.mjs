#!/usr/bin/env node
/** Browser observations, not an aesthetic judge. Captures never execute supplied JS. */
import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { loadPlaywright, parseArgs } from '../../xenia-web-proof/scripts/common.mjs';

const hash = bytes => crypto.createHash('sha256').update(bytes).digest('hex');
const assert = (ok, message) => { if (!ok) throw new Error(message); };
const here = path.dirname(fileURLToPath(import.meta.url));

async function localFile(root, name) {
  assert(typeof name === 'string' && name && !path.isAbsolute(name) && !name.includes('\\') && !name.split('/').includes('..'), 'unsafe project-relative path');
  let p = root;
  for (const segment of name.split('/')) {
    p = path.join(p, segment);
    assert(!(await fs.lstat(p)).isSymbolicLink(), `symlink input: ${name}`);
  }
  assert((await fs.stat(p)).isFile(), `not a file: ${name}`);
  return p;
}

async function newDirectory(root, name) {
  assert(typeof name === 'string' && name && !path.isAbsolute(name) && !name.includes('\\') && !name.split('/').some(p => p === '..' || p === '.' || !p), 'unsafe capture destination');
  const parts = name.split('/');
  let p = root;
  for (const part of parts.slice(0, -1)) {
    p = path.join(p, part);
    await fs.mkdir(p).catch(e => { if (e.code !== 'EEXIST') throw e; });
    assert(!(await fs.lstat(p)).isSymbolicLink(), 'symlink output ancestor');
  }
  p = path.join(p, parts.at(-1));
  await fs.mkdir(p); // Exclusive: never overwrite baseline or an old candidate.
  return p;
}

async function rendered(locator) {
  if (await locator.count() !== 1 || !await locator.isVisible()) return false;
  return locator.evaluate(el => {
    const r = el.getBoundingClientRect();
    if (r.width < 3 || r.height < 3) return false;
    for (let p = el; p; p = p.parentElement) {
      const s = getComputedStyle(p);
      if (Number(s.opacity) === 0 || s.visibility === 'hidden' || s.display === 'none') return false;
    }
    return true;
  });
}

async function act(page, actions) {
  for (const action of actions) {
    if (action.type === 'scroll') await page.mouse.wheel(action.x, action.y);
    else if (action.type === 'click') await page.locator(action.selector).click();
    else if (action.type === 'hover') await page.locator(action.selector).hover();
    else if (action.type === 'press') await page.locator(action.selector).press(action.key);
    else throw new Error('unsupported action');
  }
}

function destination(value, base) {
  const url = new URL(value, base);
  return url.origin === new URL(base).origin ? url.pathname + url.search + url.hash : url.href;
}

async function inventory(page) {
  return page.evaluate(() => {
    const selector = el => {
      if (el.id) return `#${CSS.escape(el.id)}`;
      const parts = [];
      for (let p = el; p && p !== document.body && p.parentElement; p = p.parentElement) {
        const siblings = [...p.parentElement.children].filter(s => s.tagName === p.tagName);
        parts.unshift(`${p.tagName.toLowerCase()}:nth-of-type(${siblings.indexOf(p) + 1})`);
      }
      return ['body', ...parts].join(' > ');
    };
    const all = [...document.querySelectorAll('body *')];
    const visible = all.filter(el => {
      const r = el.getBoundingClientRect();
      return r.width > 2 && r.height > 2 && getComputedStyle(el).visibility !== 'hidden';
    });
    const colors = new Map();
    for (const el of visible.slice(0, 2500)) {
      const s = getComputedStyle(el);
      for (const color of [s.color, s.backgroundColor]) colors.set(color, (colors.get(color) || 0) + 1);
    }
    const sample = query => [...document.querySelectorAll(query)].slice(0, 500).map(el => ({
      selector: selector(el), text: (el.innerText || el.getAttribute('aria-label') || '').trim().slice(0, 500),
      src: el.currentSrc || el.getAttribute('src'), href: el.getAttribute('href'),
    }));
    return {
      identity_assets: sample('img,svg'), palette: [...colors].sort((a, b) => b[1] - a[1]),
      critical_content: sample('h1,h2,h3,address,[itemprop],strong'),
      functional_paths: sample('a,form'), interactions: sample('button,input,select,textarea,summary,[role="button"],[tabindex]'),
      motion: {
        animations: document.getAnimations().map(a => ({selector: a.effect?.target ? selector(a.effect.target) : null, state: a.playState})),
        media_and_canvas: sample('video,audio,canvas'),
        note: 'Transitions, hover/scroll/pointer behaviors and canvas semantics require deliberate exercise and review.',
      },
      domain_realism: {status: 'unreviewed', note: 'Extract physical/product constraints from authoritative source material; DOM cannot infer realism.'},
      truncated: all.length > 2500 || document.querySelectorAll('img,svg,a,button,input').length > 500,
      note: 'Discovery candidates, not automatically approved protected items. Review all seven categories and overlooked states.',
    };
  });
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  if (args.help) {
    console.log('Usage: capture-preservation.mjs --project DIR --url URL --out RELATIVE_DIR [--discover | --plan PLAN --phase baseline|candidate --sources FILE,FILE] [--allow-remote-actions]');
    return;
  }
  const root = await fs.realpath(args.project || process.cwd());
  const base = new URL(args.url);
  assert(['http:', 'https:'].includes(base.protocol) && !base.username && !base.password, 'capture URL must be HTTP(S), without credentials');
  const discoveryOnly = args.discover === true;
  let plan, planBytes;
  if (discoveryOnly) {
    plan = {contexts: [{id: 'desktop', route: base.pathname + base.search + base.hash, viewport: {width: 1440, height: 900}, reduced_motion: 'no-preference', color_scheme: 'light'}], items: []};
  } else {
    const planPath = await localFile(root, args.plan);
    planBytes = await fs.readFile(planPath);
    const validation = spawnSync(process.env.XENIA_PYTHON || 'python3', [path.resolve(here, '../../xenia-production-gate/scripts/preservation.py'), 'validate-plan', '--project', root, '--plan', args.plan], {encoding: 'utf8', timeout: 10000});
    assert(validation.status === 0, `invalid plan: ${validation.stdout || validation.stderr || validation.error}`);
    plan = JSON.parse(planBytes);
    assert(['baseline', 'candidate'].includes(args.phase), 'phase must be baseline or candidate');
  }
  const remote = !['localhost', '127.0.0.1', '[::1]'].includes(base.hostname);
  if (remote && !args['allow-remote-actions']) assert(!plan.items.some(i => i.probe.actions?.length), 'remote interaction capture requires explicit --allow-remote-actions permission');
  const sources = {};
  for (const name of String(args.sources || '').split(',').filter(Boolean)) {
    assert(!Object.hasOwn(sources, name), 'duplicate source input');
    const bytes = await fs.readFile(await localFile(root, name));
    sources[name] = {bytes, sha256: hash(bytes)};
  }
  assert(discoveryOnly || Object.keys(sources).length, 'declare all artifact source files with --sources');
  const out = await newDirectory(root, args.out);
  const ref = async file => ({path: path.relative(root, file).split(path.sep).join('/'), sha256: hash(await fs.readFile(file))});
  const obs = {schema_version: 1, kind: 'xenia-preservation-observation', phase: args.phase,
    plan_sha256: planBytes ? hash(planBytes) : null, contexts: plan.contexts, sources: {}, source_archives: {}, evidence: {}, items: [], discovery: {}, url: base.href};
  let serial = 0;
  for (const [name, data] of Object.entries(sources)) {
    const file = path.join(out, `source-${serial++}.snapshot`);
    await fs.writeFile(file, data.bytes, {flag: 'wx'});
    obs.sources[name] = data.sha256;
    obs.source_archives[name] = await ref(file);
  }
  const proof = async (bytes, kind, extension) => {
    const id = `proof-${serial++}`;
    const file = path.join(out, id + extension);
    await fs.writeFile(file, bytes, {flag: 'wx'});
    obs.evidence[id] = {kind, file: await ref(file)};
    return id;
  };
  const playwright = await loadPlaywright();
  const browser = await playwright.chromium.launch({headless: true, ...(process.env.XENIA_CHROMIUM_EXECUTABLE_PATH ? {executablePath: process.env.XENIA_CHROMIUM_EXECUTABLE_PATH} : {})});
  try {
    for (const ctx of plan.contexts) {
      const context = await browser.newContext({viewport: ctx.viewport, reducedMotion: ctx.reduced_motion, colorScheme: ctx.color_scheme, serviceWorkers: 'block'});
      // Inspect safely: never send forms, payments, analytics writes, etc.
      await context.route('**/*', route => ['GET', 'HEAD'].includes(route.request().method()) ? route.continue() : route.abort());
      const page = await context.newPage();
      page.setDefaultTimeout(5000);
      const routeUrl = new URL(ctx.route, base);
      assert(routeUrl.origin === base.origin, 'capture route must stay on the selected origin');
      const visit = async () => {
        const response = await page.goto(routeUrl.href, {waitUntil: 'networkidle', timeout: 15000});
        assert(response && response.ok(), 'capture document failed to load');
        await page.evaluate(() => document.fonts.ready);
      };
      await visit();
      obs.discovery[ctx.id] = await inventory(page);
      await proof(await page.screenshot({fullPage: true, animations: 'allow'}), 'render', '.png');
      for (const item of plan.items.filter(i => i.contexts.includes(ctx.id))) {
        const row = {id: item.id, context: ctx.id, present: false, value: {}, evidence: []};
        try {
          await visit();
          const p = item.probe;
          await act(page, p.actions || []);
          const target = page.locator(p.selector);
          row.present = await rendered(target);
          if (row.present) {
            await target.scrollIntoViewIfNeeded();
            if (p.kind === 'asset') {
              const asset = await target.evaluate(el => ({tag: el.tagName, src: el.currentSrc || el.src, loaded: el.tagName === 'IMG' && el.complete && el.naturalWidth > 0, svg: el.tagName.toLowerCase() === 'svg' ? el.outerHTML : null}));
              if (asset.svg) row.value = {loaded: true, sha256: hash(Buffer.from(asset.svg))};
              else if (asset.loaded && asset.src) {
                const response = await context.request.get(asset.src);
                assert(response.ok(), 'identity asset request failed');
                row.value = {loaded: true, sha256: hash(await response.body())};
              } else row.present = false;
            } else if (p.kind === 'color') row.value = {color: await target.evaluate((el, property) => getComputedStyle(el).getPropertyValue(property), p.property)};
            else if (p.kind === 'text') row.value = {text: await target.innerText()};
            else if (p.kind === 'link') {
              const href = await target.getAttribute('href');
              row.value = {destination: href ? destination(href, routeUrl) : null};
            } else if (p.kind === 'behavior') {
              const ex = p.expect;
              const passed = ex.kind === 'url' ? destination(page.url(), base) === ex.value : ex.kind === 'visible' ? await rendered(page.locator(ex.value)) : (await target.innerText()).includes(ex.value);
              row.value = {exercised: true, passed};
            } else if (p.kind === 'motion') {
              row.value.frames = [];
              const clip = await target.boundingBox();
              assert(clip && clip.width * clip.height <= 16_000_000, 'invalid motion capture region');
              for (let n = 0; n < 3; n++) {
                if (n) await page.waitForTimeout(p.sample_ms);
                row.value.frames.push(await proof(await page.screenshot({clip, animations: 'allow'}), 'frame', '.png'));
              }
            } else row.value = {review: 'unverified'};
          }
        } catch (error) {
          row.present = false;
          row.error = String(error.message).slice(0, 500);
        }
        row.evidence.push(await proof(await page.screenshot({fullPage: true, animations: 'allow'}), 'render', '.png'));
        row.evidence.push(await proof(Buffer.from(JSON.stringify({probe: item.probe, value: row.value, error: row.error})), 'test', '.json'));
        obs.items.push(row);
      }
      await context.close();
    }
  } finally { await browser.close(); }
  // Reject a changing source tree; do not bind late hashes to earlier renders.
  for (const [name, data] of Object.entries(sources)) assert(hash(await fs.readFile(await localFile(root, name))) === data.sha256, `source changed during capture: ${name}`);
  await fs.writeFile(path.join(out, discoveryOnly ? 'discovery.json' : 'observation.json'), JSON.stringify(obs, null, 2) + '\n', {flag: 'wx'});
  console.log(JSON.stringify({path: path.relative(root, out), verified: false, message: 'Captured observations; run preservation comparison and actual visual review.'}));
}

main().catch(error => { console.error(error.message); process.exitCode = 1; });
