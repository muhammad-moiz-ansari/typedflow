# Remaining-work Phase 2: bounded acceptance and team review

Prepared 7 November 2026 on `dev-moiz`, baseline `4e5fa85` (Phase 1 already
committed before this session). This is preparation and offline verification,
**not live repair acceptance, a policy amendment or a freeze approval**.
Models are not available on this machine. Phase 3 UI/setup work is not started.

## Acceptance tool changes

The existing `tools/live_dev_acceptance.py` retains its bounded five cases:
retry, fallback, drift-approved, drift-rejected and budget-zero. It uses one
validated manual CRM dev workflow and documented isolated hash schedules. This
is selected dev acceptance, not an experimental sample or generated-plan result.

- Live mode now requires explicit `--allow-live`; it cannot be combined with
  `--offline`. Offline mode requires an existing cache rather than creating one
  for a mistyped path. Output directories must be fresh.
- Before executing source replay, validate all five source cases: evidence kind,
  task ID/input values, initial plan, full profile, budget and fault configuration.
  New records also include dev split and full task hash; legacy sources lack that
  hash, so their identity checks are necessarily limited to the recorded fields.
- Source replay requires a matching recorded purpose/repetition/message hash
  for **every** model call, even if an unrelated cache entry could answer it.
  Both unrecorded requests and unconsumed observations fail explicitly. A replan
  cache hit alone is not evidence of a recorded replan request.
- Verify retained state/belief/store, terminal/reason/output, decisions, versions,
  faults/recoverability, validity and tool counts, plus original logical usage.
  Timing/cache flags may differ. Fresh-inference tokens must be zero.
- Records label whether source replay was verified and link the source hash.
  Replaying an unsuccessful patch preserves unsuccessful acceptance. Approved
  acceptance requires approved installed patch + oracle success; rejected
  acceptance requires an actual negative approval and `approval_rejected`.

The tool finishing with exit code 0 means the bounded set was recorded, not that
every acceptance gate passed. Inspect `summary.json` / `acceptance_pass`; failed
model outcomes are intentionally retained rather than hidden by a successful CLI.

Existing real-Sherpa tests already exercise validated patch installation,
fallback/replan gates, invalid/uncompiled candidates never prompting, refusal,
EOF/callback errors, budget exhaustion and retained state. Those checks remain
part of the focused run; they are not replaced by synthetic model-quality claims.

## Verified offline evidence

The original five final-source cases in
`results/recovery_followup_20261107/compact-context/` replay from a **copied**
cache with provider access forbidden. Retry, fallback and zero-budget safety
pass; both drift acceptance cases remain failures with no valid proposal reaching
approval. State, versions, decisions and logical usage match. This source uses
the separate 512-output diagnostic profile; replaying it does not promote that
profile into canonical use.

New tests also prove that an absent replan observation is refused even when a
base cache could answer it, and a scripted matching replan frame preserves
original usage. **There is no successful live replan source added by this work.**
Live replan and valid live patch/supervised choices remain open L6/L8 evidence.

Reproduction (no model, no credentials; choose fresh scratch destinations):

```powershell
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
tmp/python313/python.exe -m pytest -q tests/test_recovery_acceptance_tool.py tests/test_supervised_runtime.py tests/test_write_safety_audit.py tests/test_recovery_refusal.py --basetemp tmp/nov7-phase2-review-tests
```

The acceptance integration test copies the existing cache, creates an explicitly
source-derived profile only in scratch and invokes the real tool across all five
cases. It leaves originals intact. Test outputs include each JSON record and
`summary.json`. Saved derived replay records for this session are under
`results/recovery_acceptance_preparation_20261107/`; do not count them as new
inference or independent samples.

Recorded verification: **45 focused tests passed; 628 full-regression tests
passed, 1 optional Streamlit module skipped** because the UI extra is absent in
this supported Python 3.13 environment. Tests ran outside the Windows asyncio
sandbox restriction. Full command: `tmp/python313/python.exe -m pytest -q
--basetemp tmp/nov7-phase2-regression` with the environment flags above.

## Team review table — no alternatives selected here

| Item | Current behavior/proposal | Alternative would require | Evidence needed before closure |
| --- | --- | --- | --- |
| F1 unsupported drift | Explicit rejection/invalid observation, no resampling | Predeclare eligible targets in versioned fault distribution/config; update schedule/denominator tests and regenerate dev evidence | Recorded decision, invalid-observation handling and cross-system tests |
| F2 schedule | sha256-json-v1, seed 4015, compact UTF-8 tuple, per-tool index; first persistent fault wins | Change injector/encoding/version and all dependent pairing tests/identities if any rule changes | Shared test vectors and explicit sign-off |
| F3 zero model-call cap | Deterministic retry/fallback allowed, no model repair/replan | Gate deterministic recovery too if zero means all recovery disabled; update session logic, condition policy identity and tests | Chosen interpretation with budget-zero and fixed-recovery evidence |
| F4 TF cap 10 vs E3 | TF 10/20/4000 is separate from E3 10/60/40000; reuse only equivalent cap 2 | Unifying budgets changes configs/condition identities and comparison design; never relabel old rows | Approved grid: 720 additional G3 rows under current equivalent-cap-2 reuse, or 900 fresh |
| F5 fault rates | G2 0/.10/.25/.50; G2X 0/.25 | Explicit reduced grid/config/count/report change before freeze | Approved rates and expected counts; pilots alone do not approve cuts |
| Secondary context | Canonical Qwen3 8B remains 4096; separate 8192 trial is evidence, not promotion | Version canonical profile/identity if context is approved to change; rerun prompt fit, VRAM/RAM/thermal and quality checks | Team context decision, reproducible profile and live dev evidence |
| S2 write policy | Trust actual create_ticket/escalate_ticket/book_meeting functions only; identical-argument retry; refuse unsafe rewinds and post-write replan | New trusted function requires tool-level idempotency/side-effect audit and tests; changed writes/replan need explicit domain semantics/ledger handling | Audited effects, duplicate-write/refusal tests and explicit decision if expanded |

No model output cap, estimator, validator, task split, research threshold, budget,
fault implementation or write trust was changed. Model quality remains inadequate
in the saved negative cases; another prompt/context/output change needs a separate
reviewed dev amendment. F6 remains blocked on decisions and adequate live evidence.

### Actual write requirements

The integrated catalog's only write tools are `create_ticket`, `escalate_ticket`
and `book_meeting`. Product has no domain-specific writers; shared CRM writers
still need normal capability checks if a product workflow can use them. Current
audited same-argument retry supports ticket/escalation/booking idempotency without
duplicate side effects. Changed arguments, removed completed writes, unknown
writers and replanning after a write remain refused. Existing scheduling/runtime
tests pin these conservative outcomes. No broader trust is justified by this
acceptance exercise. The controlled order-count plan itself is read-only and
does not establish all-domain live write recovery quality.

## Exact future model-host command — NOT executed here

Prerequisites: separate explicit authorization for **one five-case invocation**;
supported Python 3.12/3.13 with pinned Sherpa and this revision; Windows model
host with `nvidia-smi`, readable RAM counters, the pinned Ollama version/digest;
existing canonical `configs/models.yaml`; fresh output and dedicated cache paths;
review of negative evidence and the gates above. Do not install/download models
as a side effect. If models or memory/thermal prerequisites are unavailable, stop.

From repository root, using the supported environment's `python`:

```powershell
python tools/gpu_guard.py --start-max 58 --kill-at 86 --min-free-gib 2 --cool-to 64 -- python tools/live_dev_acceptance.py --allow-live --models configs/models.yaml --model qwen35 --cache results/recovery_host_review_v1.sqlite --out-dir results/recovery_host_review_v1
```

This uses canonical primary context 8192/output cap 1500, not the 512/3000
diagnostics. Existing tool pre-request cooling to 70 C and RAM minimum 2 GiB
remain in addition to the outer guard's launch/stop thresholds. The five cases
are fixed; each has at most two recovery model calls within 4000 tokens and
20 tool attempts (budget-zero has no model call). Approval choices are scripted
user choices, not a person approving a patch. Record every failure and stop at
this bounded set; do not automatically repeat/tune until a patch succeeds.

After that invocation, exact source replay uses the same config/profile and
cache, with a fresh output path and **no** `--allow-live`:

```powershell
python tools/live_dev_acceptance.py --offline --source results/recovery_host_review_v1 --models configs/models.yaml --model qwen35 --cache results/recovery_host_review_v1.sqlite --out-dir results/recovery_host_review_replay_v1
```

A secondary-model invocation requires its own authorization, fresh paths and
`--model qwen3`; canonical context remains 4096 until a recorded amendment.
Neither command should silently promote a diagnostic profile. If the reviewed
model fails to produce a valid patch, preserve that result and keep L6/L8 open.
Replan live evidence needs a matching source request; the current bounded five
cases do not guarantee a replan response. No absent observation is fabricated.
