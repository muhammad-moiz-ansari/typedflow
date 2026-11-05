# Pre-freeze model and comparison amendments

Decision date: 2026-11-03. Approved by Raahim before the Phase 2 freeze.
These amendments supersede the original model allocation and add a diagnostic
comparison; historical Phase 1 results and original hypotheses remain unchanged.

## Local-only models

- Primary `qwen35`: Qwen3.5 4B Q4_K_M.
- Secondary `qwen3`: Qwen3 8B Q4_K_M.
- Exact installed digests and Ollama version are in `configs/models.yaml`.
- Every `deepseek` slot in the original experiment grid maps to `qwen35`; every
  `qwen` slot maps to `qwen3`. H1/H2/H3 use the new primary model.
- No paid API calls by default. Report zero API charges separately from unmeasured
  electricity/hardware cost. Do not represent local inference as costless compute.
- Concurrency is one; finish and unload one model before loading the other.
- The YAML file uses JSON-compatible syntax so it can be read without PyYAML.
- Moiz's provider adapter must honor thinking/output/context settings and record
  actual usage. The configuration is not a claim that an adapter is implemented.
- Use stable repetition seeds `4015 + rep`, not Python's process-randomized hash.
- The initial 8B context is 4096 for memory safety; check Phase 2 dev prompt sizes
  before freeze. Never silently truncate prompts. If it cannot fit required prompts,
  change the setting on dev, verify GPU memory, update the profile, then freeze it.

## Gap 1 matched-attempt diagnostic control

Retain E0 versus G1-A as the originally planned bundled intervention. Add two
diagnostic conditions, G1-U2 (unguided) and G1-V2 (validator feedback), to the
0%-fault `g1` experiment for both models and all three repetitions.

1. Generate and cache one identical first graph for each `(task, model, rep)`.
2. Both arms always get exactly one second generation attempt with the same model,
   decoding settings, and output cap. No additional format-repair calls are allowed
   in these two diagnostic arms; unparseable output is a failed candidate.
3. Both receive the same original task, tool schemas, and first output. G1-U2 is
   asked to review and regenerate without validator messages. G1-V2 additionally
   receives at most 15 deterministic validator errors/hints, or an explicit report
   that no errors were found. Neither sees expected answers or a reference solver.
4. Both select the first fully contract-valid candidate in attempt order. If neither
   is valid, record `invalid_plan`; never select a candidate using the oracle.
5. Compare executable-workflow rate and oracle success for G1-V2 versus G1-U2.
   Log actual input/output tokens because equal calls do not imply equal token use.
   Retain the same task-paired statistical treatment as the original grid.

These conditions require coordination with Basit's generator and Moiz's LLM/cache
interfaces. Do not silently alter the existing Generator or claim the control runs
exist before the evaluation harness implements them. Recalculate grid counts after
adding these two conditions; the original five-condition g1 count is not final.
