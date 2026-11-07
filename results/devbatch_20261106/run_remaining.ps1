$ErrorActionPreference = 'Stop'
$batchRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $batchRoot
$batchPython = (Resolve-Path '.venv/Scripts/python.exe').Path
$evidenceRoot = 'results/devbatch_20261106'

function Invoke-DevPhase([string]$experiment, [string]$profileName, [string]$cachePath, [string]$outputPath, [string]$modelsPath) {
    $phaseArgs = @('tools/paced_dev_run.py', '--exp', $experiment, '--model', $profileName,
        '--split', 'dev', '--limit-tasks', '1', '--reps', '1', '--cache', $cachePath,
        '--out-dir', $outputPath, '--allow-live')
    if ($modelsPath) { $phaseArgs += @('--models', $modelsPath) }
    & $batchPython @phaseArgs
    $phaseCode = $LASTEXITCODE
    if ($phaseCode -notin @(0, 2)) { throw "$experiment exited with $phaseCode" }
    & $batchPython -m typedflow.eval.audit ($outputPath + '/runs.jsonl')
    if ($LASTEXITCODE -ne 0) { throw "$experiment audit failed" }
}

Invoke-DevPhase 'g2x' 'qwen3' ($evidenceRoot + '/full-g1-qwen3-8192.sqlite') ($evidenceRoot + '/g2x-qwen3-8192') ($evidenceRoot + '/qwen3-8192-dev.json')

if (-not (Test-Path -LiteralPath ($evidenceRoot + '/context-boundary.json'))) {
    & $batchPython tools/context_boundary_probe.py --output ($evidenceRoot + '/context-boundary.json')
    if ($LASTEXITCODE -ne 0) { throw 'Context probe failed to record evidence' }
}

& $batchPython -c "import runpy; runpy.run_path('tools/gpu_guard.py')['unload']()"
foreach ($experiment in @('g2', 'g3', 'abl')) {
    Invoke-DevPhase $experiment 'qwen35' ($evidenceRoot + '/full-g1-qwen35.sqlite') ($evidenceRoot + '/' + $experiment + '-qwen35') ''
}

$controlOutput = $evidenceRoot + '/controlled-live'
if (-not (Test-Path -LiteralPath ($controlOutput + '/summary.json'))) {
    if (Test-Path -LiteralPath $controlOutput) { throw 'Partial controlled-live evidence exists; use a fresh continuation directory' }
    & $batchPython tools/live_dev_acceptance.py --cache ($evidenceRoot + '/controlled-live.sqlite') --out-dir $controlOutput
    if ($LASTEXITCODE -ne 0) { throw 'Controlled live acceptance did not finish recording' }
}

if (-not (Test-Path -LiteralPath ($evidenceRoot + '/controlled-replay/summary.json'))) {
    & $batchPython tools/live_dev_acceptance.py --offline --source $controlOutput --cache ($evidenceRoot + '/controlled-live.sqlite') --out-dir ($evidenceRoot + '/controlled-replay')
    if ($LASTEXITCODE -ne 0) { throw 'Controlled replay failed' }
}
