#!/usr/bin/env node
// Exact computed-style evidence from an isolated Chrome page; no screenshot tolerances.
import {spawn} from "node:child_process";
import {createHash} from "node:crypto";
import {mkdtemp, readFile, rm} from "node:fs/promises";
import {tmpdir} from "node:os";
import {join, resolve} from "node:path";
import {pathToFileURL} from "node:url";

const [mode, specPath, page, viewport = "1200x800"] = process.argv.slice(2);
const fail = msg => { throw new Error(msg); };
const propPattern = /^(?:color|background-(?:color|image)|(?:box|text)-shadow|opacity|font-(?:family|size|weight|style|stretch|variant-numeric|feature-settings|variation-settings)|line-height|letter-spacing|(?:row|column)-gap|(?:min-|max-)?(?:width|height)|(?:margin|padding)-(?:top|right|bottom|left)|border-(?:(?:top|right|bottom|left)-(?:color|width|style)|(?:top|bottom)-(?:left|right)-radius))$/;
const identifier = /^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$/;
let browser, profile;
try {
  if (!["check","extract"].includes(mode) || !specPath || !page || !/^\d{2,4}x\d{2,4}$/.test(viewport)) {
    fail("Usage: style_contract.mjs check|extract CONTRACT.json PAGE.html|URL [1200x800]");
  }
  const raw = await readFile(specPath);
  const spec = JSON.parse(raw);
  const hash = createHash("sha256").update(raw).digest("hex");
  if (spec.schema !== "xenia-style-contract-v1" || !identifier.test(spec.revision || "") ||
      typeof spec.product !== "string" || !spec.product.trim() ||
      !Array.isArray(spec.rules) || !spec.rules.length || !["approved","proposed"].includes(spec.status) ||
      (mode === "check" && spec.status !== "approved")) fail("Expected a revisioned style contract; check requires approved status");
  const seen = new Set();
  for (const rule of spec.rules) {
    if (!identifier.test(rule.id || "") || seen.has(rule.id) || !rule.selector || typeof rule.selector !== "string" ||
        !rule.properties || !Object.entries(rule.properties).length) fail("Invalid or duplicate rule");
    seen.add(rule.id);
    for (const [property, value] of Object.entries(rule.properties)) {
      if (!propPattern.test(property) || !(mode === "extract" && value === null) &&
          (typeof value !== "string" || !value.trim() || /\b(?:var|env|attr)\(|\bcurrentcolor\b/i.test(value))) {
        fail("Use explicit CSS values in supported longhand properties: " + property);
      }
    }
  }
  profile = await mkdtemp(join(tmpdir(), "xenia-style-"));
  const chrome = process.env.CHROME || (process.platform === "darwin"
    ? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" : "chromium");
  browser = spawn(chrome, ["--headless", "--remote-debugging-pipe", "--disable-gpu", "--no-first-run",
                           "--disable-background-networking", "--disable-extensions", "--user-data-dir="+profile],
                  {stdio:["ignore","ignore","ignore","pipe","pipe"]});
  let seq = 0, buffer = "";
  const pending = new Map();
  const rejectAll = err => { for (const h of pending.values()) h.reject(err); pending.clear(); };
  browser.on("error", rejectAll);
  browser.on("exit", () => rejectAll(new Error("Chrome exited")));
  browser.stdio[4].setEncoding("utf8").on("data", chunk => {
    buffer += chunk;
    let stop;
    while ((stop = buffer.indexOf("\0")) !== -1) {
      const line = buffer.slice(0,stop);
      buffer = buffer.slice(stop+1);
      if (!line) continue;
      const msg = JSON.parse(line);
      const h = pending.get(msg.id);
      if (h) { pending.delete(msg.id); msg.error ? h.reject(new Error(msg.error.message)) : h.resolve(msg.result); }
    }
  });
  const send = (method, params={}, sessionId) => new Promise((resolve,reject) => {
    const id = ++seq;
    const timeout = setTimeout(() => {pending.delete(id);reject(new Error("Chrome timed out at " + method));}, 12000);
    pending.set(id,{resolve:v=>{clearTimeout(timeout);resolve(v);},reject:e=>{clearTimeout(timeout);reject(e);}});
    browser.stdio[3].write(JSON.stringify({id,method,params,sessionId})+"\0", e => {
      if (e) { const callback = pending.get(id); pending.delete(id); callback?.reject(e); }
    });
  });
  const {targetId} = await send("Target.createTarget",{url:"about:blank"});
  const {sessionId} = await send("Target.attachToTarget",{targetId,flatten:true});
  const [width,height] = viewport.split("x").map(Number);
  await send("Emulation.setDeviceMetricsOverride",{width,height,deviceScaleFactor:1,mobile:false},sessionId);
  const url = /^(?:https?|file):\/\//.test(page) ? new URL(page).href : pathToFileURL(resolve(page)).href;
  const nav = await send("Page.navigate",{url},sessionId);
  if (nav.errorText) fail(nav.errorText);
  const inspect = async (rules, expectedUrl, extracting) => {
    while (location.href === "about:blank" || document.readyState !== "complete") {
      await new Promise(r=>setTimeout(r,30));
    }
    if (location.href !== expectedUrl) throw new Error("Unexpected navigation: " + location.href);
    await document.fonts.ready;
    const normal = (property,value) => {
      if (!CSS.supports(property,value) || /^(?:inherit|initial|unset|revert(?:-layer)?)$/i.test(value)) {
        throw new Error("Not an explicit supported value: " + property + "=" + value);
      }
      if (property === "color" || property === "background-color" || property.endsWith("-color")) {
        const node = document.createElement("span");
        node.style.setProperty("all","initial","important");
        node.style.setProperty("color",value,"important");
        document.documentElement.append(node);
        const canonical = getComputedStyle(node).color;
        node.remove();
        return canonical;
      }
      return value.trim();
    };
    const results = [];
    for (const rule of rules) {
      const nodes = [...document.querySelectorAll(rule.selector)];
      if (!nodes.length) { results.push({id:rule.id,selector:rule.selector,error:"No matching element"}); continue; }
      const measurements = nodes.map((node, index) => {
        const css = getComputedStyle(node);
        return Object.fromEntries(Object.entries(rule.properties).map(([property, value])=>{
          const actual=css.getPropertyValue(property);
          const expected=extracting ? null : normal(property,value);
          return [property,{actual,expected,match:actual===expected,index}];
        }));
      });
      results.push({id:rule.id,selector:rule.selector,measurements});
    }
    return results;
  };
  const expr = `(${inspect})(${JSON.stringify(spec.rules)},${JSON.stringify(url)},${mode==="extract"})`;
  let evidence;
  for (let attempt=0; attempt<4; attempt++) {
    try {
      evidence = await send("Runtime.evaluate",{expression:expr,awaitPromise:true,returnByValue:true},sessionId);
      if (!evidence.exceptionDetails && evidence.result.value) break;
      if (!evidence.exceptionDetails) throw new Error("Page inspection did not return evidence");
      fail(evidence.exceptionDetails.exception?.description || evidence.exceptionDetails.text);
    } catch(e) {
      if (!/context|navigation|Cannot find/i.test(e.message) || attempt === 3) throw e;
      await new Promise(r=>setTimeout(r,100));
    }
  }
  const results=evidence.result.value;
  if (mode==="extract") {
    const rules=results.map(r=>{
      if(r.error) fail(r.id + ": " + r.error);
      const [first,...rest]=r.measurements;
      if(rest.some(set=>Object.keys(first).some(k=>set[k].actual!==first[k].actual))) {
        fail(r.id+": matches have multiple styles; split them into explicit variants");
      }
      return {id:r.id,selector:r.selector,properties:Object.fromEntries(Object.entries(first).map(([k,v])=>[k,v.actual]))};
    });
    console.log(JSON.stringify({schema:spec.schema,product:spec.product,revision:spec.revision+"-draft",
      status:"proposed",provenance:{kind:"computed-style",source:url,viewport},rules},null,2));
  } else {
    const mismatches=results.flatMap(r=>r.error?[{id:r.id,error:r.error}]:r.measurements.flatMap(values=>
      Object.entries(values).filter(([,v])=>!v.match).map(([property,v])=>({id:r.id,property,...v}))));
    const checks=results.reduce((n,r)=>n+(r.measurements||[]).reduce((m,x)=>m+Object.keys(x).length,0),0);
    console.log(JSON.stringify({revision:spec.revision,sha256:hash,viewport, checks,pass:!mismatches.length,mismatches},null,2));
    if (mismatches.length) process.exitCode=1;
  }
} catch(e) {
  console.error(e.message);
  process.exitCode=2;
} finally {
  if (browser) {
    const done = new Promise(r=>browser.once("close",r));
    browser.kill();
    let timer;
    await Promise.race([done, new Promise(r=>{timer=setTimeout(r,1500);})]);
    clearTimeout(timer);
  }
  if (profile) await rm(profile,{recursive:true,force:true}).catch(()=>{});
}
