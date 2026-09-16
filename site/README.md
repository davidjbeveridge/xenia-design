# Xenia Design landing page

This is a dependency-free static page. Preview it from this directory with:

```sh
python3 -m http.server 8766 --bind 127.0.0.1
```

Then open [the preview](http://127.0.0.1:8766). This does not publish the site.

The coral edition combines original generated artwork, a seeded Canvas colony,
opt-in synthesized Web Audio, and detailed interactive examples for all 19 skills.
Examples are local illustrations, not live agent or paid-provider executions.

Run `node coral.test.mjs`, `node sound.test.mjs`, and `node atlas.test.mjs`
for dependency-free geometry, sound lifecycle, and skill-coverage checks.
With Playwright installed and the preview running, `node browser.test.mjs` checks
desktop/phone layouts, reduced motion, seed replay, saved frames, skill demos and sound controls.
An existing Playwright installation can be selected with `XENIA_PLAYWRIGHT_MODULE`;
override the preview URL with `XENIA_PREVIEW_URL` when needed.

Design rationale, asset provenance and verification evidence live in
`../design-artifacts/coral-colony/`. No remote fonts, trackers or media services
are contacted by the page. Saved frames remain in memory until reload; download
ones you want to keep. Sound starts only after an explicit action and stops when
the tab is hidden.
