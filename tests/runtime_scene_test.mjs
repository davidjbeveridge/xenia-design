import assert from 'node:assert/strict';
import { ScenePlayer } from '../skills/xenia-design-director/runtime/assets/scene-player.mjs';
const scene = {states:[{id:'a'},{id:'b'},{id:'c'}]};
const events = []; const target = { addEventListener:(n,f)=>events.push(['add',n,f]), removeEventListener:(n,f)=>events.push(['remove',n,f]) };
const renders=[]; const player = new ScenePlayer(scene,target,{render:(_s,p,r)=>renders.push([p,r])});
assert.equal(player.seek(.8), .8); player.previous(); player.next(); player.setReducedMotion(true); assert.equal(renders.at(-1)[1], true);
player.dispose(); const before=renders.length; player.seek(.2); assert.equal(renders.length,before); assert.equal(events.filter(x=>x[0]==='remove').length,2);
console.log('ok');
