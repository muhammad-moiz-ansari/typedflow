# Frozen WorfBench structural evaluation subset

`manifest.json` pins the official repository revision, seven source-file hashes,
selection seed 4015, family mapping, all 200 selected IDs, and the task-file hash.
`evaluation_tasks.jsonl` contains 50 tasks per scenario family. The family mapping
follows Section 2.2 of Qiao et al., ICLR 2025:
https://arxiv.org/html/2410.07869v3#S2.SS2

The separate held-out sources Seal-Tools and InterCodeSQL are excluded. This
subset is for structural workflow evaluation, not the local tool-execution pilot.
Its generation and WorfEval scoring have not yet been run. Do not tune the system
on these evaluation records or send `reference_workflow` to the generating model.

The official repository attributes the underlying datasets to their creators:
https://github.com/zjunlp/WorfBench
The upstream MIT license is retained in `LICENSE.upstream.txt`.

## Reproduce the selection

```powershell
git clone https://github.com/zjunlp/WorfBench.git worfbench-source
git -C worfbench-source checkout 38a6455557128dffceae9a08ffd745f04a4a9d03
python scripts/prepare_worfbench.py --source-dir worfbench-source
```

Run the Python command from `typedflow-baseline`. It accepts existing output only
if the bytes match, and rejects locally modified upstream evaluation files.
