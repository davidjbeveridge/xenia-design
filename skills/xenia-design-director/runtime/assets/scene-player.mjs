const finite = (value, name) => {
  if (typeof value !== 'number' || !Number.isFinite(value)) throw new TypeError(name + ' must be finite');
  return value;
};
const clamp = (value, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, finite(value, 'progress')));
export function evaluateScene(scene, progress, reducedMotion = false) {
  const p = clamp(progress); const states = scene.states || [];
  if (!states.length) throw new TypeError('scene requires states');
  const index = reducedMotion ? Math.min(states.length - 1, Math.max(0, Math.round(p * (states.length - 1)))) : Math.min(states.length - 1, Math.floor(p * (states.length - 1)));
  if (reducedMotion) return {state:states[index].id, progress:p, objects:states[index].objects || []};
  const right = Math.min(states.length - 1, index + 1), t = p * (states.length - 1) - index;
  const leftBy = Object.fromEntries((states[index].objects || []).map(o => [o.id, o]));
  const rightBy = Object.fromEntries((states[right].objects || []).map(o => [o.id, o]));
  if(JSON.stringify(Object.keys(leftBy).sort())!==JSON.stringify(Object.keys(rightBy).sort()))throw new TypeError('persistent object IDs must match');
  const objects = Object.keys(leftBy).sort().map(id => {
    const a=leftBy[id], b=rightBy[id], value=(o,k)=>finite(o[k]??(k==='scale'||k==='opacity'?1:0),k),lerp=k=>value(a,k)+(value(b,k)-value(a,k))*t;
    return {id, anchor:a.anchor, x:lerp('x'), y:lerp('y'), scale:lerp('scale'), opacity:Math.min(1,Math.max(0,lerp('opacity')))};
  });
  return {state: t < .5 ? states[index].id : states[right].id, progress:p, objects};
}
export function applyDOM(objects, elements = {}) {
  for (const object of objects) { const el=elements[object.id]; if (!el || !el.style) continue; el.style.transform = `translate(${object.x}px, ${object.y}px) scale(${object.scale})`; el.style.opacity = String(object.opacity); }
}
export function applySVG(objects, elements = {}) {
  for (const object of objects) { const el=elements[object.id]; if (!el || !el.setAttribute) continue; el.setAttribute('transform', `translate(${object.x} ${object.y}) scale(${object.scale})`); el.setAttribute('opacity', String(object.opacity)); }
}
export function applyCanvas(objects, ctx, drawObject) {
  if (!ctx || typeof drawObject !== 'function') return;
  if (ctx.clearRect) ctx.clearRect(0,0,ctx.canvas?.width || 0,ctx.canvas?.height || 0);
  for (const object of objects) { if (ctx.save) ctx.save(); if (ctx.translate) ctx.translate(object.x,object.y); if (ctx.scale) ctx.scale(object.scale,object.scale); ctx.globalAlpha=object.opacity; drawObject(ctx, object); if (ctx.restore) ctx.restore(); }
}
export function applyThree(objects, objectMap = {}) {
  for (const object of objects) { const target=objectMap[object.id]; if (!target) continue; if (target.position) { target.position.x=object.x; target.position.y=object.y; } if (target.scale) { target.scale.x=object.scale; target.scale.y=object.scale; } if (target.material && 'opacity' in target.material) { target.material.opacity=object.opacity; target.material.transparent=object.opacity < 1; } }
}
export class ScenePlayer {
  constructor(scene, target, options = {}) {
    this.scene=scene; this.target=target; this.options=options; this.progress=0; this.reducedMotion=!!options.reducedMotion; this.disposed=false; this.frame=null; this.timer=null; this.running=false;
    this.onScroll=()=>{ const max=(target?.scrollHeight || 0)-(target?.clientHeight || 0); this.seek(max > 0 ? (target.scrollTop || 0)/max : 0); };
    this.onKey=e=>{ const tag=(e.target?.tagName || '').toLowerCase(); if (['input','textarea','select','button'].includes(tag) || e.target?.isContentEditable) return; if(e.key==='ArrowRight')this.next(); if(e.key==='ArrowLeft')this.previous(); };
    this.scrollTarget=target?.ownerDocument?.scrollingElement===target?target.ownerDocument:target;
    this.scrollTarget?.addEventListener?.('scroll',this.onScroll); target?.addEventListener?.('keydown',this.onKey);
  }
  render() { const state=evaluateScene(this.scene,this.progress,this.reducedMotion); applyDOM(state.objects,this.options.dom); applySVG(state.objects,this.options.svg); applyCanvas(state.objects,this.options.canvas,this.options.drawObject); applyThree(state.objects,this.options.three); this.options.render?.(state,this.progress,this.reducedMotion); return state; }
  seek(value) { if(this.disposed) return this.progress; this.progress=clamp(value); this.render(); return this.progress; }
  next(){ return this.seek(Math.min(1,this.progress+1/Math.max(1,(this.scene.states?.length||1)-1))); }
  previous(){ return this.seek(Math.max(0,this.progress-1/Math.max(1,(this.scene.states?.length||1)-1))); }
  setReducedMotion(value){ this.reducedMotion=!!value; return this.render(); }
  stop(){ this.running=false; const cancel=this.options.cancelAnimationFrame || globalThis.cancelAnimationFrame; if(this.frame != null && cancel) cancel(this.frame); if(this.timer != null) clearTimeout(this.timer); this.frame=this.timer=null; }
  autoplay(){ this.stop(); if(this.disposed)return; const duration=this.options.durationMs??10000; if(!Number.isFinite(duration)||duration<=0)throw new TypeError('duration must be positive'); this.running=true; const raf=this.options.requestAnimationFrame || globalThis.requestAnimationFrame,clock=this.options.clock||(()=>performance.now());let last=clock(); const tick=()=>{if(!this.running||this.disposed)return; const now=clock(),delta=Math.max(0,now-last);last=now;this.seek(Math.min(1,this.progress+delta/duration)); if(this.progress>=1){this.running=false;return} if(raf)this.frame=raf(tick); else this.timer=setTimeout(tick,16)}; if(raf)this.frame=raf(tick); else this.timer=setTimeout(tick,16); }
  dispose(){ this.stop(); this.disposed=true; this.scrollTarget?.removeEventListener?.('scroll',this.onScroll); this.target?.removeEventListener?.('keydown',this.onKey); }
}
