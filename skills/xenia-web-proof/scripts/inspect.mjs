#!/usr/bin/env node
import fs from 'node:fs/promises';
import path from 'node:path';
import {
  ensureParent,
  applyState,
  listArg,
  loadPlaywright,
  numberArg,
  parseArgs,
  parseJsonObject,
  parseStates,
  parseViewports,
  requireString,
  observePage,
  waitForStablePage,
} from './common.mjs';

function help() {
  console.log(`Usage: node inspect.mjs --url URL --out FILE [options]

Options:
  --viewports desktop=1440x900,mobile=390x844
  --themes light,dark
  --minimum-font-px 12
  --minimum-contrast 4.5
  --max-evidence 50
  --ready-selector CSS
  --wait-ms 250
  --timeout-ms 30000
  --headers '{"X-Test":"1"}'
  --reduced-motion reduce|no-preference
  --states '[{"name":"menu","actions":[{"type":"click","selector":"#menu"}]}]'
`);
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  if (args.help || args.h) return help();
  const url = requireString(args, 'url');
  const out = path.resolve(requireString(args, 'out'));
  const viewports = parseViewports(args.viewports);
  const themes = listArg(args, 'themes', ['light']);
  if (themes.some((theme) => !['light', 'dark', 'no-preference'].includes(theme))) throw new Error('--themes accepts light,dark,no-preference');
  const reducedMotion = args['reduced-motion'] === undefined ? 'reduce' : String(args['reduced-motion']);
  if (!['reduce', 'no-preference'].includes(reducedMotion)) throw new Error('--reduced-motion must be reduce or no-preference');
  const states = parseStates(args.states);
  const minimumFontPx = numberArg(args, 'minimum-font-px', 12, { min: 1, max: 100 });
  const minimumContrast = numberArg(args, 'minimum-contrast', 4.5, { min: 1, max: 21 });
  const maxEvidence = numberArg(args, 'max-evidence', 50, { min: 1, max: 1000 });
  const waitMs = numberArg(args, 'wait-ms', 250, { min: 0, max: 120000 });
  const timeoutMs = numberArg(args, 'timeout-ms', 30000, { min: 100, max: 300000 });
  const headers = parseJsonObject(args.headers, 'headers');
  await ensureParent(out);

  const { chromium } = await loadPlaywright();
  const browser = await chromium.launch({ headless: true });
  const browserVersion = browser.version();
  const reports = [];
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
        const result = await page.evaluate(
          ({ minimumFontPx, minimumContrast, maxEvidence }) => {
            const all = Array.from(document.querySelectorAll('*'));
            const viewportWidth = document.documentElement.clientWidth;
            const viewportHeight = document.documentElement.clientHeight;
            const docWidth = Math.max(document.documentElement.scrollWidth, document.body?.scrollWidth ?? 0);
            const docHeight = Math.max(document.documentElement.scrollHeight, document.body?.scrollHeight ?? 0);

            function visible(element) {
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
                const classes = Array.from(current.classList).filter(Boolean).slice(0, 2);
                if (classes.length) part += `.${classes.map((name) => CSS.escape(name)).join('.')}`;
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

            function textOf(element) {
              return (element.innerText || element.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 180);
            }

            function evidence(element, extra = {}) {
              const rect = element.getBoundingClientRect();
              return {
                selector: selectorFor(element),
                tag: element.tagName.toLowerCase(),
                text: textOf(element),
                rect: {
                  x: Math.round(rect.x * 10) / 10,
                  y: Math.round(rect.y * 10) / 10,
                  width: Math.round(rect.width * 10) / 10,
                  height: Math.round(rect.height * 10) / 10,
                },
                ...extra,
              };
            }

            function parseColor(value) {
              const match = /rgba?\(\s*([\d.]+)[, ]+([\d.]+)[, ]+([\d.]+)(?:\s*[,/]\s*([\d.]+))?\s*\)/i.exec(value);
              if (!match) return null;
              return { r: Number(match[1]), g: Number(match[2]), b: Number(match[3]), a: match[4] === undefined ? 1 : Number(match[4]) };
            }

            function composite(foreground, background) {
              const a = foreground.a + background.a * (1 - foreground.a);
              if (a === 0) return { r: 255, g: 255, b: 255, a: 1 };
              return {
                r: (foreground.r * foreground.a + background.r * background.a * (1 - foreground.a)) / a,
                g: (foreground.g * foreground.a + background.g * background.a * (1 - foreground.a)) / a,
                b: (foreground.b * foreground.a + background.b * background.a * (1 - foreground.a)) / a,
                a,
              };
            }

            function effectiveBackground(element) {
              let current = element;
              let background = { r: 255, g: 255, b: 255, a: 1 };
              const layers = [];
              while (current && current.nodeType === Node.ELEMENT_NODE) {
                const parsed = parseColor(getComputedStyle(current).backgroundColor);
                if (parsed && parsed.a > 0) layers.push(parsed);
                current = current.parentElement;
              }
              for (let index = layers.length - 1; index >= 0; index -= 1) background = composite(layers[index], background);
              return background;
            }

            function linear(channel) {
              const value = channel / 255;
              return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
            }

            function luminance(color) {
              return 0.2126 * linear(color.r) + 0.7152 * linear(color.g) + 0.0722 * linear(color.b);
            }

            function contrast(a, b) {
              const l1 = luminance(a);
              const l2 = luminance(b);
              return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
            }

            function accessibleName(element) {
              const aria = element.getAttribute('aria-label')?.trim();
              if (aria) return aria;
              const labelledBy = element.getAttribute('aria-labelledby');
              if (labelledBy) {
                const value = labelledBy.split(/\s+/).map((id) => document.getElementById(id)?.textContent ?? '').join(' ').trim();
                if (value) return value;
              }
              if (element instanceof HTMLInputElement && element.labels?.length) {
                const value = Array.from(element.labels).map((label) => label.textContent ?? '').join(' ').trim();
                if (value) return value;
              }
              const text = textOf(element);
              if (text) return text;
              const title = element.getAttribute('title')?.trim();
              if (title) return title;
              const alt = element.querySelector('img[alt]')?.getAttribute('alt')?.trim();
              if (alt) return alt;
              const value = element.getAttribute('value')?.trim();
              return value || '';
            }

            const visibleElements = all.filter(visible);
            const horizontalOverflowElements = visibleElements
              .filter((element) => {
                const rect = element.getBoundingClientRect();
                const style = getComputedStyle(element);
                if (style.position === 'fixed' && rect.left < 0 && rect.right <= 1) return false;
                return rect.left < -1 || rect.right > viewportWidth + 1;
              })
              .slice(0, maxEvidence)
              .map((element) => evidence(element));

            const clippedText = visibleElements
              .filter((element) => {
                if (!textOf(element)) return false;
                const style = getComputedStyle(element);
                const clips = ['hidden', 'clip'].includes(style.overflow) || ['hidden', 'clip'].includes(style.overflowX) || ['hidden', 'clip'].includes(style.overflowY) || style.textOverflow === 'ellipsis';
                return clips && (element.scrollWidth > element.clientWidth + 1 || element.scrollHeight > element.clientHeight + 1);
              })
              .slice(0, maxEvidence)
              .map((element) => evidence(element, { scroll_width: element.scrollWidth, client_width: element.clientWidth, scroll_height: element.scrollHeight, client_height: element.clientHeight }));

            const textElements = visibleElements.filter((element) => {
              const text = textOf(element);
              if (!text) return false;
              return Array.from(element.childNodes).some((node) => node.nodeType === Node.TEXT_NODE && node.textContent?.trim());
            });

            const tinyText = textElements
              .filter((element) => Number.parseFloat(getComputedStyle(element).fontSize) < minimumFontPx)
              .slice(0, maxEvidence)
              .map((element) => evidence(element, { font_size_px: Number.parseFloat(getComputedStyle(element).fontSize) }));

            const lowContrast = [];
            for (const element of textElements) {
              if (lowContrast.length >= maxEvidence) break;
              const style = getComputedStyle(element);
              if (style.backgroundImage && style.backgroundImage !== 'none') continue;
              const foreground = parseColor(style.color);
              if (!foreground) continue;
              const background = effectiveBackground(element);
              const ratio = contrast(composite(foreground, background), background);
              if (ratio < minimumContrast) lowContrast.push(evidence(element, { contrast_ratio: Math.round(ratio * 100) / 100, color: style.color, background_color: `rgb(${Math.round(background.r)}, ${Math.round(background.g)}, ${Math.round(background.b)})` }));
            }

            const missingAlt = visibleElements
              .filter((element) => element instanceof HTMLImageElement && !element.hasAttribute('alt'))
              .slice(0, maxEvidence)
              .map((element) => evidence(element, { src: element.currentSrc || element.getAttribute('src') || '' }));

            const interactiveSelector = 'button, a[href], input:not([type="hidden"]), select, textarea, [role="button"], [role="link"], [role="checkbox"], [role="radio"], [role="switch"], [tabindex]:not([tabindex="-1"])';
            const unnamedInteractive = Array.from(document.querySelectorAll(interactiveSelector))
              .filter((element) => visible(element) && !accessibleName(element))
              .slice(0, maxEvidence)
              .map((element) => evidence(element, { role: element.getAttribute('role') || element.tagName.toLowerCase() }));

            const occludedInteractive = Array.from(document.querySelectorAll(interactiveSelector))
              .filter((element) => {
                if (!visible(element)) return false;
                const rect = element.getBoundingClientRect();
                const x = rect.left + rect.width / 2;
                const y = rect.top + rect.height / 2;
                if (x < 0 || y < 0 || x >= viewportWidth || y >= viewportHeight) return false;
                const top = document.elementFromPoint(x, y);
                return Boolean(top && top !== element && !element.contains(top));
              })
              .slice(0, maxEvidence)
              .map((element) => {
                const rect = element.getBoundingClientRect();
                const top = document.elementFromPoint(rect.left + rect.width / 2, rect.top + rect.height / 2);
                return evidence(element, { centerpoint_covered_by: top ? selectorFor(top) : null });
              });

            function styleEvidence(predicate, details) {
              return visibleElements.filter((element) => predicate(getComputedStyle(element), element)).slice(0, maxEvidence).map((element) => evidence(element, details(getComputedStyle(element), element)));
            }

            const gradients = styleEvidence((style) => /gradient\(/i.test(style.backgroundImage), (style) => ({ background_image: style.backgroundImage.slice(0, 240) }));
            const backdropFilters = styleEvidence((style) => style.backdropFilter !== 'none' || style.webkitBackdropFilter !== 'none', (style) => ({ backdrop_filter: style.backdropFilter || style.webkitBackdropFilter }));
            const shadows = styleEvidence((style) => style.boxShadow !== 'none' || style.textShadow !== 'none', (style) => ({ box_shadow: style.boxShadow, text_shadow: style.textShadow }));
            const fixedOrSticky = styleEvidence((style) => ['fixed', 'sticky'].includes(style.position), (style) => ({ position: style.position }));
            const animated = styleEvidence((style) => style.animationName !== 'none' && style.animationDuration !== '0s', (style) => ({ animation_name: style.animationName, animation_duration: style.animationDuration, animation_iteration_count: style.animationIterationCount }));
            const transitioned = styleEvidence((style) => style.transitionDuration.split(',').some((duration) => Number.parseFloat(duration) > 0), (style) => ({ transition_property: style.transitionProperty, transition_duration: style.transitionDuration }));
            const largeRadius = styleEvidence((style) => Math.max(...[style.borderTopLeftRadius, style.borderTopRightRadius, style.borderBottomLeftRadius, style.borderBottomRightRadius].map((value) => Number.parseFloat(value) || 0)) >= 24, (style) => ({ border_radius: [style.borderTopLeftRadius, style.borderTopRightRadius, style.borderBottomLeftRadius, style.borderBottomRightRadius].join(' ') }));
            const pills = styleEvidence((style, element) => {
              const rect = element.getBoundingClientRect();
              const radius = Math.max(...[style.borderTopLeftRadius, style.borderTopRightRadius, style.borderBottomLeftRadius, style.borderBottomRightRadius].map((value) => Number.parseFloat(value) || 0));
              return rect.height >= 12 && radius >= rect.height / 2 - 1;
            }, (style) => ({ border_radius: style.borderRadius }));

            const vocabulary = { card: 0, panel: 0, tile: 0, badge: 0, chip: 0, pill: 0 };
            for (const element of all) {
              const tokens = `${element.id} ${element.className || ''}`.toLowerCase();
              for (const key of Object.keys(vocabulary)) if (new RegExp(`\\b${key}`).test(tokens)) vocabulary[key] += 1;
            }

            const evidenceSets = {
              horizontal_overflow_elements: horizontalOverflowElements,
              clipped_text: clippedText,
              tiny_text: tinyText,
              low_contrast_text: lowContrast,
              missing_alt: missingAlt,
              unnamed_interactive: unnamedInteractive,
              occluded_interactive: occludedInteractive,
              gradients,
              backdrop_filters: backdropFilters,
              shadows,
              fixed_or_sticky: fixedOrSticky,
              animated,
              transitioned,
              large_radius: largeRadius,
              pill_like: pills,
            };
            const counts = Object.fromEntries(Object.entries(evidenceSets).map(([key, value]) => [key, value.length]));
            return {
              url: location.href,
              title: document.title,
              viewport: { width: viewportWidth, height: viewportHeight },
              document: { width: docWidth, height: docHeight, horizontal_overflow_px: Math.max(0, docWidth - viewportWidth) },
              counts: {
                dom_elements: all.length,
                visible_elements: visibleElements.length,
                text_elements: textElements.length,
                images: document.images.length,
                interactive: document.querySelectorAll(interactiveSelector).length,
                ...counts,
                vocabulary,
              },
              evidence: evidenceSets,
              notes: [
                'Contrast is approximate over transparency and does not evaluate images, gradients, canvas, or video.',
                'Counts are capped by max-evidence; inspect evidence arrays before treating counts as totals.',
                'This report is not a complete accessibility audit.',
              ],
            };
          },
          { minimumFontPx, minimumContrast, maxEvidence },
        );
        reports.push({ name: viewport.name, theme, state: state.name, reduced_motion: reducedMotion, observations: observed(), ...result });
        await context.close();
        }
      }
    }
  } finally {
    await browser.close();
  }

  const output = {
    schema_version: 1,
    kind: 'xenia-web-proof-inspection',
    requested_url: url,
    generated_at: new Date().toISOString(),
    thresholds: { minimum_font_px: minimumFontPx, minimum_contrast: minimumContrast, max_evidence: maxEvidence },
    runtime: { node: process.version, browser: 'chromium', browser_version: browserVersion },
    states,
    reduced_motion: reducedMotion,
    reports,
  };
  await fs.writeFile(out, `${JSON.stringify(output, null, 2)}\n`, 'utf8');
  console.log(out);
}

main().catch((error) => {
  console.error(`inspect: ${error.message}`);
  process.exitCode = 1;
});
