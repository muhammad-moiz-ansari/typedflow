param([string]$Evidence = 'results/heldout_reduced_20261107')
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $repo
$python = Join-Path $repo '.venv\Scripts\python.exe'
$output = [IO.Path]::GetFullPath((Join-Path $repo $Evidence))
New-Item -ItemType Directory -Force -Path $output | Out-Null
$PID | Set-Content -LiteralPath (Join-Path $output 'orchestrator.pid')
function Save-Status([string]$stage, [string]$state, [string]$detail) {
    @{stage=$stage;state=$state;detail=$detail;utc=[DateTime]::UtcNow.ToString('o')} |
        ConvertTo-Json | Set-Content -LiteralPath (Join-Path $output 'job-status.json') -Encoding utf8
}
foreach ($stage in @('g1','g2','abl','g3','base')) {
    while ($true) {
        Save-Status $stage 'running' 'Approved fixed held-out grid, three seeds; failures retained'
        & $python tools/gpu_guard.py --start-max 70 --kill-at 86 --cool-to 70 --min-free-gib 2 -- $python tools/run_reduced_heldout.py --stage $stage --out-dir $output --allow-live 2>&1 |
            Tee-Object -FilePath (Join-Path $output ($stage+'-guard.log')) -Append
        $result = $LASTEXITCODE
        if ($result -eq 0) { break }
        if ($result -in @(90,91,92)) {
            Save-Status $stage 'waiting_for_hardware' ('Guard exit '+$result+'; rows/cache retained')
            Start-Sleep -Seconds 30
            continue
        }
        Save-Status $stage 'failed' ('Child exit '+$result+'; inspect log; no scope/model changes')
        exit $result
    }
    Save-Status $stage 'complete' 'Full approved stage rows saved; reporting may remain blocked by invalid observations'
}
Save-Status 'all' 'generation_complete' '1350 observations expected; audit, exact replay, statistics and paper update remain'
