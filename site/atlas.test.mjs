import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { skills, stages, manifestIds } from './skills-data.js';

assert.equal(skills.length, 19, 'the atlas covers the complete manifest');
assert.deepEqual([...manifestIds].sort(), JSON.parse(readFileSync(new URL('../manifest.json', import.meta.url), 'utf8')).skills.sort(), 'atlas matches actual suite manifest');
assert.equal(new Set(manifestIds).size, 19, 'skill ids are unique');
assert.equal(new Set(skills.map(skill => skill.demo)).size, 19, 'each skill has a distinct demo type');
assert.equal(stages.length, 4, 'skills are grouped into four stages');
for (const skill of skills) {
  assert.ok(skill.id === 'xenia' || skill.id.startsWith('xenia-'), `${skill.id} uses the canonical namespace`);
  assert.ok(stages.some(stage => stage.id === skill.stage), `${skill.id} has a known stage`);
  for (const field of ['name', 'role', 'summary', 'pain', 'purpose', 'how', 'output', 'when', 'prompt', 'demoLabel']) assert.ok(skill[field]?.trim(), `${skill.id} has ${field}`);
  const words = skill.description.trim().split(/\s+/).length;
  assert.ok(words >= 100 && words <= 170, `${skill.id} description is ${words} words; expected 100–170`);
}
console.log('atlas.test.mjs: all assertions passed');
