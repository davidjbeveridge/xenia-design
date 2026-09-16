#!/usr/bin/env node
// Fixed registry driver. It accepts paths selected by the Python registry only.
import fs from 'node:fs/promises';
import path from 'node:path';
import { exportDeck } from './slides.mjs';

const [specPath, outputDir, projectRoot, ...extra] = process.argv.slice(2);
if (!specPath || !outputDir || !projectRoot || extra.length) throw new Error('usage: slides-cli SPEC OUTPUT_DIR PROJECT_ROOT');
const root = path.resolve(projectRoot);
const specFile = path.resolve(specPath);
const output = path.resolve(outputDir);
const relative = path.relative(root, specFile);
if (relative.startsWith(`..${path.sep}`) || relative === '..' || path.isAbsolute(relative)) throw new Error('spec must be inside project root');
const spec = JSON.parse(await fs.readFile(specFile, 'utf8'));
const result = await exportDeck(spec, output, { render: true, sourceRoot: root, outputRoot: root });
const receipt = path.join(output, 'receipt.json');
await fs.writeFile(receipt, JSON.stringify(result, null, 2) + '\n', 'utf8');
process.stdout.write(JSON.stringify({ ...result, artifacts: [...result.artifacts, receipt] }) + '\n');
