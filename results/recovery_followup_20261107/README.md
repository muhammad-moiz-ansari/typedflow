# Dev recovery follow-up evidence

**Later update:** [the completed GPU pilot](COMPLETED_PILOT.md) supersedes the
earlier partial-only generation status below. Its fresh valid directory has
21 observations, 9 correct, zero provider errors and identical offline replay.

See `../../docs/RECOVERY_FOLLOWUP_20261107.md` for the chronological trial inventory,
unchanged limits and negative results. These observations are separate from the
previous complete dev batch and from held-out experiments.

`compact-context` is the final controlled source. Its five cases replay in
`compact-context-replay` with the same outcomes, versions and logical usage.
Three acceptance checks pass (retry, fallback, budget zero); both drift checks
fail. A valid proposal never reaches the scripted approval callback.

The 3,000-output generation trials are partial: three earlier rows and two
final-source rows. The RAM guard killed their child process trees at 0.85 and
1.99 GiB available RAM, respectively. Since termination bypassed the runner's
finally block, no completed manifest exists for those live directories. All
completed JSONL rows and SQLite caches are retained. Do not concatenate the
different revisions or treat replay rows as independent observations.

Final-source partial generation and replay: zero contract errors, two explicit
dirty-development-source warnings each. The final full offline suite passed
618 tests with no skips. No new held-out observations are included.

Reproduce from this source revision, using fresh output paths:

```powershell
python tools/live_dev_acceptance.py --models results/recovery_followup_20261107/repair-512-dev.json --offline --source results/recovery_followup_20261107/compact-context --cache results/recovery_followup_20261107/compact-context.sqlite --out-dir tmp/recheck-followup-repair
python tools/replay_dev_records.py --source results/recovery_followup_20261107/generation-3000-final --cache results/recovery_followup_20261107/generation-3000-final.sqlite --out-dir tmp/recheck-followup-generation
python -m typedflow.eval.audit tmp/recheck-followup-generation/runs.jsonl
```

Profiles are explicit dev diagnostics, not modifications to `configs/models.yaml`.
All live attempts used `gpu_guard.py --start-max 58 --kill-at 86 --min-free-gib 2`.
Large model files remain on D:. `raw-snapshots.zip` preserves physical JSON bytes
and final source bytes across Git newline conversion; its manifest lists SHA-256.
