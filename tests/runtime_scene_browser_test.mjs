import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import http from 'node:http';
import path from 'node:path';
import { chromium } from 'playwright';

const root = process.cwd();
const proofDir = process.env.XENIA_PROOF_DIR || '/tmp/xenia-scene-browser-proof';
await fs.mkdir(proofDir, { recursive: true });
const modulePath = path.join(root, 'skills/xenia-design-director/runtime/assets/scene-player.mjs');
const sceneDir = path.join(root, 'tests/fixtures/scenes');
const server = http.createServer(async (req, res) => {
  try {
    if (req.url === '/scene-player.mjs') { res.setHeader('content-type', 'text/javascript'); res.end(await fs.readFile(modulePath)); return; }
    if (req.url?.startsWith('/scene/')) { res.setHeader('content-type', 'application/json'); res.end(await fs.readFile(path.join(sceneDir, path.basename(req.url)))); return; }
    res.setHeader('content-type', 'text/html'); res.end('<!doctype html><style>html,body{margin:0;height:1800px}#stage{width:100%;height:200px;position:relative}#dom span{position:absolute;width:18px;height:18px;background:#111}svg{width:100%;height:200px}canvas{border:1px solid #999}</style><button id="next">Next</button><main id="stage"><div id="dom"></div><svg id="svg"></svg><canvas id="canvas" width="240" height="120"></canvas></main><script type="module">import {ScenePlayer} from "/scene-player.mjs"; window.ScenePlayer=ScenePlayer;</script>');
  } catch (error) { res.statusCode = 500; res.end(String(error)); }
});
await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
const port = server.address().port; const browser = await chromium.launch({headless:true}); const results=[]; let status='failed';
try {
  for (const width of [390, 1024]) {
    for (const file of ['observation.json','comparison.json','recovery.json']) {
      const page = await browser.newPage({viewport:{width,height:700}}); const pageErrors=[]; page.on('pageerror', e=>pageErrors.push(String(e))); await page.emulateMedia({reducedMotion:'reduce'}); await page.goto(`http://127.0.0.1:${port}/`); await page.waitForFunction(() => Boolean(window.ScenePlayer));
      const scene=await (await fetch(`http://127.0.0.1:${port}/scene/${file}`)).json();
      const initial=await page.evaluate(({scene})=>{
        const objects=scene.states[0].objects; const dom={}; const svg={}; for(const o of objects){const el=document.createElement('span');el.id=`dom-${o.id}`;el.textContent=o.anchor;document.querySelector('#dom').append(el);dom[o.id]=el;const g=document.createElementNS('http://www.w3.org/2000/svg','g');g.id=`svg-${o.id}`;const rect=document.createElementNS('http://www.w3.org/2000/svg','rect');rect.setAttribute('width','18');rect.setAttribute('height','18');rect.setAttribute('fill','#111');g.append(rect);document.querySelector('#svg').append(g);svg[o.id]=g;}
        const canvas=document.querySelector('#canvas'),ctx=canvas.getContext('2d'); const draw=(c,o)=>{c.fillStyle='#111';c.fillRect(0,0,8,8)}; const target=document.scrollingElement || document.documentElement; const player=new window.ScenePlayer(scene,target,{dom,svg,canvas:ctx,drawObject:draw,reducedMotion:false});
        window.__player=player; window.__ctx=ctx; window.__dom=dom; window.__svg=svg; player.seek(.5); return player.render();
      },{scene});
      assert.equal(initial.objects[0].x,(scene.states[0].objects[0].x+scene.states[1].objects[0].x)/2);
      await page.evaluate(()=>document.querySelector('#next').onclick=()=>window.__player.next()); await page.locator('#next').click(); const button=await page.evaluate(()=>window.__player.progress); await page.locator('body').click({position:{x:300,y:300}}); await page.keyboard.press('ArrowLeft'); const keyboard=await page.evaluate(()=>window.__player.progress); await page.mouse.move(200,600); await page.mouse.wheel(0,300); await page.waitForFunction(()=>window.__player.progress>0 && window.__player.progress<1); const scroll=await page.evaluate(()=>({progress:window.__player.progress,top:window.scrollY,scrollTop:document.scrollingElement.scrollTop})); const result=await page.evaluate(()=>{const p=window.__player;p.seek(.8);const forward=p.render();p.seek(.2);const reverse=p.render();p.seek(.2);const stable=p.render();p.setReducedMotion(true);p.seek(.2);const reduced=p.render();const domTransform=window.__dom[Object.keys(window.__dom)[0]].style.transform;const svgTransform=window.__svg[Object.keys(window.__svg)[0]].getAttribute('transform');const data=window.__ctx.getImageData(0,0,240,120).data;const first=reduced.objects[0]; const pixel=window.__ctx.getImageData(Math.floor(first.x)+1,Math.floor(first.y)+1,1,1).data[3]>0;p.dispose();const afterDispose=p.seek(.1);return {forward,reverse,stable,reduced,domTransform,svgTransform,pixel,afterDispose,scrollHeight:document.scrollingElement.scrollHeight}});
      assert.equal(result.forward.objects[0].x,scene.states[0].objects[0].x+(scene.states[1].objects[0].x-scene.states[0].objects[0].x)*.8); assert.equal(result.reverse.objects[0].x,result.stable.objects[0].x); assert.equal(button,1); assert.equal(keyboard,0); assert.ok(scroll.progress>0 && scroll.progress<1); assert.ok(scroll.scrollTop>0); assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false); assert.equal(result.reduced.objects[0].x,scene.states[0].objects[0].x); assert.ok(result.domTransform.includes('translate')); assert.ok(result.svgTransform.includes('translate')); assert.equal(result.pixel,true); assert.equal(result.afterDispose,.2); assert.ok(result.scrollHeight>700); assert.deepEqual(pageErrors,[]);
      await page.evaluate(()=>{window.scrollTo(0,0);window.__player.reducedMotion=false;window.__player.progress=.5;window.__player.render()}); await page.screenshot({path:path.join(proofDir,`${width}-${file}.png`),fullPage:false}); results.push({width,file,result}); await page.close();
    }
  }
  status='passed';
} finally { await browser.close(); await new Promise(resolve=>server.close(resolve)); await fs.writeFile(path.join(proofDir,'results.json'),JSON.stringify({status,results,three:'unsupported_injected_adapter_only'},null,2)); }
console.log(JSON.stringify({status,proofDir,viewports:[390,1024],sceneCount:results.length,three:'unsupported_injected_adapter_only'}));
