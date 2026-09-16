import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdtemp, mkdir, rm, symlink, writeFile } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { exportDeck, validateDeckSpec } from '../skills/xenia-design-director/runtime/adapters/slides.mjs';

const slides = ['title', 'narrative', 'comparison', 'chart', 'image', 'closing'].map((layout, i) => ({
  layout, title: `Slide ${i + 1}`, body: 'Synthetic smoke', imagePath: '/tmp/no-image.png',
  rows: layout === 'comparison' ? [['Before', 'After']] : undefined,
  categories: layout === 'chart' ? ['Now', 'Next'] : undefined,
  series: layout === 'chart' ? [{ name: 'Values', values: [1, 2] }] : undefined,
}));
const spec = { identity: { font: 'Arial' }, slides };
assert.equal(validateDeckSpec(spec).length, 6);
assert.throws(() => validateDeckSpec({ ...spec, slides: slides.slice(0, 5) }));
assert.throws(() => validateDeckSpec({ ...spec, slides: slides.map(slide => ({ ...slide, bounds: { left: 0, top: 0, width: 'wide', height: 720 } })) }));
assert.throws(() => validateDeckSpec({ ...spec, slides: slides.map(slide => ({ ...slide, body: 'x'.repeat(1001) })) }));
assert.throws(() => validateDeckSpec({ ...spec, slides: slides.map(slide => slide.layout === 'chart' ? { ...slide, categories: Array(25).fill('x') } : slide) }));
assert.throws(() => validateDeckSpec({ ...spec, slides: slides.map(slide => slide.layout === 'comparison' ? { ...slide, rows: Array(31).fill(['A', 'B']) } : slide) }));

const temporary = await mkdtemp(path.join(os.tmpdir(), 'xenia-slides-test-'));
try {
  const sourceRoot = path.join(temporary, 'source'); const outputRoot = path.join(temporary, 'output');
  await mkdir(sourceRoot); await mkdir(outputRoot);
  const image = path.join(sourceRoot, 'input.png');
  await writeFile(image, Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVQIHWP4z8DwHwAFgAI/ScL2WQAAAABJRU5ErkJggg==', 'base64'));
  const exportSpec = { ...spec, slides: slides.map(slide => ({ ...slide, imagePath: image, sourceRefs: ['Synthetic source'] })) };
  const result = await exportDeck(exportSpec, path.join(outputRoot, 'deck'), { render: false, sourceRoot, outputRoot });
  assert.equal(result.renderer.name, '@oai/artifact-tool'); assert.equal(result.sourceHashes.length, 1);
  assert.match(result.sourceHashes[0].sha256, /^[a-f0-9]{64}$/); assert.match(result.outputHashes['deck.pptx'], /^[a-f0-9]{64}$/);
  assert.deepEqual(result.sourceRefs[0].refs, ['Synthetic source']);
  const pptxContents = execFileSync('unzip', ['-l', result.pptx], { encoding: 'utf8' });
  assert.match(pptxContents, /ppt\/slides\/charts\/chart1\.xml/);
  assert.match(execFileSync('unzip', ['-p', result.pptx, 'ppt/slides/slide3.xml'], { encoding: 'utf8' }), /<a:tbl/);
  await assert.rejects(() => exportDeck(exportSpec, path.join(outputRoot, 'deck'), { render: false, sourceRoot, outputRoot }), /must be new/);
  await symlink(image, path.join(sourceRoot, 'linked.png'));
  await assert.rejects(() => exportDeck({ ...exportSpec, slides: exportSpec.slides.map(slide => slide.layout === 'image' ? { ...slide, imagePath: path.join(sourceRoot, 'linked.png') } : slide) }, path.join(outputRoot, 'symlink-source'), { render: false, sourceRoot, outputRoot }), /non-symlink/);
  await writeFile(path.join(temporary, 'outside.png'), Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVQIHWP4z8DwHwAFgAI/ScL2WQAAAABJRU5ErkJggg==', 'base64'));
  await assert.rejects(() => exportDeck({ ...exportSpec, slides: exportSpec.slides.map(slide => slide.layout === 'image' ? { ...slide, imagePath: path.join(temporary, 'outside.png') } : slide) }, path.join(outputRoot, 'other'), { render: false, sourceRoot, outputRoot }), /outside sourceRoot/);
} finally { await rm(temporary, { recursive: true, force: true }); }
console.log('ok');
