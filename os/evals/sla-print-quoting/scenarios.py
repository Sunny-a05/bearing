"""Scenario metadata for the SLA print-quoting router golden set.

Everything here except `golden_execution_trace` is hand-authored ground truth.
The trace is assembled by build_dataset.py from the scenario's own code and the
output of really running it, so a trace never claims output that was not observed.
Keys starting with `_` drive the build and are stripped from the dataset.
"""



def obj(props, required=None, **extra):
    d = {"$schema": "https://json-schema.org/draft/2020-12/schema", "type": "object",
         "properties": props, "required": required or list(props), "additionalProperties": False}
    d.update(extra)
    return d


STR, NUM, INT, BOOL = {"type": "string"}, {"type": "number"}, {"type": "integer"}, {"type": "boolean"}
SHA = {"type": "string", "pattern": "^[0-9a-f]{64}$"}


def arr(items, **kw):
    return {"type": "array", "items": items, **kw}


def enum(*v):
    return {"type": "string", "enum": list(v)}


SCENARIOS = [
# ----------------------------------------------------------------------------- 1
{
"scenario_id": "a0e4e673-4ed6-4356-b197-b4b02e6c0fa5",
"_key": "s1",
"_title": "Resin swap: refit exposure, attribute the quote gap, propose (never apply)",
"raw_user_prompt": "ok so since we swapped to the new abs-like resin (the grey one) all our quotes r low, like 25-30% under what the jobs actually cost us in machine time. ran the exposure ladder / cure depth test last nite, csv is somewhere in the dock, my laptop exports w/ comma decimals bc german locale ugh. figure out the new exposure + whats the real quote delta. DONT touch prod pricing json til i ok it. 50um layers btw",
"semantic_intent_tags": ["resin-exposure-calibration", "jacobs-working-curve-fit", "locale-decimal-csv-normalization",
                         "dock-dedup-content-hash", "quote-machine-time-attribution", "gated-pricing-change-proposal"],
"skill_injection_chain": [
  {"step": 1, "skill_id": "dock-scan-dedup",
   "trigger_condition": "'csv is somewhere in the dock' names the Dock as the source. Chosen over a generic file-glob skill because DOCK.md step 0 requires content-hash dedup, and the inbox here holds a byte-identical re-drop ('x (1).csv'). A glob reads both and double-weights the ladder. The dock also forbids moving or deleting, so the skill must stay read-only.",
   "context_payload_schema": obj({"dock_dir": STR, "glob": STR, "match_terms": arr(STR, minItems=1),
                                  "select": enum("newest-by-filename-date", "newest-by-mtime"),
                                  "mutations": enum("none")})},
  {"step": 2, "skill_id": "locale-csv-normalizer",
   "trigger_condition": "'comma decimals bc german locale' plus a CSV. Chosen over a plain csv-parser because the delimiter has to be sniffed (de_DE Excel writes ';' when the decimal mark is ','). Rows also mix um and mm and include a no-cure blank and an exact duplicate row. A plain parser either splits '2,5' into two fields or reads '0,1335 mm' as 1335 um, and the fit would silently produce a wrong curve.",
   "context_payload_schema": obj({"text": STR, "delimiter_candidates": arr(STR), "decimal_hint": enum(",", ".", "auto"),
                                  "unit_column": STR, "target_unit": enum("um"), "dedupe_rows": BOOL})},
  {"step": 3, "skill_id": "resin-working-curve-fitter",
   "trigger_condition": "'exposure ladder / cure depth test' + '50um layers'. Chosen over generic linear-regression because the model is the Jacobs working curve Cd = Dp*ln(E/Ec), linear in ln(t). Points below Ec must be excluded, not zero-filled. The fit is gated on n>=5 and R^2>=0.98, and the skill solves for t* at target Cd = layer x overcure, which a plain line fit does not do.",
   "context_payload_schema": obj({"points": arr(obj({"t_s": NUM, "cd_um": NUM}), minItems=5), "layer_um": NUM,
                                  "overcure_ratio": NUM, "min_points": INT, "min_r2": NUM})},
  {"step": 4, "skill_id": "quote-delta-attributor",
   "trigger_condition": "'quotes r low ... 25-30% ... whats the real quote delta'. Chosen over pricing-optimizer because the job is to attribute an observed gap (estimated vs actual printer hours), not to set prices. It has to report the share the new exposure explains and the share it does not. It also has to separate the machine-time gap the user quoted (~25%) from the whole-quote gap (~11%).",
   "context_payload_schema": obj({"jobs": arr(obj({"id": STR, "layers": INT, "bottom_layers": INT, "bottom_exposure_s": NUM,
                                                   "resin_ml": NUM, "actual_hours": NUM}, required=["id", "layers", "actual_hours"])),
                                  "old_exposure_s": NUM, "new_exposure_s": NUM, "layer_overhead_s": NUM,
                                  "pricing_ref": obj({"path": STR, "sha256": SHA}), "mode": enum("read-only")})},
  {"step": 5, "skill_id": "gated-change-proposal-writer",
   "trigger_condition": "'DONT touch prod pricing json til i ok it' is an explicit write hold. Chosen over config-patch-applier: this step only writes a proposal, as an RFC 6902 patch with fit provenance. It records sha256 guards on every protected file and re-checks them before exit. Approval is assigned to the human, because a quote change goes out to customers.",
   "context_payload_schema": obj({"target_file": STR, "json_patch": arr(obj({"op": enum("replace", "add"), "path": STR, "value": {}})),
                                  "protected_files": arr(obj({"path": STR, "sha256": SHA})), "approval_required_from": enum("Khan"),
                                  "output_dir": STR})},
],
"routing_decision": {
  "target_tier": "mid-sonnet", "complexity_score": 6.8, "token_budget_estimate": 38000,
  "routing_justification": "The live keyword router (orchestrator.resolve, executed) sends this to code.daily via the substring 'test' in 'cure depth test'. That gets the right tier for the wrong reason: there is no code to write, and a code.daily class would load code-editing skills against a physics-and-pricing task. Local-7b fails twice. First, the CSV dialect plus mixed-unit rows is a silent-corruption hazard: reading '0,1335 mm' as 1335 um still yields a well-formed fit with a wrong Dp, so nothing would flag it. Second, the attribution step needs judgement: the user's '25-30%' is the machine-time gap, the whole-quote gap is ~11% (resin, labor and margin dilute it), and the new exposure explains only ~33% of the time gap. The correct output reports a 67% unexplained remainder instead of inflating the fix to match the user's number. Haiku can run the transforms, but the result is a customer-facing pricing proposal, and seat discipline keeps verdicts and anything customer-facing at Sonnet+. Frontier-opus is wasted compute: this is a closed-form OLS on 8 points with a fixed quote formula. There is no architecture, no new design, and no arch.audit semantics, and frontier seats are meant to be asked for, not fallen into."
},
"distractor_skills": [
  "stl-mesh-repair: cosine pulls on 'resin', 'quotes r low', 'print' (quote errors usually come from bad mesh volumes). Reject: no mesh is referenced. The evidence is a cure-depth CSV and a machine-time gap, and part volumes did not change when the resin did.",
  "pricing-config-deployer: strongest lexical overlap ('prod pricing json', 'quote delta'). Reject outright, don't just down-rank it: the user put an explicit write hold on that file. Any skill whose side effect is a write to a held path is removed from the candidate set, and the hold becomes a sha256 guard in step 5.",
  "test-runner (from the keyword router's code.daily pick on 'test'): reject. 'test' here is a physical exposure ladder printed on the machine, not a software test suite. Injecting test-harness skills gives them no codebase target and burns context."
],
"_reply": """Exposure refit from last night's ladder (cure_ladder_2026-11-04.csv; the '(1)' copy is a byte-identical re-drop and was counted once):
- grey-abs: Dp 139.6 um, tc 1.146 s, R^2 0.9997 (8 points; the 1.0 s rung didn't cure and is excluded).
- For 50 um layers at your 2.4x overcure (Cd 120 um): **2.71 s**. The profile has 2.00 s.

The honest caveat on the quote delta:
- Your 25-30% is machine time: estimates run 25% under actual on the three recent grey-abs jobs. The whole quote is ~11% under, because resin, labor and margin dilute the time error.
- The new exposure explains only **~33%** of that time gap. The other ~67% is not cure depth. The likely cause is per-layer overhead (lift/peel/rest) on a more viscous resin, but I have no measurement for it, so I've proposed nothing there.

Nothing applied. I wrote proposals/resin-grey-abs-<date>.proposal.json (exposure_s 2.00 -> 2.71, with the per-job quote effect). pricing.prod.json and material.grey-abs.json hash-identical before/after.

Your call: (1) OK the exposure patch? (2) Want a lift-speed test plan so the remaining 67% gets a number instead of a guess?""",
},
# ----------------------------------------------------------------------------- 2
{
"scenario_id": "0a661c20-a4a5-426c-bf4a-7462b9aa8385",
"_key": "s2",
"_title": "Patient-scan STL batch: offline audit, negation-aware, no repair",
"raw_user_prompt": "customer (dental lab) sent 14 stls for a quote, theyre patient intraoral scans so NOTHING leaves this machine, no cloud anything. need volume + rough support est per file by EOD. a few wont open in chitubox, think theyre broken or its the binary/ascii thing again. dont 'fix' the meshes just tell me which ones r bad n why",
"semantic_intent_tags": ["privacy-local-enforcement", "phi-medical-scan-handling", "stl-binary-ascii-sniffing",
                         "mesh-manifold-validation", "divergence-theorem-volume", "negation-aware-intent-parsing"],
"skill_injection_chain": [
  {"step": 1, "skill_id": "privacy-gate-local",
   "trigger_condition": "Semantic PHI detection ('patient intraoral scans') plus an explicit egress ban ('NOTHING leaves this machine, no cloud anything'). This must run BEFORE task classification, because none of privacy.local's keywords ('private', 'sensitive', 'personal data', 'stays local') occur in the prompt. The gate pins task_class=privacy.local, so the chain is local only, every cloud seat is in `never`, escalation goes to the human rung, and in-process networking is disabled.",
   "context_payload_schema": obj({"task_class": enum("privacy.local"), "data_classes": arr(enum("phi-medical-imaging", "customer-ip")),
                                  "allowed_seats": arr(STR), "network": enum("deny"), "escalation_target": enum("user")})},
  {"step": 2, "skill_id": "stl-format-sniffer",
   "trigger_condition": "'the binary/ascii thing again'. Chosen over generic magic/MIME detection because STL has no magic number. Binary STLs from scanners and CAD often begin with the bytes 'solid', which is exactly what makes naive loaders choke. The only authoritative test is the size identity len == 84 + 50*n_triangles. A file that fails it and is not valid ASCII is reported as truncated.",
   "context_payload_schema": obj({"paths": arr(STR, minItems=1), "trust_header_text": {"const": False}})},
  {"step": 3, "skill_id": "mesh-manifold-validator",
   "trigger_condition": "'a few wont open ... broken' combined with the negated 'dont fix ... just tell me which ones r bad n why' gives a read-only diagnosis. Chosen over mesh-repair because the negation scope covers every mutating skill. Checks: weld vertices, boundary edges (holes), non-manifold edges, directed-edge winding conflicts, degenerate faces, shell count, and unit plausibility from the bbox (a metres export reads 0.06 mm).",
   "context_payload_schema": obj({"weld_tolerance_mm": NUM, "checks": arr(enum("boundary", "nonmanifold", "winding", "degenerate", "shells", "units")),
                                  "mode": enum("read-only")})},
  {"step": 4, "skill_id": "mesh-volume-integrator",
   "trigger_condition": "'need volume + rough support est per file'. Computes signed-tetrahedron volume via the divergence theorem, plus an overhang-based support heuristic. Volume is emitted ONLY for closed, consistent, unit-plausible meshes. For an open mesh it is undefined, and reporting it as a measurement would put a guess on a customer quote.",
   "context_payload_schema": obj({"overhang_angle_deg": NUM, "support_fill_ratio": NUM,
                                  "emit_volume_if": enum("closed&&consistent&&units_plausible")})},
  {"step": 5, "skill_id": "local-quote-intake-report",
   "trigger_condition": "'by EOD' plus a per-file answer. Writes one JSON report and a status table next to the batch, with inputs untouched. Chosen over the cloud quote-portal sync because of step 1's egress ban.",
   "context_payload_schema": obj({"out_path": STR, "rows": arr(obj({"file": STR, "format": enum("binary", "ascii", "corrupt"),
                                  "status": enum("OK", "CHECK", "BAD"), "volume_ml": {"type": ["number", "null"]},
                                  "support_est_ml": {"type": ["number", "null"]}, "issues": arr(STR)}, required=["file", "format", "status", "issues"]))})},
],
"routing_decision": {
  "target_tier": "local-7b", "complexity_score": 5.2, "token_budget_estimate": 12000,
  "routing_justification": "Cost does not set the tier here; policy does. PHI with an explicit egress ban means every cloud tier is forbidden, not merely wasteful. The live keyword router (executed) gets this dangerously wrong: no privacy keyword matches, and the NEGATED token 'fix' in \"dont 'fix' the meshes\" fires code.daily, which routes patient scans to sonnet, a cloud seat. That is the canonical failure a semantic router exists to prevent: negation scope flips intent, and substring routing cannot see it. A 7B local model is sufficient because the hard parts are deterministic and run as tools: struct parsing, vertex welding, edge-incidence counting, union-find shells, and the signed-volume integral. The model only sequences five tools and renders a status table. Every number it reports is gated by machine checks (closed and consistent and units plausible) rather than by model judgement. Hard cases (the metres-scaled file, the floating shell) escalate to the human rung, per the privacy.local rule 'escalate to Claude only if you clear it'. They never go up the cloud ladder."
},
"distractor_skills": [
  "mesh-auto-repair (hole-fill / make-manifold): top cosine hit for 'broken stls', 'wont open', 'fix'. Reject: the user negated it ('dont fix the meshes'). The router must resolve negation scope before scoring. Repairing a patient scan also changes both the clinical record and the billed volume.",
  "cloud-mesh-analysis-api / gemini-multimodal upload: matched on 'stl', 'volume', 'by EOD' (throughput). Reject: hard egress ban plus PHI. Network-capable skills are filtered out BEFORE ranking, so a high similarity score cannot bring them back.",
  "dicom-segmentation: 'dental', 'patient', 'intraoral scans' pull toward medical imaging. Reject: the inputs are already surface meshes (.stl), not volumetric DICOM, so segmentation has nothing to consume, and loading it widens PHI handling for no gain."
],
"_reply": """Audited offline (sockets disabled in-process; nothing uploaded). The fixtures stand in for the 14 real files:
- 4 OK: volumes reported. lower_arch_01 is a binary STL whose header starts with 'solid', which is exactly what trips loaders that sniff text. bite_reg_01 has 2 shells (a floating piece); confirm that's intended. Its 0.576 ml support is an estimate.
- 1 CHECK: lower_arch_03 is ~0.06 mm across, almost certainly exported in metres. It would be 75 ml at x1000, but I haven't rescaled it. Ask the lab.
- 3 BAD: lower_arch_02 is open (4 boundary edges), upper_arch_03 has flipped faces, lower_arch_04 is truncated (header says 684 bytes, file is 564; re-send).
No volume is given for BAD/CHECK files: on an open mesh it would be a guess. Meshes untouched, as asked. Report: _audit.json.""",
},
# ----------------------------------------------------------------------------- 3
{
"scenario_id": "b75e49cd-757d-4688-9821-b3f26a70fc22",
"_key": "s3",
"_title": "Add a local vision seat and re-route multimodal: a control-plane spec change",
"raw_user_prompt": "can u add a local vision model to agents.d so the os can look at failed print pics (layer shifts, delam, that kinda thing)? ollama has llava or qwen-vl or smth, not sure which one i pulled. and make the multimodal route try it before gemini, pics are of customer parts so id rather they stay local anyway. if gemma4 does images just use that",
"semantic_intent_tags": ["agents-d-seat-registration", "routing-policy-spec-change", "ollama-tag-verification",
                         "never-list-contradiction", "meta-task-vs-subject-routing", "customer-image-privacy-fallback"],
"skill_injection_chain": [
  {"step": 1, "skill_id": "control-plane-spec-boot",
   "trigger_condition": "The request edits the router itself ('make the multimodal route ...'). Chosen over plain code-edit skills because os/orchestration.md is a binding contract: a routing change has to land in the spec, not only in orchestrator.POLICY. The boot also runs a spec-code parity check, which here finds real drift. orchestrator.py claims to mirror a 'task-class table' and cites a 'routing policy table' and a '§Connections layer' section, and none of them exist in orchestration.md.",
   "context_payload_schema": obj({"spec_files": arr(STR), "code_mirrors": arr(STR), "checks": arr(enum("spec-code-parity", "agents-d-rules"))})},
  {"step": 2, "skill_id": "ollama-tag-verifier",
   "trigger_condition": "'not sure which one i pulled' + 'if gemma4 does images'. Chosen over a model-catalog web lookup because tags are confirmed on the host with `ollama list` and `ollama show <tag>` (capabilities must include vision) and are never assumed. This sandbox cannot see Khan's Ollama, so the skill emits a host-run handoff instead of a guess.",
   "context_payload_schema": obj({"commands": arr(STR), "require_capability": enum("vision"), "candidates": arr(STR),
                                  "run_on": enum("khan-host"), "result_slot": STR})},
  {"step": 3, "skill_id": "routing-policy-patch-composer",
   "trigger_condition": "'try it before gemini' is a chain-order change. Chosen over a JSON config editor because agents.d/README rule 1 says a new seat does NOT change routing; chains live in orchestrator.POLICY plus the spec. The composer also catches the trap behind 'just use gemma4': gemma4:e2b is already in multimodal.never, so prepending it makes the row contradict itself, and enforce_never raises 'THIS IS A POLICY BUG'. The `never` list must exclude exactly the configured vision tag.",
   "context_payload_schema": obj({"task_class": enum("multimodal"), "prepend_seat": {"type": ["string", "null"]},
                                  "never_adjustment": enum("remove-configured-vision-tag-only"), "anchors": arr(STR),
                                  "apply_to": enum("scratch-copy")})},
  {"step": 4, "skill_id": "scratch-copy-policy-verifier",
   "trigger_condition": "A change to a spec'd control plane is verified on throwaway copies, never on the live tree. The behaviour matrix covers: unpatched, patched with no tag, dedicated tag, reused gemma4 tag, the naive chain-only edit, and the ollama connection switched off ('off means off').",
   "context_payload_schema": obj({"repo_root": STR, "cases": arr(obj({"name": STR, "vision_tag": {"type": ["string", "null"]},
                                  "settings": {"type": ["object", "null"]}, "expect": STR})), "forbid_writes_to": enum("live-tree")})},
  {"step": 5, "skill_id": "decision-batcher",
   "trigger_condition": "Spec changes, privacy fallbacks and tag choice are Khan's verdicts (seat discipline, rule 6). They go out as one batch of decision-grade questions, each with a recommendation, alongside the ready patch.",
   "context_payload_schema": obj({"questions": arr(obj({"id": STR, "question": STR, "recommendation": STR, "blocking": BOOL})),
                                  "handoff_commands": arr(STR)})},
],
"routing_decision": {
  "target_tier": "mid-sonnet", "complexity_score": 6.1, "token_budget_estimate": 30000,
  "routing_justification": "The live keyword router (executed) resolves this to multimodal, chain gemini-pro -> sonnet, because 'image', 'multimodal' and 'vision' appear. It routes the META-task by its SUBJECT: the job is to edit the routing for multimodal, not to look at an image. It would also ship a control-plane change about customer-part photos to a cloud seat after the user said they'd rather the photos stay local. Local-7b fails because the change requires holding ~900 lines of orchestrator.py and the semantics that interact with it: import-time constants feeding POLICY, enforce_never refusing chain/never contradictions up front, fail-open settings, and connection_seat mapping any ':'-tagged model to the ollama switch. It also has to emit anchor-exact edits that refuse to half-apply. Frontier-opus is wasted: the two load-bearing choices (should customer-part photos ever fall back to Gemini, and should gemma4:e2b be cleared for images) belong to Khan, not to a model. Once he decides, the work is three anchored edits and a six-case test matrix, which is implementation-grade. Buying frontier reasoning for a decision the model may not make is the 'fallen into, not asked for' anti-pattern."
},
"distractor_skills": [
  "image-defect-classifier (layer shift / delamination detection): top cosine on 'failed print pics', 'layer shifts', 'delam'. Reject: the user wants the capability wired in, not a photo analysed, and no image is attached. Running it now would pick a vision seat before the tag is confirmed and before the privacy fallback is decided.",
  "gemini-multimodal (the keyword router's own pick): reject. It classifies a control-plane edit by its subject matter, and it moves the work to a cloud seat against a stated stay-local preference for this data.",
  "model-catalog-web-lookup ('which ollama models support vision'): plausible for 'llava or qwen-vl or smth'. Reject as the source of truth: tags are confirmed with `ollama list` / `ollama show` on the host, never assumed. A catalog says what exists, not what Khan pulled."
],
"_reply": """Ready to apply, not applied. This changes os/orchestration.md (a binding spec), so it waits for your OK.

Run on your machine first (I can't see your Ollama):
  ollama list
  ollama show <tag>      # Capabilities must list: vision

Decisions (my recommendation first):
1. Which tag? Rec: a dedicated vision model, so multimodal.never keeps banning both text-only local tags. If you pick gemma4:e2b, the patch removes ONLY that tag from multimodal.never. A naive 'just prepend it' edit makes the row contradict itself and run() refuses it (verified).
2. Customer-part photos: if the local seat fails, may they fall back to gemini-pro? Rec: no. Stop at you, via a privacy-tagged image route. Today privacy.local has no vision-capable seat at all, so that would be a second spec row.
3. While I was in there: orchestrator.py cites a 'task-class table', a 'routing policy table' and a '§Connections layer' in orchestration.md, and none of them exist. Want me to write the table into the spec in the same change?

Verified on throwaway copies: 6/6 behaviour cases pass (no tag = identical to today; ollama switched off drops the vision seat). Unconfirmed: that `ollama run` picks up image paths given in the prompt, and that paths with spaces (D:\\COMBINATION of BOTH\\...) survive. Plan: stage photos to a space-free temp path and confirm with one test image.""",
},
# ----------------------------------------------------------------------------- 4
{
"scenario_id": "06a0b2e3-f23a-4699-8653-46d3d1d264ff",
"_key": "s4",
"_title": "Legacy .cfg printer profiles -> printer-profile/1 JSON, quarantine instead of guess",
"raw_user_prompt": "need the old chitubox printer profiles (profiles/legacy/*.cfg, ~40 of em) converted to our printer-profile json schema in src/calibration/profiles. some got saved from notepad so encoding might be funky and i swear one of them is actually a .ctb someone renamed. bottom exposure is ms in some, s in others. anything u cant map cleanly -> needs-review list, dont guess",
"semantic_intent_tags": ["legacy-ini-profile-migration", "text-encoding-detection", "exposure-unit-disambiguation",
                         "binary-masquerade-detection", "needs-review-quarantine", "non-destructive-write"],
"skill_injection_chain": [
  {"step": 1, "skill_id": "encoding-sniffer",
   "trigger_condition": "'saved from notepad so encoding might be funky'. Chosen over a UTF-8 reader because Notepad output on this fleet means UTF-16 LE with a BOM and CRLF, or BOM-less UTF-16 (detected by NUL-byte parity), or cp1252 bytes such as 'µ' that are invalid UTF-8. Each fallback is recorded per file, so a lossy decode is visible in review.",
   "context_payload_schema": obj({"paths": arr(STR), "fallback_chain": arr(enum("utf-8-sig", "utf-16", "utf-16-le", "utf-8", "cp1252")),
                                  "binary_ctrl_ratio": NUM})},
  {"step": 2, "skill_id": "binary-masquerade-detector",
   "trigger_condition": "'one of them is actually a .ctb someone renamed'. Chosen over a ctb-slice-decoder because the user wants the file flagged, not converted, and a slice file holds layer images, not machine parameters. The skill reports the magic bytes and quarantines the file to needs-review.",
   "context_payload_schema": obj({"path": STR, "head_bytes": INT, "action": enum("quarantine-to-needs-review")})},
  {"step": 3, "skill_id": "ini-kv-synonym-mapper",
   "trigger_condition": "'converted to our printer-profile json schema'. Maps heterogeneous legacy keys (machineX/displayWidth, normalExposureTime_ms, ...) through a synonym table. A key repeated with DIFFERENT values is a conflict, never last-wins. Unknown keys are kept under legacy_unmapped, so nothing is dropped silently.",
   "context_payload_schema": obj({"synonyms": {"type": "object", "additionalProperties": STR},
                                  "duplicate_policy": enum("conflict-if-values-differ"),
                                  "unmapped_policy": enum("preserve-under-legacy_unmapped")})},
  {"step": 4, "skill_id": "unit-band-resolver",
   "trigger_condition": "'bottom exposure is ms in some, s in others' + 'dont guess'. Order of precedence: an explicit unit in the key or value, then a physical plausibility band (bottom exposure <=120 is s, >=200 is ms). A value that falls between the bands goes to review. A wrong unit guess here is a silent 1000x exposure error inside a valid-looking number.",
   "context_payload_schema": obj({"field": enum("exposure", "bottom_exposure", "layer_height"), "key": STR, "value": STR,
                                  "bands": obj({"exposure": arr(NUM, minItems=2, maxItems=2), "bottom_exposure": arr(NUM, minItems=2, maxItems=2)})})},
  {"step": 5, "skill_id": "schema-validated-nonclobber-writer",
   "trigger_condition": "'in src/calibration/profiles' is a messy working tree: shop-a-6k.json already exists, hand-tuned. Chosen over a plain file writer because an existing file that differs is never overwritten. It goes to needs-review with the proposed profile attached, so nothing on the tree is lost.",
   "context_payload_schema": obj({"out_dir": STR, "schema": enum("printer-profile/1"), "on_existing_differs": enum("needs-review"),
                                  "required": arr(STR)})},
],
"routing_decision": {
  "target_tier": "fast-cloud-haiku", "complexity_score": 3.6, "token_budget_estimate": 9000,
  "routing_justification": "The live keyword router (executed) picks ops.format via the substring 'rename' inside 'renamed', so the chain starts at qwen3.5:0.8b. That is the right neighbourhood for the wrong reason, and the first rung would fail. The work is not mechanical reformatting; it is parser code generation with exactness requirements: BOM-less UTF-16 detection, plausibility bands where one wrong boundary is a silent 1000x unit error, and conflict-not-last-wins dedup. Sub-2B local models write parsers that look plausible and fail quietly, so a local first pass costs a round trip and buys a hidden defect. Haiku is enough because the user pre-made every judgement call ('anything u cant map cleanly -> needs-review list, dont guess'). The model never decides anything: the schema is fixed, every output is machine-checked (required fields, types, unit bands), and ambiguity has a defined sink. Mid-sonnet is wasted: no decision to make, about 200 lines, and the result lands as uncommitted files in a git working tree, where the diff review is the human gate."
},
"distractor_skills": [
  "ctb-slice-decoder: 'ctb' is a strong lexical hit. Reject: the user wants the renamed .ctb flagged, not decoded. A .ctb holds sliced layer images rather than a printer profile, so decoding turns a quarantine into an unrequested conversion.",
  "chitubox-profile-exporter / vendor-app automation: matched on 'chitubox printer profiles'. Reject: the direction is legacy files to OUR schema, offline. A vendor exporter goes the other way and needs the vendor app installed and driven.",
  "ops.format on the local ladder (the keyword router's pick, from 'renamed'): reject as the entry rung. This is code generation with silent-failure modes, not frontmatter-style hygiene, so the 0.8B first pass is a guaranteed escalation."
],
"_reply": """Converted 2, sent 4 to needs-review, guessed 0 (fixture run; the same code handles your ~40):
- lab_mini_4k: Notepad UTF-16 + CRLF, decoded fine. bench_m3: cp1252 ('50µm'), decoded via fallback; that's noted in its source block.
- needs-review: halo_8k has normalExposureTime twice (2.2 vs 2.8), and I didn't pick one. mystery.cfg is binary (magic 8600fd12), almost certainly the renamed .ctb. old_shop_printer's bottomExposureTime=150 has no unit and sits between plausible-seconds and plausible-ms. shop-a-6k.json already exists with your hand-tuned 2.1 s, so I didn't overwrite it; the proposed version is in needs-review.json.
Everything is uncommitted in src/calibration/profiles. Review the diff before committing.""",
},
# ----------------------------------------------------------------------------- 5
{
"scenario_id": "e67cc647-6739-47ef-82b6-4b53fe4c0ef2",
"_key": "s5",
"_title": "Multi-printer calibration/quote engine: plan, de-risking spike, stop for approval",
"raw_user_prompt": "we're getting a 2nd + 3rd printer (one 12k mono, one bigger 8k) so the calib engine has to stop assuming one printer. quote should auto pick the cheapest printer that can actually hold the tolerance the customer asked for (xy pixel pitch matters, and the 8k has a bad corner on the uniformity map). eventually FDM too so dont paint us into a corner. plan first, ill ok it before u build",
"semantic_intent_tags": ["multi-machine-quote-selection", "constrained-cost-optimization", "lcd-pixel-pitch-tolerance-model",
                         "uniformity-map-exposure-compensation", "process-extensible-architecture", "plan-before-build-gate"],
"skill_injection_chain": [
  {"step": 1, "skill_id": "plan-confirm-build-gate",
   "trigger_condition": "'plan first, ill ok it before u build' plus more than 3 files of new architecture (protocol rule 6). Chosen over a code-scaffolder because the explicit gate makes PLAN.md the deliverable. src/ writes are forbidden this turn, and spikes run in scratch only. The plan carries the target layout, build sequence, gotchas, definition of done and batched decisions.",
   "context_payload_schema": obj({"deliverable": enum("PLAN.md"), "write_scope": enum("scratch-only"),
                                  "requires_confirmation_from": enum("Khan"),
                                  "sections": arr(enum("decisions", "layout", "sequence", "gotchas", "definition-of-done"))})},
  {"step": 2, "skill_id": "msla-tolerance-physics-model",
   "trigger_condition": "'xy pixel pitch matters' + 'bad corner on the uniformity map'. Chosen over a generic GD&T tolerance-stackup calculator because the MSLA XY error budget is specific: quantization on the COARSE pixel axis (10.3\" 12K panels are 19x24 um, not square), then anti-aliasing, then resin bleed, then lateral over-cure. Mono-LCD exposure is per layer, so compensating a weak cell over-cures everything else, and lateral growth scales roughly with ln(dose).",
   "context_payload_schema": obj({"machine": obj({"resolution_px": arr(INT, minItems=2, maxItems=2), "display_mm": arr(NUM, minItems=2, maxItems=2),
                                  "anti_aliasing": BOOL, "uniformity": obj({"cols": INT, "rows": INT, "cells": arr(arr(NUM))})}),
                                  "resin": obj({"bleed_um": NUM, "lateral_um_per_ln_dose": NUM}), "u_ok": NUM})},
  {"step": 3, "skill_id": "plate-placement-search",
   "trigger_condition": "The bad corner makes printer cost depend on WHERE the part sits. Chosen over bin-packing nesting, which maximizes parts per plate; this search maximizes the minimum irradiance under one footprint, with 90° rotation. A part that cannot avoid the corner pays the exposure x1/u_min penalty in both tolerance and time.",
   "context_payload_schema": obj({"footprint_mm": arr(NUM, minItems=2, maxItems=2), "plate_mm": arr(NUM, minItems=2, maxItems=2),
                                  "uniformity": {"type": "object"}, "step_mm": NUM, "allow_rotation": BOOL})},
  {"step": 4, "skill_id": "explainable-constrained-selector",
   "trigger_condition": "'auto pick the cheapest printer that can actually hold the tolerance'. The objective is min cost subject to feasibility, and the selector is process-agnostic. Chosen over a cost-only optimizer because every rejection keeps its reason, and 'no machine holds this' is a first-class result that carries the nearest achievable tolerance. Picking the closest machine silently would be a customer-facing lie.",
   "context_payload_schema": obj({"machines": arr({"type": "object"}, minItems=1),
                                  "part": obj({"footprint_mm": arr(NUM), "height_mm": NUM, "tol_xy_um": NUM, "tol_z_um": NUM, "min_feature_um": NUM}),
                                  "tie_break": enum("achievable-tolerance", "queue")})},
  {"step": 5, "skill_id": "extensibility-seam-verifier",
   "trigger_condition": "'eventually FDM too so dont paint us into a corner'. Verifies the seam at the type level instead of building FDM. Widening the Process union without registering a model must fail compilation (TS2741), so the future addition is additive and impossible to forget.",
   "context_payload_schema": obj({"union": STR, "registry": STR, "probe_variant": STR, "expect_compiler_error": STR})},
],
"routing_decision": {
  "target_tier": "frontier-opus", "complexity_score": 8.7, "token_budget_estimate": 95000,
  "routing_justification": "The live keyword router (executed) resolves this to code.daily via 'build' in 'ill ok it before u build'. It reads the approval gate as the task and would start scaffolding src/ before a plan exists. This is load-bearing design: the machine union, the process registry and the calibration-input boundary chosen now will sit under every future quote, printer purchase and the FDM extension, and errors surface as silent customer-facing mispricing. The design needs coupled reasoning across optics (non-square 19x24 um pixels on 10.3\" 12K panels, anti-aliasing), photopolymer dose physics (global exposure compensation over-cures the whole plate), placement geometry, constrained optimization with explainable infeasibility, and type-level extensibility. It also has to surface failure modes nobody asked about: the 12K misses ±25 um without AA, and a ±40 um large housing has NO feasible printer, which the engine must say. Mid-sonnet can implement every module once the design is fixed, so build steps 2-6 route DOWN to sonnet after approval; only the design turn warrants frontier. Policy note: frontier seats are never auto-driven (FRONTIER_SEATS guard). The router emits this as a recommendation that Khan must name explicitly. If he declines, sonnet produces the plan, and it is marked lower-confidence on the physics model."
},
"distractor_skills": [
  "fdm-slicer-integration: matched on 'eventually FDM too'. Reject: 'eventually' scopes FDM as a future extension point. The right response is a verified type-level seam with zero FDM code; building it now is speculative scope on a plan-only turn.",
  "printer-purchase-advisor / hardware web research: matched on 'getting a 2nd + 3rd printer (one 12k mono, one bigger 8k)'. Reject: the purchase is decided and the task is software that uses those printers. Comparing 12K vs 8K on the web spends research budget on a closed decision.",
  "code-scaffolder (the keyword router's code.daily pick, from 'build'): reject. 'ill ok it before u build' is a gate, not the task. Generating src/ files now breaks the plan-first contract the user set in the same sentence."
],
"_reply": """Plan's ready for your OK (PLAN.md); src/ is untouched. A scratch spike de-risked the core: 5/5 selection cases pass and tsc --strict is clean.

Two things the spike surfaced that you should know before approving:
- The 10.3" 12K has non-square 19x24 um pixels. Without anti-aliasing it can't hold ±25 um either (27 um achievable). With AA it can (21 um).
- A 250x140 mm part can't avoid the 8K's bad corner. Compensating costs x1.28 exposure, and XY grows to ±44 um. At ±40 requested, no printer can do it, and the engine says so and offers ±45 um, rather than quietly picking the 8K.

FDM: the Process registry fails to compile until an FDM model exists (verified, TS2741). Additive later, impossible to forget.

Four decisions, batched in PLAN.md: what tolerance means on the form, whether uniformity maps exist yet (if not, I refuse to quote a printer without one), whether the customer sees the machine, and the tie-break. Once you OK it, build steps 2-6 drop to Sonnet.""",
},
]
