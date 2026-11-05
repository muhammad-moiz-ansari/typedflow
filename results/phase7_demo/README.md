# Phase 7 offline drift recovery evidence

`approved.json` and `rejected.json` were produced by the actual pinned Sherpa
engine with a **scripted model stub and synthetic usage**, not live inference.
Approval/rejection was supplied by scripted callbacks, not by a person.

The real SHA-256 schedule uses task `crm_order_count_01`, seed 4015, rate .25,
repetition 28. The demo selected this repetition explicitly to show persistent
`list_orders` schema drift, with no other first-call faults. This is a selected
demo, not a benchmark sample. Both records keep full trace/failure/proposal/
prompt/cost evidence. The model input never contains the fixture reference answer.

- Approved: static/live validation and native compilation pass, the callback
  approves the downstream reference patch, version 1 is installed and execution
  returns `{"count": 4}`. The original version 0 remains recorded.
- Rejected: the validated candidate and rejected decision remain visible;
  version 0 remains active, no later tool executes, and the run abstains with
  `approval_rejected` and null final output.

`manifest.json` records the exact schedule, base Git SHA, current package source
hash, actual imported Sherpa source hash and both run IDs. `task.json` contains
the safe task interface and task ID, without solution fields. The source hash
includes the uncommitted implementation, so the base Git SHA alone is insufficient
to describe the source that produced this evidence.

Replay the recording without importing a runtime or calling any model:

```powershell
tmp/python313/python.exe -m typedflow.cli inspect results/phase7_demo/approved.json --show
tmp/python313/python.exe -m typedflow.cli inspect results/phase7_demo/rejected.json --show
```

Re-execute the actual drift recovery offline into fresh paths, or launch the
optional inspector, using `docs/SUPERVISED_DEMO.md`. The desktop inspector was
visually checked against the approved recording, and actual Streamlit headless
tests verified run selection and missing/malformed/partial data. Live model
generation/repair, real usage/latency and browser file-upload interaction remain
pending. No full experiments were run.
