import fs from 'node:fs/promises';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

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
  const root = process.env.XENIA_NODE_MODULES_ROOT;
  if (!root) throw new Error('Playwright is unavailable: XENIA_NODE_MODULES_ROOT is not configured.');
  const packageRoot = path.resolve(root, 'playwright');
  try {
    await fs.access(path.join(packageRoot, 'package.json'));
    return await import(pathToFileURL(path.join(packageRoot, 'index.mjs')).href);
  } catch (error) {
    throw new Error('Playwright is unavailable in configured node_modules_root.');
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

const STATE_ACTIONS = new Set(['click', 'press', 'scroll']);
const PRESS_KEYS = new Set(['Enter', 'Escape', 'Tab', 'Space', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'Home', 'End', 'PageUp', 'PageDown']);

/** Parse a small, declarative interaction plan. It never accepts page code. */
export function parseStates(value) {
  if (value === undefined) return [{ name: 'base', actions: [] }];
  let parsed;
  try {
    parsed = JSON.parse(String(value));
  } catch (error) {
    throw new Error(`--states must be valid JSON: ${error.message}`);
  }
  if (!Array.isArray(parsed) || !parsed.length || parsed.length > 8) {
    throw new Error('--states must be a nonempty array with at most 8 states');
  }
  const names = new Set();
  return parsed.map((state, index) => {
    if (!state || Array.isArray(state) || typeof state !== 'object') throw new Error(`states[${index}] must be an object`);
    if (Object.keys(state).length !== 2 || !Object.hasOwn(state, 'name') || !Object.hasOwn(state, 'actions')) throw new Error(`states[${index}] must contain only name and actions`);
    const name = state.name;
    if (typeof name !== 'string' || !/^[A-Za-z0-9_-]{1,64}$/.test(name) || names.has(name)) throw new Error(`states[${index}].name must be a unique safe name`);
    names.add(name);
    if (!Array.isArray(state.actions) || state.actions.length > 16) throw new Error(`states[${index}].actions must be an array of at most 16 actions`);
    const actions = state.actions.map((action, actionIndex) => {
      if (!action || Array.isArray(action) || typeof action !== 'object' || !STATE_ACTIONS.has(action.type)) throw new Error(`states[${index}].actions[${actionIndex}] has an unsupported type`);
      if (action.type === 'scroll') {
        const x = action.x;
        const y = action.y;
        if (Object.keys(action).length !== 3 || !Object.hasOwn(action, 'x') || !Object.hasOwn(action, 'y') || !Number.isInteger(x) || !Number.isInteger(y) || Math.abs(x) > 10000 || Math.abs(y) > 10000) throw new Error(`states[${index}].actions[${actionIndex}] scroll values must be bounded integers`);
        return { type: 'scroll', x, y };
      }
      if (typeof action.selector !== 'string' || !action.selector.trim() || action.selector.length > 256) throw new Error(`states[${index}].actions[${actionIndex}].selector must be a bounded CSS selector`);
      if (action.type === 'press') {
        if (Object.keys(action).length !== 3 || !Object.hasOwn(action, 'selector') || !Object.hasOwn(action, 'key') || typeof action.key !== 'string' || !PRESS_KEYS.has(action.key)) throw new Error(`states[${index}].actions[${actionIndex}].key is not allowed`);
        return { type: 'press', selector: action.selector, key: action.key };
      }
      if (Object.keys(action).length !== 2 || !Object.hasOwn(action, 'selector')) throw new Error(`states[${index}].actions[${actionIndex}] click has unsupported fields`);
      return { type: 'click', selector: action.selector };
    });
    return { name, actions };
  });
}

/** Apply only the declared fixed Playwright actions; no caller-supplied script is evaluated. */
export async function applyState(page, state) {
  for (const action of state.actions) {
    if (action.type === 'click') await page.locator(action.selector).click();
    else if (action.type === 'press') await page.locator(action.selector).press(action.key);
    else await page.mouse.wheel(action.x, action.y);
  }
}

function boundedPush(list, value, limit = 50) {
  if (list.length < limit) list.push(value);
}

/** Capture browser-observed failures without recording response bodies or page content. */
export function observePage(page) {
  const runtimeErrors = [];
  const failedAssets = [];
  page.on('pageerror', (error) => boundedPush(runtimeErrors, { type: 'pageerror', message: String(error.message || error).slice(0, 500) }));
  page.on('console', (message) => {
    if (message.type() === 'error') boundedPush(runtimeErrors, { type: 'console', message: String(message.text()).slice(0, 500) });
  });
  page.on('requestfailed', (request) => {
    if (request.resourceType() !== 'document') boundedPush(failedAssets, { url: request.url(), resource_type: request.resourceType(), failure: request.failure()?.errorText || 'request failed' });
  });
  page.on('response', (response) => {
    if (response.status() >= 400 && response.request().resourceType() !== 'document') {
      boundedPush(failedAssets, { url: response.url(), resource_type: response.request().resourceType(), status: response.status() });
    }
  });
  return () => ({ runtime_errors: runtimeErrors, failed_assets: failedAssets });
}
