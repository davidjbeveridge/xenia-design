#!/usr/bin/env node
import fs from 'node:fs/promises';
import path from 'node:path';
import {
  ensureDir,
  applyState,
  listArg,
  loadPlaywright,
  numberArg,
  parseArgs,
  parseClip,
  parseJsonObject,
  parseViewports,
  requireString,
  observePage,
  parseStates,
  safeFilePart,
  waitForStablePage,
} from './common.mjs';

function help() {
  console.log(`Usage: node capture.mjs --url URL --out DIR [options]

Options:
  --viewports desktop=1440x900,mobile=390x844
  --themes light,dark
  --reduced-motion reduce|no-preference   (default: reduce)
  --full-page
  --clip x,y,width,height
  --ready-selector CSS
  --wait-ms 250
  --timeout-ms 30000
  --headers '{"X-Test":"1"}'
  --hide-selector CSS                    repeatable
  --mask-selector CSS                    repeatable
  --output-prefix NAME
  --states '[{"name":"menu","actions":[{"type":"click","selector":"#menu"}]}]'
`);
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  if (args.help || args.h) return help();
  const url = requireString(args, 'url');
  const outDir = path.resolve(requireString(args, 'out'));
  const viewports = parseViewports(args.viewports);
  const themes = listArg(args, 'themes', ['light']);
  const validThemes = new Set(['light', 'dark', 'no-preference']);
  if (themes.some((theme) => !validThemes.has(theme))) throw new Error('--themes accepts light,dark,no-preference');
  const reducedMotion = args['reduced-motion'] === undefined ? 'reduce' : String(args['reduced-motion']);
  if (!['reduce', 'no-preference'].includes(reducedMotion)) throw new Error('--reduced-motion must be reduce or no-preference');
  const waitMs = numberArg(args, 'wait-ms', 250, { min: 0, max: 120000 });
  const timeoutMs = numberArg(args, 'timeout-ms', 30000, { min: 100, max: 300000 });
  const headers = parseJsonObject(args.headers, 'headers');
  const clip = parseClip(args.clip);
  if (clip && args['full-page']) throw new Error('--clip and --full-page cannot be combined');
  const hideSelectors = listArg(args, 'hide-selector');
  const maskSelectors = listArg(args, 'mask-selector');
  const prefix = safeFilePart(args['output-prefix'] ?? 'render');
  const states = parseStates(args.states);
  await ensureDir(outDir);

  const { chromium } = await loadPlaywright();
  const browser = await chromium.launch({ headless: true });
  const browserVersion = browser.version();
  const captures = [];
  try {
    for (const state of states) {
      for (const theme of themes) {
        for (const viewport of viewports) {
        const context = await browser.newContext({
          viewport: { width: viewport.width, height: viewport.height },
          colorScheme: theme,
          reducedMotion,
          extraHTTPHeaders: headers,
          deviceScaleFactor: 1,
        });
        const page = await context.newPage();
        const observed = observePage(page);
        page.setDefaultTimeout(timeoutMs);
        await page.goto(url, { waitUntil: 'domcontentloaded', timeout: timeoutMs });
        await waitForStablePage(page, {
          readySelector: args['ready-selector'],
          waitMs,
          timeoutMs,
        });
        await applyState(page, state);
        await waitForStablePage(page, { waitMs, timeoutMs });
        if (hideSelectors.length) {
          await page.addStyleTag({
            content: hideSelectors.map((selector) => `${selector}{visibility:hidden!important}`).join('\n'),
          });
        }
        const mask = maskSelectors.map((selector) => page.locator(selector));
        const statePart = states.length === 1 && state.name === 'base' ? '' : `-${safeFilePart(state.name)}`;
        const filename = `${prefix}${statePart}-${safeFilePart(viewport.name)}-${safeFilePart(theme)}.png`;
        const outputPath = path.join(outDir, filename);
        await page.screenshot({
          path: outputPath,
          fullPage: Boolean(args['full-page']),
          clip,
          mask,
          animations: 'disabled',
          caret: 'hide',
        });
        const title = await page.title();
        captures.push({
          file: outputPath,
          file_relative: filename,
          url: page.url(),
          title,
          viewport,
          theme,
          state: state.name,
          reduced_motion: reducedMotion,
          full_page: Boolean(args['full-page']),
          clip: clip ?? null,
          observations: observed(),
        });
        await context.close();
        }
      }
    }
  } finally {
    await browser.close();
  }

  const manifest = {
    schema_version: 1,
    kind: 'xenia-web-proof-captures',
    requested_url: url,
    generated_at: new Date().toISOString(),
    runtime: { node: process.version, browser: 'chromium', browser_version: browserVersion, device_scale_factor: 1 },
    states,
    captures,
  };
  const manifestPath = path.join(outDir, 'manifest.json');
  await fs.writeFile(manifestPath, `${JSON.stringify(manifest, null, 2)}\n`, 'utf8');
  console.log(manifestPath);
}

main().catch((error) => {
  console.error(`capture: ${error.message}`);
  process.exitCode = 1;
});
