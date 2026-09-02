#!/usr/bin/env node
import fs from 'node:fs/promises';
import path from 'node:path';
import {
  ensureParent,
  loadPlaywright,
  numberArg,
  parseArgs,
  parseJsonObject,
  parseViewport,
  requireString,
  waitForStablePage,
} from './common.mjs';

function help() {
  console.log(`Usage: node extract-copy.mjs --url URL --out FILE [options]

Options:
  --viewport desktop=1440x900
  --ready-selector CSS
  --wait-ms 250
  --timeout-ms 30000
  --headers '{"X-Test":"1"}'
  --include-hidden
`);
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  if (args.help || args.h) return help();
  const url = requireString(args, 'url');
  const out = path.resolve(requireString(args, 'out'));
  const viewport = parseViewport(String(args.viewport ?? 'desktop=1440x900'));
  const waitMs = numberArg(args, 'wait-ms', 250, { min: 0, max: 120000 });
  const timeoutMs = numberArg(args, 'timeout-ms', 30000, { min: 100, max: 300000 });
  const headers = parseJsonObject(args.headers, 'headers');
  await ensureParent(out);

  const { chromium } = await loadPlaywright();
  const browser = await chromium.launch({ headless: true });
  let result;
  try {
    const context = await browser.newContext({
      viewport: { width: viewport.width, height: viewport.height },
      reducedMotion: 'reduce',
      extraHTTPHeaders: headers,
      deviceScaleFactor: 1,
    });
    const page = await context.newPage();
    page.setDefaultTimeout(timeoutMs);
    await page.goto(url, { waitUntil: 'domcontentloaded', timeout: timeoutMs });
    await waitForStablePage(page, {
      readySelector: args['ready-selector'],
      waitMs,
      timeoutMs,
    });
    result = await page.evaluate(({ includeHidden }) => {
      function visible(element) {
        if (includeHidden) return true;
        const style = getComputedStyle(element);
        const rect = element.getBoundingClientRect();
        return style.display !== 'none' && style.visibility !== 'hidden' && Number(style.opacity) > 0 && rect.width > 0 && rect.height > 0;
      }
      function selectorFor(element) {
        if (element.id) return `#${CSS.escape(element.id)}`;
        const parts = [];
        let current = element;
        while (current && current.nodeType === Node.ELEMENT_NODE && parts.length < 5) {
          let part = current.tagName.toLowerCase();
          const parent = current.parentElement;
          if (parent) {
            const peers = Array.from(parent.children).filter((child) => child.tagName === current.tagName);
            if (peers.length > 1) part += `:nth-of-type(${peers.indexOf(current) + 1})`;
          }
          parts.unshift(part);
          current = parent;
        }
        return parts.join(' > ');
      }
      function clean(value) {
        return String(value ?? '').replace(/\s+/g, ' ').trim();
      }
      const selectors = 'h1,h2,h3,h4,h5,h6,p,button,a[href],label,legend,li,dt,dd,th,td,caption,summary,option,[role="button"],[role="link"],[role="tab"],[role="menuitem"],[aria-label],input[placeholder],textarea[placeholder],img[alt]';
      const items = [];
      const seen = new Set();
      for (const element of document.querySelectorAll(selectors)) {
        if (!visible(element)) continue;
        const candidates = [];
        const text = clean(element.innerText || element.textContent);
        if (text) candidates.push({ text, kind: 'text' });
        for (const attribute of ['aria-label', 'placeholder', 'alt', 'title']) {
          if (element.hasAttribute(attribute)) {
            const value = clean(element.getAttribute(attribute));
            if (value) candidates.push({ text: value, kind: attribute });
          }
        }
        for (const candidate of candidates) {
          const selector = selectorFor(element);
          const key = `${selector}\u0000${candidate.kind}\u0000${candidate.text}`;
          if (seen.has(key)) continue;
          seen.add(key);
          items.push({
            id: `copy-${String(items.length + 1).padStart(4, '0')}`,
            selector,
            tag: element.tagName.toLowerCase(),
            role: element.getAttribute('role') || null,
            kind: candidate.kind,
            text: candidate.text,
            character_count: [...candidate.text].length,
          });
        }
      }
      return { url: location.href, title: document.title, lang: document.documentElement.lang || null, items };
    }, { includeHidden: Boolean(args['include-hidden']) });
    await context.close();
  } finally {
    await browser.close();
  }

  const output = {
    schema_version: 1,
    kind: 'web-runtime-copy-inventory',
    generated_at: new Date().toISOString(),
    viewport,
    ...result,
  };
  await fs.writeFile(out, `${JSON.stringify(output, null, 2)}\n`, 'utf8');
  console.log(out);
}

main().catch((error) => {
  console.error(`extract-copy: ${error.message}`);
  process.exitCode = 1;
});
