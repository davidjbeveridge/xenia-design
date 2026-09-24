# Deterministic runtime (experimental)

This runtime is under implementation. Engineering checks, creative quality, and local-model parity are separate gates. A passed action receipt proves only its named checks. Do not describe a generated file, mock transport, or screenshot as proof of the complete campaign.

## Run a mechanical stage

Use Python 3 and the installed director's `scripts/xenia.py`. Paths below are relative to the project, except the CLI itself. No model is needed for this example.

Save `run.json`:

```json
{
  "intent": {
    "schema_version": 1,
    "audience": "designers",
    "outcome": "a validated local artifact",
    "ambition": "standard",
    "identity_fidelity": "strict",
    "experience_freedom": "constrained",
    "media": ["web"],
    "constraints": ["preserve canonical facts"],
    "claims": [],
    "preferences": {},
    "protected_strengths": [],
    "representation_constraints": {}
  },
  "stages": [{
    "schema_version": 1,
    "id": "normalize",
    "deps": [],
    "inputs": [],
    "execution_class": "deterministic",
    "budget": {"max_active_seconds": 30, "max_attempts": 2},
    "outputs": ["normalized.json"],
    "checks": ["json-valid"],
    "status": "ready"
  }]
}
```

```sh
python3 /path/to/xenia-design-director/scripts/xenia.py --project . --run-id example --json init run.json
python3 /path/to/xenia-design-director/scripts/xenia.py --project . --run-id example --json next
python3 /path/to/xenia-design-director/scripts/xenia.py --project . --run-id example --json execute normalize write-json '{"output":"normalized.json","value":{"ready":true}}'
python3 /path/to/xenia-design-director/scripts/xenia.py --project . --run-id example --json verify
```

`next` does not execute work. Run state and receipts live in `.visual-design/runs/example/`. Keep the run directory when resuming. Reusing an action requires valid fingerprints; output existence alone is insufficient. Preserve a failed or uncertain request instead of starting another run to hide the failure. Never edit a receipt to mark a check passed.

## Model requests and routing

Host requests emit bounded packets for the configured host model. `accept` validates the response against the persisted request. `local` uses an explicitly selected Ollama model and the same contracts; it does not install or download models. Artifact output is typed data with declared paths and base hashes, never generated shell.

Use deterministic tools for mechanical work and capability-appropriate models for judgment. Art direction, visual critique, and design diagnosis request high reasoning by default. Legacy cost-first escalation accepts a recorded failure; an explicit quality_authorization permits a suitable frontier request from the outset within budget, without manufacturing a failure. A model alias is a request, not evidence of the actual serving model. Preserve returned model identity, usage availability, attempts and elapsed time. Bytes are not tokens; unknown token counts stay unknown. Local text success does not establish vision, audio, or full-local creative parity.

At the packet budget or after twelve cycles with no new edit or acceptance evidence, record the bottleneck and change the experiment. Two meaningfully different failed repairs warrant Terra diagnosis. Do not repeat an unchanged request or silently increase the budget.

Build request packets with the bounded packet command before `request` or `local`:

```json
{"objective":"normalize one declared JSON artifact","files":["brief.txt"],"constraints":["preserve facts"],"output_contract":{},"checks":["json-valid"]}
```

```sh
python3 /path/to/xenia-design-director/scripts/xenia.py --project . --json packet packet-spec.json packets/request.json
```

The packet has a fixed 8k-token target and 16k-token ceiling. With an already installed tokenizer, `token_counts` records the `model-visible-packet-v1` payload count under the named encoding; metadata such as packet hashes and the count itself is excluded from that scope, so accounting cannot depend on itself. This encoding count is an estimate for a serving model that uses a different tokenizer, and is not billed usage. If no installed tokenizer is available, the count remains `unavailable`. `--tokenizer none` forces that honest unavailable state. Packets are never silently shortened; byte or token ceilings fail the command.

## Host media generation handoff

`generation-request` validates a bounded media specification and explicit provider capability, then persists a correlated host-tool request. It never dispatches a provider call, opens an account, or creates the media file. A host tool may create only the declared output; `generation-accept` validates that output's bytes, format and dimensions or duration, source hashes, rights, and provider receipt before it writes the new manifest and accepts the runtime stage.

```sh
python3 /path/to/xenia-design-director/scripts/xenia.py --project . --run-id example --json generation-request generate image-spec.json capability.json
# The authorized host tool creates the declared project output here.
python3 /path/to/xenia-design-director/scripts/xenia.py --project . --run-id example --json generation-accept generate provider-response.json
```

The capability JSON must explicitly say that the provider is installed, authenticated, tested, and authorized, with bounded check evidence. A rejected known response finalizes the stage as failed; a request with no response remains pending for explicit reconciliation. Neither command treats provider prose as proof.

## Evidence and closeout

Evidence binds source and artifact hashes, renderer, manifest and inspection status. Keep original editable sources beside rendered proof. Web stills cannot establish video continuity or audio quality. Missing media, stale hashes, uninspected outputs and unsupported checks must block their claims.

`finish` requires the complete intent media set and a bounded reflection. Supply the same opaque `--session-key` for every run within one host session, or `--host-session-id` to hash the host identifier locally. The fallback run identity is explicitly marked unknown and cannot promise cross-run session deduplication.

For an intent with more than one medium, `required.json` must also name a project-relative `campaign_package` JSON file. `finish` rechecks its bound sources, artifacts, adapter receipts, evidence, rights, and semantic-review status against every intent medium. A single-medium run may omit the package; if it supplies one, it is checked by the same gate. A package failure blocks artifact status without suppressing the closeout reflection or changing feedback transport status.

The closeout request includes deterministic telemetry; the agent adds a short evidence-based reflection. Feedback configuration and the durable outbox belong outside the project. The existing `session_feedback.py` transport sanitizes bounded fields, serializes submission, and reconciles uncertain creates before another attempt. Keep raw transcripts, source material and credentials out of issues. Artifact status and feedback delivery status remain separate, including for failed sessions.

## Dependencies and verification

Python handles the portable core. Optional capabilities require their actual libraries/tools: python-docx and a document renderer; Node with Playwright and browser binaries; `@oai/artifact-tool` for PPTX; Pillow and FFmpeg/FFprobe for media. Configure existing tool locations on the host. Do not embed a developer's home directory into product configuration or infer provider authorization from an installed program.

From the source checkout, run `python3 scripts/verify_runtime.py --node /path/to/node --node-modules-root /path/to/node_modules --output /new/evidence/directory --browser`. This retains command results and hashes and makes no model calls. A missing dependency fails its check. The command does not replace final rendered inspection, listening, the fixed benchmark, or user quality reviews.

The implementation contract and outstanding gates are in `docs/xenia-efficiency/IMPLEMENTATION.md` and `CONTINUATION.md` in the source repository. Installation alone is not release acceptance.

## Deterministic design actions

The standard registry also exposes `project-data` and `search-treatments`. Both actions take exactly `spec` and `output` parameters. The spec JSON and every path named by its `source_files` field must be declared stage inputs; the single output must be the sole declared JSON output.

`project-data` keeps facts in `canonical` and selects only existing IDs from `topology`, `theme`, and `scenario`:

```json
{
  "canonical": {"entities": [], "edges": [], "claims": []},
  "topology": {"name": "line", "positions": {}, "groups": {}},
  "theme": {"name": "light", "colors": {"background": "white"}, "type": {"body": "sans"}},
  "scenario": {"name": "full", "entity_ids": [], "edge_ids": [], "claim_ids": [], "values": {}}
}
```

Its output records canonical-data, topology, theme, and scenario hashes. The result remains `inspection: "uninspected"`; hashes and schema validity do not establish visual quality.

`search-treatments` accepts bounded categorical `axes`, a `seed`, `media`, and optional `count`, `protected`, `query`, `corpus`, and `reference_limit` fields. It returns deterministic candidate and lineage data plus optional owned mechanism references. It makes no model or browser calls and makes no quality claim.

## Web scene authoring

`web-author` writes one fresh explanatory-scene project from a JSON web-authoring spec. Its parameters are exactly `spec` and `output_dir`. The stage inputs must be exactly the spec file and every `sources[].path` named in it. The stage outputs must be exactly these six paths under `output_dir`, in this order: `index.html`, `styles.css`, `scene.json`, `entry.mjs`, `scene-player.mjs`, and `receipt.json`. Use only the `web-authoring-sources` check; it rechecks declared source hashes and does not render or inspect the generated scene.

```sh
python3 /path/to/xenia-design-director/scripts/xenia.py --project . --run-id example --json execute author web-author '{"spec":"scene.json","output_dir":"site"}'
```

`output_dir` must be a new project subdirectory. Existing outputs are never overwritten. A passed receipt records exact output hashes and source hashes, with `inspection: "uninspected"`; it does not establish browser rendering, accessibility, or visual quality.

For local model content mode, pass `--artifact-mode content` to `local`. The packet must provide an `output_contract` JSON schema. The controller owns the artifact path and base hash; the model supplies only JSON content. The controller validates the content against the bounded schema, then wraps it as `{"artifacts":[{"path":...,"content":...,"base_hash":...}]}` before the existing artifact writer checks paths and hashes.

Use an explicit portable adapter configuration when needed:

```json
{"node_path":"/path/to/node","node_modules_root":"/path/to/node_modules","docx_capability":true}
```

Pass it with `--adapter-config config.json`; the registry does not infer a developer-specific home directory.

The contact-sheet command requires the evidence array, manifest, and output:

```sh
python3 /path/to/xenia-design-director/scripts/xenia.py --project . --json contact-sheet evidence.json manifest.json proof/contact-sheet.png
```

Legacy conversion is explicit and typed; it preserves a source hash and emits conversion warnings:

```sh
python3 /path/to/xenia-design-director/scripts/xenia.py --project . --json import-legacy Intent legacy.json imported-intent.json
```

For offline evaluation without model calls, use the verification CLI:

```sh
python3 scripts/verify_runtime.py --node-modules-root /path/to/node_modules --output /path/to/evidence
python3 scripts/verify_runtime.py --node /path/to/node --node-modules-root /path/to/node_modules --output /path/to/evidence --browser
```

## Approved frontier evaluation preparation

`runtime.evaluation_requests.prepare_evaluation_request(project, manifest, authorization, task_id, seed, route, packet)` prepares one **host-required** benchmark dispatch record. It is not `Runtime.request`, does not call a model, and does not relax normal Sol/Astra request rules. Only `baseline_frontier` and `new_frontier_ablation` rows from the exact expanded evaluation matrix are eligible.

The manifest must bind approved quality-anchor JSON files, an executable JSON fixture for the exact task, and a qualified route record to current project-relative SHA-256 references. The authorization must exactly bind the evaluation ID, manifest hash, task, seed, route, fixture hash, an approved boolean, and a bounded rationale. The request inherits only the qualified route's model and effort and fixes the task boundary at 1200 active seconds and two repairs.

`validate_evaluation_response(request, response)` accepts only a correlated completed host observation with the qualified actual model/effort, internally consistent token telemetry, boundary compliance, and path-plus-hash output evidence references. Its result is `completed_uninspected`; it makes no quality, release, or benchmark-success claim. A separately approved benchmark host must perform any later dispatch and preserve this record.

For direct quality-first `Runtime.request`, include `quality_authorization` in the request packet: `{"approved": true, "model": "gpt-6-astra", "rationale": "Authorized high-reasoning visual critique"}`. It must match the explicit requested model and be tied to the actual task authorization. This is not inferred from a provider preference or a sampled design idea. The request persists the packet, so authority and requested effort remain auditable; actual serving identity/effort still depend on returned telemetry. Unapproved requests preserve the previous failure requirement.

The CLI `packet` specification accepts the same explicit `quality_authorization` field; it is hashed and counted in the bounded packet. `request --routing-task visual-critique|art-direction|design-diagnosis` selects the judgment route. Both route selection and HostAdapter validation check authorization, including request acceptance. Legacy unauthorised frontier requests remain blocked.
