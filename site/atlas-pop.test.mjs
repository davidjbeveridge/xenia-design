import assert from 'node:assert/strict';
import { chromium } from 'playwright';
const browser = await chromium.launch();
try {
  for (const width of [1440,1096,390,320]) {
    const page = await browser.newPage({viewport:{width,height:1035},reducedMotion:'reduce'});
    const errors=[]; page.on('pageerror',e=>errors.push(e.message));
    await page.goto('http://127.0.0.1:8766');
    assert.equal(await page.locator('#skill-atlas aside').count(),0);
    assert.equal(await page.locator('.atlas-toolbar').evaluate(e=>getComputedStyle(e).position),'sticky');
    assert.equal(await page.locator('.specimen-svg').isVisible(),true);
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
    await page.locator('.atlas-browse summary').click();
    await page.locator('.atlas-search').fill('imag');
    assert.ok(await page.locator('.atlas-skill-button:visible').count()>=1);
    await page.keyboard.press('Escape');
    assert.equal(await page.locator('.atlas-browse').getAttribute('open'),null);
    await page.locator('.atlas-browse summary').click();
    await page.locator('.atlas-search').fill('');
    assert.equal(await page.locator('.atlas-skill-button:visible').count(),19);
    await page.getByRole('button',{name:'Image Enrichment',exact:true}).click();
    await page.locator('.atlas-depth summary').click();
    assert.equal(await page.locator('.atlas-copy-grid section').count(),5);
    await page.locator('select[data-crop]').selectOption('portrait');
    await page.locator('[data-action=crop]').click();
    assert.equal(await page.locator('svg image').getAttribute('data-crop'),'portrait');
    await page.getByRole('button',{name:'Next skill',exact:true}).click();
    assert.match(await page.locator('.atlas-index').innerText(),/motion enrichment/i);
    assert.deepEqual(errors,[]);
    await page.close();
  }
  console.log('PASS: no sidebar, floating nav, search/Escape, all19 accessible, details retained, visual crop and next skill at4 widths');
} finally {await browser.close();}
