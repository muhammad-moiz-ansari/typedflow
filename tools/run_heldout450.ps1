$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $repo
$python = Join-Path $repo '.venv\Scripts\python.exe'
$output = Join-Path $repo 'results\heldout450_20261107'
$PID | Set-Content -LiteralPath (Join-Path $output 'orchestrator.pid')
$sessionStamp = [DateTime]::UtcNow.ToString('yyyyMMddTHHmmss')
function Save-Status([string]$stage,[string]$state,[string]$detail) {
 @{stage=$stage;state=$state;detail=$detail;target=450;utc=[DateTime]::UtcNow.ToString('o')} |
  ConvertTo-Json | Set-Content -LiteralPath (Join-Path $output 'job-status.json') -Encoding utf8
}
foreach ($stage in @('g2','abl','g3','base')) {
 $attempt = 0
 while ($true) {
  $stem = $stage+'-guard-'+$sessionStamp+'-'+$attempt
  Save-Status $stage 'running' ('Single repetition; g1 105 rows reused unchanged; log '+$stem)
  $childArgs = @('-u','tools/gpu_guard.py','--start-max','70','--kill-at','86','--cool-to','70','--min-free-gib','2','--',$python,'-u','tmp/run_heldout450.py','--stage',$stage,'--allow-live')
  # Quote the executable argument containing spaces; Start-Process joins arguments.
  $childArgs = $childArgs | ForEach-Object { if ($_ -eq $python) { '"'+$_+'"' } else { $_ } }
  $child = Start-Process -FilePath $python -ArgumentList $childArgs -WorkingDirectory $repo -WindowStyle Hidden -Wait -PassThru -RedirectStandardOutput (Join-Path $output ($stem+'.stdout.log')) -RedirectStandardError (Join-Path $output ($stem+'.stderr.log'))
  $result = $child.ExitCode
  if ($result -eq 0) { break }
  if ($result -in @(90,91,92)) { Save-Status $stage 'waiting_for_hardware' ('Guard exit '+$result+'; rows retained'); $attempt++; Start-Sleep -Seconds 30; continue }
  Save-Status $stage 'failed' ('Exit '+$result+'; inspect '+$stem); exit 1
 }
 Save-Status $stage 'complete' 'Stage saved; failed observations retained'
}
Save-Status 'all' 'generation_complete' '450 observations expected; audit/replay/analysis and paper update remain'
