import { createHash, randomUUID } from 'node:crypto';
import fs from 'node:fs/promises';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

export const LAYOUTS = new Set(['title', 'narrative', 'comparison', 'chart', 'image', 'closing']);
const VIEWPORT = { width: 1280, height: 720 };
const MAX_TABLE_ROWS = 30;
const MAX_TABLE_CELL_CHARS = 500;
const MAX_CHART_CATEGORIES = 24;
const MAX_CHART_SERIES = 8;

async function loadArtifactTool() {
  const root = process.env.XENIA_NODE_MODULES_ROOT;
  if (!root) throw new Error('@oai/artifact-tool is unavailable: XENIA_NODE_MODULES_ROOT is not configured');
  const packageRoot = path.resolve(root, '@oai', 'artifact-tool');
  const packageJson = path.join(packageRoot, 'package.json');
  let version;
  try { version = JSON.parse(await fs.readFile(packageJson, 'utf8')).version; } catch { throw new Error('@oai/artifact-tool is unavailable in configured node_modules_root'); }
  if (typeof version !== 'string' || !version) throw new Error('@oai/artifact-tool has no usable version');
  const module = await import(pathToFileURL(path.join(packageRoot, 'dist', 'artifact_tool.mjs')).href);
  return { ...module, version };
}

function finite(value) { return typeof value === 'number' && Number.isFinite(value); }
function contained(child, root) {
  const relative = path.relative(root, child);
  return relative === '' || (!relative.startsWith(`..${path.sep}`) && relative !== '..' && !path.isAbsolute(relative));
}
function validateBounds(bounds, slideNumber) {
  if (bounds === undefined) return;
  if (!bounds || typeof bounds !== 'object' || Array.isArray(bounds)) throw new Error(`slide ${slideNumber} bounds must be an object`);
  for (const field of ['left', 'top', 'width', 'height']) if (!finite(bounds[field])) throw new Error(`slide ${slideNumber} bounds.${field} must be finite`);
  if (bounds.width <= 0 || bounds.height <= 0 || bounds.left < 0 || bounds.top < 0 || bounds.left + bounds.width > VIEWPORT.width || bounds.top + bounds.height > VIEWPORT.height) throw new Error(`slide ${slideNumber} bounds outside viewport`);
}

export function validateDeckSpec(spec) {
  if (!spec || typeof spec !== 'object' || Array.isArray(spec) || !Array.isArray(spec.slides) || spec.slides.length !== 6) throw new Error('deck requires exactly six slides');
  if (!spec.identity || typeof spec.identity !== 'object' || typeof spec.identity.font !== 'string' || !spec.identity.font.trim()) throw new Error('canonical identity font is required');
  return spec.slides.map((slide, i) => {
    const number = i + 1;
    if (!slide || typeof slide !== 'object' || Array.isArray(slide) || !LAYOUTS.has(slide.layout)) throw new Error(`slide ${number} has unsupported layout`);
    if (typeof slide.title !== 'string' || !slide.title.trim() || slide.title.length > 140) throw new Error(`slide ${number} title is invalid or overlong`);
    if (slide.sourceRefs !== undefined && (!Array.isArray(slide.sourceRefs) || slide.sourceRefs.length > 20 || !slide.sourceRefs.every(value => typeof value === 'string' && value.trim() && value.length <= 500))) throw new Error(`slide ${number} sourceRefs must be bounded strings`);
    validateBounds(slide.bounds, number);
    if (slide.body !== undefined && (typeof slide.body !== 'string' || slide.body.length > 1000)) throw new Error(`slide ${number} body is invalid or overlong`);
    if (slide.layout === 'comparison' && (!Array.isArray(slide.rows) || !slide.rows.length || slide.rows.length > MAX_TABLE_ROWS || !slide.rows.every(row => Array.isArray(row) && row.length === 2 && row.every(value => typeof value === 'string' && value.length <= MAX_TABLE_CELL_CHARS)))) throw new Error(`slide ${number} comparison requires bounded two-column text rows`);
    if (slide.layout === 'chart') {
      if (!Array.isArray(slide.categories) || !slide.categories.length || slide.categories.length > MAX_CHART_CATEGORIES || !slide.categories.every(value => typeof value === 'string' && value.trim() && value.length <= 120)) throw new Error(`slide ${number} chart requires bounded category labels`);
      if (!Array.isArray(slide.series) || !slide.series.length || slide.series.length > MAX_CHART_SERIES || !slide.series.every(series => series && typeof series === 'object' && typeof series.name === 'string' && series.name.trim() && series.name.length <= 120 && Array.isArray(series.values) && series.values.length === slide.categories.length && series.values.every(finite))) throw new Error(`slide ${number} chart series must match categories with finite values`);
    }
    if (slide.layout === 'image' && (typeof slide.imagePath !== 'string' || !slide.imagePath.trim())) throw new Error(`slide ${number} image layout requires imagePath`);
    return slide;
  });
}

async function regularSource(imagePath, sourceRoot) {
  const requested = path.resolve(imagePath);
  const info = await fs.lstat(requested);
  if (!info.isFile() || info.isSymbolicLink()) throw new Error('image source must be a regular non-symlink file');
  if (sourceRoot !== undefined) {
    const requestedRoot = path.resolve(sourceRoot);
    const rootInfo = await fs.lstat(requestedRoot);
    if (!rootInfo.isDirectory() || rootInfo.isSymbolicLink()) throw new Error('sourceRoot must be a real directory');
    const root = await fs.realpath(requestedRoot);
    const actual = await fs.realpath(requested);
    if (!contained(actual, root)) throw new Error('image source is outside sourceRoot');
  }
  return requested;
}
function sha256(bytes) { return createHash('sha256').update(bytes).digest('hex'); }
async function hashFile(file) { return sha256(await fs.readFile(file)); }
async function filesUnder(directory) {
  const files = [];
  for (const entry of await fs.readdir(directory, { withFileTypes: true })) {
    const target = path.join(directory, entry.name);
    if (entry.isFile()) files.push(target);
    else if (entry.isDirectory()) files.push(...await filesUnder(target));
    else throw new Error('slide export produced a non-regular artifact');
  }
  return files.sort();
}
const box = (slide, text, left, top, width, height, family, size = 24, bold = false) => {
  const shape = slide.shapes.add({ geometry: 'textbox', position: { left, top, width, height }, fill: 'none', line: { fill: 'none', width: 0 } });
  shape.text = text; shape.text.style = { typeface: family, fontSize: size, bold, color: '#111111', autoFit: 'shrinkText' }; return shape;
};

async function buildPresentationDetail(spec, { sourceRoot } = {}) {
  const { Presentation } = await loadArtifactTool(); const slides = validateDeckSpec(spec); const presentation = Presentation.create({ slideSize: VIEWPORT }); const sources = [];
  for (const [index, item] of slides.entries()) {
    const slide = presentation.slides.add(); slide.background.fill = '#FFFFFF'; box(slide, item.title, 72, 42, 1136, 62, spec.identity.font, 34, true);
    if (item.sourceRefs?.length) slide.speakerNotes.textFrame.setText(`Sources: ${item.sourceRefs.join(', ')}`);
    if (item.layout === 'title' || item.layout === 'closing') box(slide, item.body || '', 100, 220, 1080, 180, spec.identity.font, 28);
    else if (item.layout === 'narrative') box(slide, item.body || '', 100, 150, 1080, 300, spec.identity.font, 24);
    else if (item.layout === 'comparison') { const table = slide.tables.add({ rows: item.rows.length + 1, columns: 2, left: 100, top: 150, width: 1080, height: 360 }); [['Left', 'Right'], ...item.rows].forEach((row, rowIndex) => row.forEach((value, columnIndex) => table.cells.set(rowIndex, columnIndex, value))); }
    else if (item.layout === 'chart') { slide.charts.add('bar', { position: { left: 120, top: 150, width: 1040, height: 400 }, categories: item.categories, series: item.series, hasLegend: true }); }
    else if (item.layout === 'image') { const source = await regularSource(item.imagePath, sourceRoot); const bytes = await fs.readFile(source); sources.push({ slide: index + 1, path: source, sha256: sha256(bytes) }); slide.images.add({ blob: bytes, contentType: 'image/png', alt: item.alt || item.title, fit: 'contain', position: { left: 160, top: 140, width: 960, height: 480 } }); }
  }
  return { presentation, slides, sources };
}

// Preserve the original public construction API; exportDeck retains the extra
// source hashes in its receipt rather than changing callers' presentation type.
export async function buildPresentation(spec, options = {}) {
  return (await buildPresentationDetail(spec, options)).presentation;
}

async function newOutputDirectory(outputDir, outputRoot) {
  const output = path.resolve(outputDir);
  try { await fs.lstat(output); throw new Error('outputDir must be new and must not overwrite an existing path'); } catch (error) { if (error?.code !== 'ENOENT') throw error; }
  const requestedRoot = path.resolve(outputRoot ?? path.dirname(output));
  if (outputRoot !== undefined) try { const rootInfo = await fs.lstat(requestedRoot); if (rootInfo.isSymbolicLink()) throw new Error('outputRoot must not be a symlink'); } catch (error) { if (error?.code !== 'ENOENT') throw error; }
  if (!contained(output, requestedRoot)) throw new Error('outputDir is outside outputRoot');
  await fs.mkdir(requestedRoot, { recursive: true });
  const realRoot = await fs.realpath(requestedRoot); const parent = path.dirname(output); await fs.mkdir(parent, { recursive: true }); const realParent = await fs.realpath(parent);
  if (!contained(realParent, realRoot)) throw new Error('outputDir traverses outside outputRoot');
  const staging = path.join(realParent, `.xenia-slides-stage-${process.pid}-${randomUUID()}`); await fs.mkdir(staging, { recursive: false }); return { output, staging };
}

export async function exportDeck(spec, outputDir, { render = true, sourceRoot, outputRoot } = {}) {
  const { PresentationFile, version } = await loadArtifactTool(); const { presentation, slides, sources } = await buildPresentationDetail(spec, { sourceRoot }); const { output, staging } = await newOutputDirectory(outputDir, outputRoot);
  try {
    const stagedPptx = path.join(staging, 'deck.pptx'); await (await PresentationFile.exportPptx(presentation)).save(stagedPptx);
    if (render) for (const [index, slide] of presentation.slides.items.entries()) { const rendered = await slide.export({ format: 'png', scale: 1 }); await fs.writeFile(path.join(staging, `slide-${index + 1}.png`), new Uint8Array(await rendered.arrayBuffer())); }
    const stagedArtifacts = await filesUnder(staging); await fs.rename(staging, output); const artifacts = stagedArtifacts.map(file => path.join(output, path.relative(staging, file)));
    return { pptx: path.join(output, 'deck.pptx'), artifacts, inspection: 'uninspected', sourceHashes: sources, outputHashes: Object.fromEntries(await Promise.all(artifacts.map(async file => [path.relative(output, file), await hashFile(file)]))), renderer: { name: '@oai/artifact-tool', version, format: 'pptx', renderFormat: render ? 'png' : null, slideCount: slides.length }, sourceRefs: slides.map((slide, index) => ({ slide: index + 1, refs: [...(slide.sourceRefs || [])] })) };
  } catch (error) { await fs.rm(staging, { recursive: true, force: true }); throw error; }
}
