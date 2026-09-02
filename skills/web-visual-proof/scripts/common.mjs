import fs from 'node:fs/promises';
import path from 'node:path';

export function parseArgs(argv) {
  const result = { _: [] };
  for (let i = 0; i < argv.length; i += 1) {
    const token = argv[i];
    if (!token.startsWith('--')) {
      result._.push(token);
      continue;
    }
    const body = token.slice(2);
    if (body.startsWith('no-')) {
      result[body.slice(3)] = false;
      continue;
    }
    const equals = body.indexOf('=');
    if (equals >= 0) {
      const key = body.slice(0, equals);
      const value = body.slice(equals + 1);
      if (result[key] === undefined) result[key] = value;
      else result[key] = Array.isArray(result[key]) ? [...result[key], value] : [result[key], value];
      continue;
    }
    const next = argv[i + 1];
    if (next !== undefined && !next.startsWith('--')) {
      if (result[body] === undefined) result[body] = next;
      else result[body] = Array.isArray(result[body]) ? [...result[body], next] : [result[body], next];
      i += 1;
    } else {
      result[body] = true;
    }
  }
  return result;
}

export function requireString(args, key) {
  const value = args[key];
  if (typeof value !== 'string' || !value.trim()) throw new Error(`--${key} is required`);
  return value;
}

export function numberArg(args, key, fallback, { min = -Infinity, max = Infinity } = {}) {
  const raw = args[key];
  if (raw === undefined) return fallback;
  const value = Number(raw);
  if (!Number.isFinite(value) || value < min || value > max) {
    throw new Error(`--${key} must be a number between ${min} and ${max}`);
  }
  return value;
}

export function listArg(args, key, fallback = []) {
  const value = args[key];
  if (value === undefined) return fallback;
  const values = Array.isArray(value) ? value : [value];
  return values.flatMap((item) => String(item).split(',')).map((item) => item.trim()).filter(Boolean);
}

export function parseViewport(value) {
  const match = /^([A-Za-z0-9_-]+)=(\d{2,5})x(\d{2,5})$/.exec(value);
  if (!match) throw new Error(`Invalid viewport "${value}"; expected name=WIDTHxHEIGHT`);
  const width = Number(match[2]);
  const height = Number(match[3]);
  if (width < 100 || height < 100) throw new Error(`Viewport too small: ${value}`);
  return { name: match[1], width, height };
}

export function parseViewports(value, fallback = 'desktop=1440x900,mobile=390x844') {
  const source = value ?? fallback;
  const raw = Array.isArray(source) ? source.join(',') : String(source);
  const viewports = raw.split(',').map((item) => parseViewport(item.trim()));
  const names = new Set();
  for (const viewport of viewports) {
    if (names.has(viewport.name)) throw new Error(`Duplicate viewport name: ${viewport.name}`);
    names.add(viewport.name);
  }
  return viewports;
}

export function parseJsonObject(value, label) {
  if (value === undefined) return {};
  let parsed;
  try {
    parsed = JSON.parse(String(value));
  } catch (error) {
    throw new Error(`--${label} must be valid JSON: ${error.message}`);
  }
  if (!parsed || Array.isArray(parsed) || typeof parsed !== 'object') {
    throw new Error(`--${label} must be a JSON object`);
  }
  return parsed;
}

export function parseClip(value) {
  if (value === undefined) return undefined;
  const numbers = String(value).split(',').map(Number);
  if (numbers.length !== 4 || numbers.some((item) => !Number.isFinite(item))) {
    throw new Error('--clip must be x,y,width,height');
  }
  const [x, y, width, height] = numbers;
  if (width <= 0 || height <= 0) throw new Error('--clip width and height must be positive');
  return { x, y, width, height };
}

export async function ensureParent(filePath) {
  await fs.mkdir(path.dirname(path.resolve(filePath)), { recursive: true });
}

export async function ensureDir(dirPath) {
  await fs.mkdir(path.resolve(dirPath), { recursive: true });
}

export async function loadPlaywright() {
  try {
    return await import('playwright');
  } catch (error) {
    throw new Error('Playwright is not installed. Run `npm install` in this scripts directory and `npx playwright install chromium`.');
  }
}

export async function waitForStablePage(page, { readySelector, waitMs, timeoutMs }) {
  if (readySelector) {
    await page.waitForSelector(readySelector, { state: 'visible', timeout: timeoutMs });
  }
  await page.evaluate(async () => {
    if (document.fonts?.ready) await document.fonts.ready;
    const images = Array.from(document.images).filter((image) => !image.complete);
    await Promise.all(images.map((image) => new Promise((resolve) => {
      const done = () => resolve();
      image.addEventListener('load', done, { once: true });
      image.addEventListener('error', done, { once: true });
      setTimeout(done, 3000);
    })));
  });
  if (waitMs > 0) await page.waitForTimeout(waitMs);
}

export function safeFilePart(value) {
  return String(value).replace(/[^A-Za-z0-9._-]+/g, '-').replace(/^-+|-+$/g, '') || 'capture';
}
