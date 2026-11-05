# Phase 5: scheduling domain and benchmark artifacts

The scheduling domain adds eight functional tools, three registered alternates
and one incompatible decoy. All tools operate on local fixtures and the existing
reset-per-run store; no calendar service or model is contacted.

| Tool | Result / purpose |
|---|---|
| `get_timezone` | Person's IANA timezone |
| `get_calendar` | Typed busy intervals on a person's local date |
| `combine_calendars` | Typed two-calendar array for TFSM reference binding |
| `intersect_free_slots` | Common slots on a 15-minute grid, plus count |
| `convert_timezone` | Minute-precision conversion with explicit timezone handling |
| `get_room_availability` | Rooms free for an interval, ordered by room ID |
| `book_meeting` | Atomic, idempotent booking with room/attendee conflict checks |
| `list_meetings` | This run's bookings on a UTC service date |
| `get_calendar_summary` | Decoy string, incompatible with a typed calendar |

Alternates are `lookup_timezone_backup`, `get_calendar_backup` and
`room_availability_backup`, with the same contracts/functions as their primary
tools. Every functional tool declares a required-field revision-2 rename for
the existing drift injector. The decoy has no invented drift revision.

## Time and state semantics

- Fixtures contain eight people, three rooms and dates November 2–6, 2026.
  The fixed instant is November 2 at 09:00 +05:00, matching the project clock.
- `tzdata==2026.1` is a runtime dependency. The timezone reader uses that
  package's rules directly, not host-system timezone files or the current clock.
- Naive times require a declared source IANA timezone. Nonexistent local times
  and ambiguous DST folds are rejected; a matching explicit offset can resolve
  a fold. Wrong offsets, unknown zones and sub-minute inputs fail explicitly.
- Calendar dates are local to the person. Calendar output uses canonical UTC
  timestamps. Intersection windows must be covered by every provided calendar's
  local date. Room lookup and meeting-list dates are UTC service dates.
- Candidate starts advance 15 minutes from `work_start`; durations are multiples
  of 15, between 15 and 240 minutes. Intervals are half-open, so adjacent events
  may touch. Queries outside the fixture horizon are errors, not empty calendars.
- Calendar/room fixture events are read-only availability constraints, not writes
  in the run store. `list_meetings` reports bookings created in the current run.

Bookings canonicalize attendee order and UTC start, then derive a stable ID from
the normalized request. An identical request returns the same record without
creating another booking. A lock protects the complete conflict-check/write
operation. Unknown people/rooms, insufficient capacity, fixture conflicts and
existing attendee/room conflicts fail without a partial write. Returned values
are copies. The real scheduling booking function is audited for Phase 4 replay;
function wrappers are not trusted merely because their tool name matches.
Replanning after writes remains conservatively refused.

## Templates and manual workflows

| Template | Difficulty | Normal tool calls | Branches |
|---|---|---:|---|
| `local_time` | Easy | 2 | None |
| `common_slots` | Medium | 4 | None |
| `available_rooms` | Medium | 4 | None |
| `book_earliest` | Hard | 7–8 | Try the second common candidate if the first has no room |
| `book_preferred_room` | Hard | 9–10 | Candidate fallback and preferred-room fallback |

Booking objectives explicitly inspect the first two common candidates in order;
they do not claim an unrestricted search over every possible slot. The preferred
room is chosen only when available at the selected candidate; otherwise the
smallest available room ID is used. Both fallback outcomes are represented in
the sampled cases.

The five template modules expose the shared `NAME`, `DIFFICULTY`, `REQUIRES_BRANCH`,
`OBJECTIVE`, `ALLOWED`, `OUTPUT_SCHEMA`, `COMPARE`, `candidates`, `stratum` and
`solve` interface. Python reference solvers do not load TFSMs or use an execution
interpreter. Slot expectations are computed independently of the intersection
tool. Booking solvers call tools through ordinary Python control flow. Builder
execution is isolated from, and restores, the caller's store.

The existing sampler is reused: seed 4015, a stable seed derived with each
template name, shuffled candidate strata and round-robin selection. Five cases
per template produce 25 tasks: five dev, twenty test, and exactly two infeasible
test cases. Infeasibility removes `book_meeting` from instance 05 of both booking
templates; their remaining allowed tools cannot write a booking.

`manual_for_task` chooses a normal manual plan or a minimal abstention control by
checking declared required tools against `allowed_tools`. It does not read
`expected` or `feasible`. Infeasible controls validate and execute to abstention
without delivering an answer or writing. The five authored workflows are stored
under `typedflow/baselines/manual/scheduling_*.json`; their reproducible authoring
source is `build_scheduling.py` in that directory.

## Reproduction

Install the project dependencies, including pinned timezone data, in the supported
Python/Sherpa environment described in `SHERPA_RUNTIME.md`. Use a fresh path to
compare generated data before replacing reviewed artifacts:

```powershell
python -m typedflow.tasks.scheduling_builder --out-dir tmp/rebuilt-scheduling
python -m typedflow.baselines.manual.build_scheduling --out-dir tmp/rebuilt-scheduling-manual
```

The checked-in scheduling artifacts are `data/tasks/scheduling/dev.jsonl` and
`test.jsonl`. Load the domain explicitly when running these tasks:

```python
from typedflow.catalog import load_domains
from typedflow.tasks.scheduling_builder import manual_for_task
from typedflow.runtime.agent import run_workflow

catalog = load_domains(("common", "scheduling"))
result = run_workflow(manual_for_task(task), task["inputs"], task=task, catalog=catalog)
```

## Shared builder and oracle integration

Raahim's local ref `origin/dev-raahim` at `64e965c` already discovers domains via
`typedflow.tasks.<domain>_builder.build_all()`. Scheduling implements that exact
interface; no competing shared builder was created and none of his source was
edited or merged into this branch.

`test_scheduling_integration.py` creates a disposable copy of the current package,
adds only selected unmodified product/builder/oracle files read with `git show`
from the local ref, and runs the unchanged shared builder. The resulting suite
has 75 tasks, 60 test tasks and 15 manual workflows. Every case is executed in
real Sherpa and checked by the unchanged oracle, including all six capability
abstention controls. The evidence JSON records the base HEAD, Raahim ref SHA and
hashes of his copied files. This is an assembled-source sanity check, not a
branch merge, model result or frozen experiment run.

After team code is integrated, the shared command is:

```powershell
python -m typedflow.tasks.build_tasks --domains crm product scheduling --out-dir tmp/rebuilt-all-tasks
```

Until then, use the standalone scheduling command on this branch. Product,
shared-builder and oracle source remain on Raahim's ref.

## Verification and remaining checks

```powershell
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
tmp/python313/python.exe -m pytest -q tests/test_scheduling_tools.py tests/test_scheduling_tasks.py tests/test_scheduling_runtime.py tests/test_scheduling_integration.py --basetemp tmp/phase5-focused-final
tmp/python313/python.exe -m pytest -q --basetemp tmp/phase5-suite-final
```

The existing scratch Python 3.13 environment includes pinned timezone data and
the real pinned Sherpa source. Only the unused upstream NLTK import downloader is
suppressed in tests. The full suite's Windows asyncio check needs internal
loopback sockets outside the restrictive sandbox. The integration check requires
the already-local Raahim ref and never fetches a branch or contacts a model.

Pending: reviewed branch integration for ordinary three-domain CLI use; live dev
generation/prompt-size/ceiling checks with both local model profiles; broad fault,
repair and budget experiment orchestration in Phase 6; the existing pre-freeze
fault-policy/cap-zero decisions and upstream NLTK issue. All zero-fault manual
sanity checks can run without models. No Phase 6 experiment grid is run here.
