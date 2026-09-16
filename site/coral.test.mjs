import assert from 'node:assert/strict';
import { buildColony, MODES, mountCoral } from './coral.js';

const a = buildColony(3847, 'reef', 900, 600);
const b = buildColony(3847, 'reef', 900, 600);
assert.deepEqual(a, b, 'same seed produces identical geometry');
assert.notDeepEqual(a, buildColony(3848, 'reef', 900, 600), 'different seed changes geometry');
assert.deepEqual(buildColony(0, 'reef', 900, 600), buildColony(0, 'reef', 900, 600), 'zero seed is replayable');
assert.notDeepEqual(buildColony(0, 'reef', 900, 600), a, 'zero seed remains distinct from default seed');
assert.equal(a.branches.length, MODES.reef.count, 'reef uses its configured density');
assert.notEqual(buildColony(3847, 'specimen').branches.length, a.branches.length, 'modes change composition density');
assert.notDeepEqual(buildColony(3847, 'bloom'), a, 'bloom geometry differs from reef');
assert.ok(a.branches.every(branch => branch.arms.length === 8), 'every crown has eight feathery arms');
assert.ok(a.branches.every(branch => branch.arms.every(arm => arm.pinnules.length === 16 && arm.pinnules.filter(p => p.side < 0).length === 8 && arm.pinnules.filter(p => p.side > 0).length === 8)), 'every arm has paired pinnule detail');

const inert = mountCoral(null);
assert.deepEqual(inert.snapshotState(), { seed: 3847, mode: 'reef', time: 0, camera: { x: 0, y: 0, zoom: 1 } });
console.log('coral.test.mjs: all assertions passed');
