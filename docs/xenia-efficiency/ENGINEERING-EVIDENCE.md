# Engineering evidence

This is an implementation checkpoint, not creative-quality or release acceptance. The complete contract remains IMPLEMENTATION.md. Final creative fixtures require quality-anchor review 1; the blinded benchmark and review 2 have not run.

## Integration checkpoint 1

Command:

```sh
python3 scripts/verify_runtime.py --node /path/to/existing/node --node-modules-root /path/to/existing/node_modules --output /new/evidence/directory --browser
```

Executed with the bundled Python and Node runtimes. Receipt: `/tmp/xenia-integration-checkpoint-1/receipt.json`. Results: suite validation passed; 206 Python tests passed in 15.532 seconds; scene unit checks, slide contract checks, workbench browser checks and scene browser checks passed. `git diff --check` passed. Later code changes require a subsequent integration checkpoint.

## Current integration checkpoint

Receipt: `/tmp/xenia-integration-checkpoint-3/receipt.json`. All six groups passed: suite contracts, 269 Python tests (42.201 seconds), scene tests, slide tests, workbench browser tests and scene browser tests. The command supplied the existing Node package root explicitly. Checkpoint 2's missing slide package configuration remains recorded as a failed check; it was corrected rather than suppressed.

A final narrow evaluation-response guard now rehashes the immutable request and accepts finite fractional active seconds while enforcing repair/time limits. Its four targeted tests passed after the full checkpoint. No broad functionality changed afterward. Final checksum and whitespace verification is recorded at closeout.

The runtime now includes strict Direction/Experiment/Critic records, persisted routing and retry accounting, bounded packet construction, registered projection/search/web-author actions, content-only local output, host-generated media request/acceptance, and a campaign package gate required for multi-medium finish. Scoped evaluation request preparation requires frozen approval/fixture/qualification hashes; it does not dispatch a model or create benchmark results.

## Real adapter proof

| Surface | Evidence | What it establishes |
|---|---|---|
| Mechanical CLI | `/tmp/xenia-documented-mechanical/.visual-design/runs/example/state.json` | Documented init/execute/verify completes one registered JSON action without a model call. |
| Installation | `tests/test_runtime_installation.py` | Copy/selective dependency closure and imports from an unrelated working directory; upgrade isolation and manual backup/restore in temporary projects. Fresh installation also completed actual web capture and six-slide export using explicit existing Node/package paths, without checkout dependency links. |
| Workbench | `/tmp/xenia-integration-checkpoint-1/browser/workbench-390.png` | Actual semantic controls, export/reload, scoped undo/reset, warnings and responsive layout. The root inspected the mobile render. |
| Scene player | `/tmp/xenia-scene-root-proof-final/results.json` | Actual page scroll, button/keyboard, interpolation, reverse, reduced-motion endpoints, Canvas pixels, overflow and disposal across three engineering scenes and two viewport widths. Three.js remains an injected seam. |
| PPTX | `/tmp/xenia-slides-real-proof-tight-2/receipt.json` | Six rendered slides with editable native text/table/chart, source/output hashes and preserved supplied image. All six PNGs were inspected. |
| PPTX opened in another renderer | `/tmp/xenia-slides-pdf-proof/deck.pdf` | LibreOffice opened the PPTX and exported six PDF pages; all six rasterized pages were inspected. No PowerPoint claim. Chart labels need final design work. |
| Documents | `/var/folders/qy/_1qh1jk50qq32qjfr7dnkmvm0000gn/T/xenia-documents-smoke-ul0nw2s7/documents-smoke-receipt.json` | One-page brief and four-page report, editable content, figure/table/caption/citation/page breaks, PDFs and source preservation. All five rendered pages were inspected. These are sparse synthetic engineering fixtures. |
| Media | `/var/folders/qy/_1qh1jk50qq32qjfr7dnkmvm0000gn/T/xenia-media-smoke-r9169ptx/media-smoke-receipt.json` | Real audio transform, three ordered frames encoded into 1.5 seconds of video, decoded first/last pixels proving order, re-encode and two exact image crop dimensions. No artistic/listening acceptance. |
| Longer diagnostic media | `/tmp/xenia-media-runtime.5sAB7y/receipt.json` | Separate real 15-second audio and 10-second video transforms and duration probes. |
| Web | `tests/test_runtime_web.py`, `tests/test_runtime_adapter_registry.py` | Real seeded defect detection, strict declared outputs, Chromium metadata and matching state/theme/viewport/motion matrices. |
| Web authoring | `/tmp/xenia-web-authoring-root-proof/` | Actual two-object long-label fixture at widths 320/390/768/1024/1440, keyboard/button state changes, reduced motion, resize and geometry assertions. Root inspected mobile and desktop renders. Twelve authoring/action tests passed. Plain engineering content; no final showcase claim. React source seam exists but rendered lifecycle remains unverified because React is absent. |

Temporary paths are local evidence pointers, not portable release artifacts. The saved smoke scripts and tests reproduce engineering checks with existing capabilities. Final release evidence must be retained with the final campaign package.

## Local model evidence

The raw Qwen 3B transport smoke returned the requested small JSON response: 203 input tokens, 6 output tokens and 20.108 seconds as reported by Ollama. See `evidence/ollama-transport-smoke.json`.

Three subsequent structured-artifact attempts failed: the first emitted multiple JSON objects; the schema-constrained retry timed out at five seconds; a changed experiment with a 60-second ceiling returned malformed/truncated JSON after 3.801 seconds. The third receipt is `/tmp/xenia-local-schema-timeout60-project/experiment-receipt.json`. Failures were preserved, and no artifact was written. Response usage was unavailable in that failure receipt; latency measured by the controller is not token cost. This does not qualify local structured authoring, vision, audio or creative parity. It also does not establish that the model can never work with a different bounded experiment.

The new explicit content-only mode delegates JSON content while the controller supplies the persisted output path and base hash. It has deterministic schema, malformed-output and stale-base tests. One changed live normalization experiment passed: Qwen 3B trimmed and lowercased the supplied phrase in 2.614 seconds, reporting 247 input and 12 output tokens. See `evidence/ollama-content-normalization-smoke.json`. The model was stopped after this experiment. One success supports further qualification; it is not a reliable success-rate estimate or creative-parity result.

An installed GPT-OSS 20B model then ran the same content task with an explicitly limited 4096-token context, a 45-second deadline and no other resident model. Memory preflight found 32 GiB physical RAM and 59% free. It returned invalid JSON in 22.611 seconds, reporting 265 input and 8 output tokens. No artifact was written. See `evidence/ollama-20b-content-smoke.json`. The model was stopped afterward; this route remains unqualified.

## Interpretation

Mechanical coverage and fewer model calls are useful only if required outcomes survive. The fixed 12-task benchmark, failures in its denominators, task-clustered preference uncertainty, six blinded user pairs, rights/provenance checks and final medium-specific inspection remain required. Unit test totals and engineering smoke outputs cannot replace those gates.

Bounded implementation used Luna and Terra; Spark was unavailable. The active root was last verified as Astra/medium, so no claim is made that root integration ran on Terra. Aggregate implementation token usage and the plan's routing-percentage target have not been measured. The large token totals in the historical audit describe those earlier sessions, not this implementation or billed cost.
