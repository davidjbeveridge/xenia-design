import fs from 'node:fs/promises';
import path from 'node:path';
console.error('START');
const {exportDeck}=await import('../skills/xenia-design-director/runtime/adapters/slides.mjs');
console.error('IMPORT_DONE');
const output=process.argv[2],imagePath=process.argv[3];
if(!output||!imagePath)throw Error('usage: node runtime_slides_smoke.mjs OUTPUT_DIR PNG_INPUT');
const slides=['title','narrative','comparison','chart','image','closing'].map(layout=>({layout,
  title:`Synthetic ${layout}`,body:'Editable engineering smoke content',sourceRefs:['Synthetic diagnostic content'],
  imagePath,rows:[['Observation','Decision']],categories:['A','B'],series:[{name:'Synthetic values',values:[1,2]}]}));
console.error('EXPORT_START');
const result=await exportDeck({identity:{font:'Arial'},slides},output);
await fs.writeFile(path.join(output,'receipt.json'),JSON.stringify(result,null,2));
console.error('EXPORT_DONE');console.log(JSON.stringify(result));
