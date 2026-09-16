// Browser checks. Start the local site, then run with Playwright available.
import assert from 'node:assert/strict';
const { chromium } = await import(process.env.XENIA_PLAYWRIGHT_MODULE || 'playwright');
const url = process.env.XENIA_PREVIEW_URL || 'http://127.0.0.1:8766';

const audioMock = () => {
  class Param { constructor(value = 0) { this.value = value; } setValueAtTime(v) { this.value = v; } linearRampToValueAtTime(v) { this.value = v; } exponentialRampToValueAtTime(v) { this.value = v; } setTargetAtTime(v) { this.value = v; } cancelScheduledValues() {} }
  class Node { constructor() { this.gain = new Param(); this.frequency = new Param(); } connect() {} disconnect() {} start() {} stop() { this.onended?.(); } }
  class AudioContextMock { constructor() { this.state = 'suspended'; this.currentTime = 0; this.destination = new Node(); window.__audioContexts.push(this); } createGain() { return new Node(); } createOscillator() { return new Node(); } createDynamicsCompressor() { return new Node(); } async resume() { this.state = 'running'; } async suspend() { this.state = 'suspended'; } async close() { this.state = 'closed'; } }
  window.__audioContexts = [];
  window.AudioContext = AudioContextMock;
};

async function pageWith(options = {}) {
  const page = await browser.newPage({ viewport: options.viewport || { width: 1440, height: 900 }, reducedMotion: options.reducedMotion || 'no-preference' });
  await page.addInitScript(audioMock);
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.goto(url);
  await page.locator('.atlas-skill-button').first().waitFor({ state: 'attached' });
  return { page, errors };
}

const browser = await chromium.launch({ headless: true });
try {
  for (const width of [1440, 390, 320]) {
    const { page, errors } = await pageWith({ viewport: { width, height: 900 }, reducedMotion: 'reduce' });
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, `${width}px has no horizontal overflow`);
    assert.equal(await page.locator('.atlas-skill-button').count(), 19, 'atlas exposes all nineteen skills');
    assert.equal(await page.locator('#motion-toggle').isDisabled(), true, 'reduced motion disables motion toggle');
    await page.close();
    assert.deepEqual(errors, [], `${width}px has no page errors`);
  }

  const { page, errors } = await pageWith();
  const seed = page.locator('#seed-input');
  await page.getByRole('button', { name: 'Specimen', exact: true }).click();
  await seed.fill('123456');
  await page.getByRole('button', { name: 'Replay', exact: true }).click();
  await page.getByRole('button', { name: /Keep this version/ }).click();
  await page.getByRole('button', { name: 'Bloom', exact: true }).click();
  await seed.fill('654321');
  await page.getByRole('button', { name: 'Replay', exact: true }).click();
  await page.getByRole('button', { name: /Keep this version/ }).click();
  assert.equal(await page.locator('.saved-colony').count(), 2, 'two colony versions can be saved');
  await page.locator('.saved-colony').first().getByRole('button', { name: 'Restore structure' }).click();
  assert.match(await page.locator('#stage-seed').textContent(), /123456/);
  assert.equal(await page.locator('[data-colony-mode="specimen"]').getAttribute('aria-pressed'), 'true');

  // Every atlas control is exercised once. This catches detached handlers and demo-specific exceptions.
  const skills = page.locator('.atlas-skill-button');
  for (let i = 0; i < await skills.count(); i++) {
    await page.locator('.atlas-browse summary').click();
    await skills.nth(i).click();
    const controls = page.locator('.atlas-demo button');
    for (let j = 0; j < await controls.count(); j++) await controls.nth(j).click();
    assert.equal(await page.locator('.specimen-svg').isVisible(), true, 'each skill has a visible specimen');
    assert.doesNotMatch(await page.locator('.specimen-svg').evaluate(e => e.outerHTML), /NaN|undefined/, 'specimen geometry is valid');
  }
  assert.deepEqual(errors, [], 'all nineteen atlas demos remain error-free after their actions');
  await page.close();

  const audioPage = await pageWith();
  assert.equal(await audioPage.page.evaluate(() => window.__audioContexts.length), 0, 'audio does not autoplay');
  await audioPage.page.getByRole('button', { name: /Sound off/ }).click();
  assert.equal(await audioPage.page.evaluate(() => window.__audioContexts.length), 1, 'sound starts from deliberate toggle');
  assert.equal(await audioPage.page.getByRole('button', { name: /Sound on/ }).getAttribute('aria-pressed'), 'true');
  await audioPage.page.getByRole('button', { name: /Sound on/ }).click();
  assert.equal(await audioPage.page.evaluate(() => window.__audioContexts[0].state), 'closed', 'sound toggle tears down audio');

  // Selecting the atlas skill is silent; its explicit cue button is user-initiated audio.
  await audioPage.page.locator('.atlas-browse summary').click();
  await audioPage.page.getByRole('button', { name: 'Music Enrichment', exact: true }).click();
  assert.equal(await audioPage.page.evaluate(() => window.__audioContexts.length), 1, 'selecting the music skill does not autoplay audio');
  await audioPage.page.getByRole('button', { name: 'Cue tide transition', exact: true }).click();
  assert.equal(await audioPage.page.evaluate(() => window.__audioContexts.length), 2, 'explicit atlas cue starts audio');
  assert.equal(await audioPage.page.evaluate(() => window.__audioContexts[1].state), 'running');
  await audioPage.page.getByRole('button', { name: 'Stop cue', exact: true }).click();
  assert.equal(await audioPage.page.evaluate(() => window.__audioContexts[1].state), 'closed', 'atlas stop cue tears down audio');
  await audioPage.page.close();
  console.log('PASS: responsive layout, atlas actions, colony persistence, reduced motion and explicit audio lifecycle');
} finally {
  await browser.close();
}
