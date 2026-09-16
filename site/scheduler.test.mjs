import assert from 'node:assert/strict';
import { createScheduler } from './scheduler.js';

let nextId = 0;
const callbacks = new Map();
const requestFrame = callback => { const id = ++nextId; callbacks.set(id, callback); return id; };
const cancelFrame = id => callbacks.delete(id);
const flushOne = time => { const entry = callbacks.entries().next().value; if (entry) { const [id, callback] = entry; callbacks.delete(id); callback(time); } };
let running = true;
let frames = 0;
const scheduler = createScheduler({ shouldRun: () => running, requestFrame, cancelFrame, onFrame: () => { frames += 1; } });

scheduler.restart();
assert.equal(callbacks.size, 1, 'start schedules one frame');
scheduler.restart(); scheduler.restart();
assert.equal(callbacks.size, 1, 'rapid restarts keep one pending callback');
flushOne(100);
assert.equal(callbacks.size, 1, 'a frame schedules only its successor');
running = false; scheduler.restart();
assert.equal(callbacks.size, 0, 'pause cancels the pending callback');
assert.equal(frames, 1, 'pause does not render an extra frame');
running = true; scheduler.restart(); flushOne(200);
assert.equal(frames, 2, 'resume continues from a single callback');
scheduler.stop();
assert.equal(callbacks.size, 0, 'stop cancels background work');
console.log('scheduler.test.mjs: all assertions passed');
