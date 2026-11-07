param(
    [string]$Evidence = 'results/track_a_full_20261107'
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $repo
$python = Join-Path $repo '.venv\Scripts\python.exe'
$scorerPython = 'D:\TypedFlow\venvs\worfbench\Scripts\python.exe'
$evidencePath = [IO.Path]::GetFullPath((Join-Path $repo $Evidence))
New-Item -ItemType Directory -Force -Path $evidencePath | Out-Null
$config = Join-Path $evidencePath 'approved-models.json'
$approvedSource = Join-Path $repo 'results\devbatch_20261106\qwen3-8192-dev.json'
if (Test-Path -LiteralPath $config) {
    if ((Get-FileHash -LiteralPath $config).Hash -ne (Get-FileHash -LiteralPath $approvedSource).Hash) {
        throw 'Approved model configuration changed; use fresh evidence.'
    }
} else {
    Copy-Item -LiteralPath $approvedSource -Destination $config
}
$upstream = Join-Path $repo 'tmp\worfbench-upstream'
$modelManifest = Join-Path $repo 'results\track_a_20261107\matching-model.json'
$statusPath = Join-Path $evidencePath 'job-status.json'
function Save-Status([string]$stage, [string]$model, [string]$detail) {
    @{stage=$stage; model=$model; detail=$detail; utc=[DateTime]::UtcNow.ToString('o')} |
        ConvertTo-Json | Set-Content -LiteralPath $statusPath -Encoding utf8
}
foreach ($model in @('qwen35','qwen3')) {
    $runs = Join-Path $evidencePath ($model+'-runs')
    $cache = Join-Path $evidencePath ($model+'.sqlite')
    $guardLog = Join-Path $evidencePath ($model+'-guard.log')
    while ($true) {
        Save-Status 'generation' $model '200 tasks, S0/S1, three repetitions; guarded local inference'
        & $python tools/gpu_guard.py --start-max 58 --kill-at 86 --min-free-gib 2 -- $python tools/track_a_live.py run --upstream $upstream --models $config --model $model --reps 3 --cache $cache --out-dir $runs --allow-live 2>&1 | Tee-Object -FilePath $guardLog -Append
        $result = $LASTEXITCODE
        if ($result -in @(0,2)) { break }
        if ($result -in @(90,91,92)) {
            Save-Status 'waiting_for_hardware' $model ('Guard exit '+$result+'; completed rows/cache retained')
            Start-Sleep -Seconds 30
            continue
        }
        Save-Status 'failed' $model ('Generation exit '+$result)
        exit $result
    }
    Save-Status 'offline_replay' $model 'Verifying saved outcomes and usage without inference'
    $replay = Join-Path $evidencePath ($model+'-replay')
    & $python -m typedflow.eval.track_a run --upstream $upstream --models $config --model $model --reps 3 --cache $cache --out-dir $replay --replay-source $runs 2>&1 | Tee-Object -FilePath (Join-Path $evidencePath ($model+'-replay.log')) -Append
    if ($LASTEXITCODE -notin @(0,2)) { Save-Status 'failed' $model 'Offline replay failed'; exit 3 }
    & $python -m typedflow.eval.track_a_audit $replay --compare-source $runs --out (Join-Path $evidencePath ($model+'-audit.json'))
    if ($LASTEXITCODE -ne 0) { Save-Status 'failed' $model 'Record audit/replay comparison failed'; exit 4 }
    Save-Status 'official_cpu_scoring' $model 'All observations retained; failed official scores never invented'
    & $python -m typedflow.eval.track_a_score --upstream $upstream --runs-dir $runs --out-dir (Join-Path $evidencePath ($model+'-official')) --matching-manifest $modelManifest --python $scorerPython --by-family 2>&1 | Tee-Object -FilePath (Join-Path $evidencePath ($model+'-official.log')) -Append
    $scoreExit = $LASTEXITCODE
    @{model=$model; official_scoring_exit=$scoreExit} | ConvertTo-Json |
        Set-Content -LiteralPath (Join-Path $evidencePath ($model+'-score-status.json')) -Encoding utf8
    # Continue to the other model even if this model's retained errors block scores.
}
Save-Status 'generation_and_checks_finished' 'both' 'Inspect model manifests and score statuses; failures remain explicit'
