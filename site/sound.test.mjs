import assert from 'node:assert/strict';

class Param { constructor(value = 0) { this.value = value; } setValueAtTime(v) { this.value = v; } linearRampToValueAtTime(v) { this.value = v; } exponentialRampToValueAtTime(v) { this.value = v; } setTargetAtTime(v) { this.value = v; } cancelScheduledValues() {} }
class Node { constructor() { this.connections = []; this.gain = new Param(); this.frequency = new Param(); } connect(node) { this.connections.push(node); return node; } disconnect() { this.connections = []; } start() {} stop() { this.onended?.(); } }
class MockContext { static instances = []; static resumeGate = null; constructor() { this.state = 'suspended'; this.currentTime = 0; this.destination = new Node(); this.nodes = []; MockContext.instances.push(this); } createGain() { const n = new Node(); this.nodes.push(n); return n; } createOscillator() { const n = new Node(); this.nodes.push(n); return n; } createDynamicsCompressor() { const n = new Node(); this.nodes.push(n); return n; } async resume() { if (MockContext.resumeGate) await MockContext.resumeGate; this.state = 'running'; } async suspend() { this.state = 'suspended'; } async close() { this.state = 'closed'; } }

globalThis.AudioContext = MockContext;
const visibilityListeners = new Set();
globalThis.document = { hidden: false, addEventListener(type, fn) { if (type === 'visibilitychange') visibilityListeners.add(fn); }, removeEventListener(type, fn) { if (type === 'visibilitychange') visibilityListeners.delete(fn); } };
const { createReefSound } = await import('./sound.js');

const sound = createReefSound({ bellInterval: 1_000_000 });
assert.equal(MockContext.instances.length, 0, 'constructor creates no audio context');
assert.equal(sound.isPlaying, false);
await sound.toggle();
assert.equal(MockContext.instances.length, 1, 'first deliberate toggle creates context');
assert.equal(sound.isPlaying, true);
assert.ok(MockContext.instances[0].nodes.length <= 14, 'voice graph remains bounded');
sound.setVolume(4);
sound.setMood('specimen');
await sound.stop();
assert.equal(sound.isPlaying, false);
assert.equal(MockContext.instances[0].state, 'closed', 'stop suspends and closes the context');
await sound.toggle();
assert.equal(MockContext.instances.length, 2, 'a later deliberate toggle may create a fresh context');
document.hidden = true;
visibilityListeners.forEach(listener => listener());
await new Promise(resolve => setImmediate(resolve));
assert.equal(sound.isPlaying, false, 'hidden tabs stop audio');
document.hidden = false;
visibilityListeners.forEach(listener => listener());
assert.equal(sound.isPlaying, false, 'visibility does not auto-resume audio');
sound.destroy();
assert.equal(sound.isPlaying, false);

let releaseResume;
MockContext.resumeGate = new Promise(resolve => { releaseResume = resolve; });
const raced = createReefSound({ bellInterval: 1_000_000 });
const starting = raced.toggle();
await raced.stop();
releaseResume();
assert.equal(await starting, false, 'a stop during resume cannot resurrect audio');
assert.equal(raced.isPlaying, false);
MockContext.resumeGate = null;
console.log('sound.test.mjs: all assertions passed');
