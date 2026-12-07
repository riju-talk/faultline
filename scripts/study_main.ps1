param([string[]]$Models)
# Main run (docs/experiments.md sections 9-10): 3 agents x 5 conditions x 150 questions x seeds 42-44, per model.
$ErrorActionPreference = "Continue"
Set-Location "C:\code\10_misc\faultline"
$env:LLM_CPU_MASK = "0xFFFF"
$tasks = (Get-Content "$PSScriptRoot\study_tasks.txt" -Raw).Trim()
$log = "data\logs\study-main.log"
$grid = @("--label", "study", "--tasks", $tasks, "--agents", "baseline_react,verify_research,spotlight",
          "--conditions", "C0,F1,F3,F4,F6", "--seeds", "3", "--base-seed", "42")
function Note($text) { "== $text $(Get-Date -Format s)" | Out-File -FilePath $log -Append -Encoding utf8 }
foreach ($m in $Models) {
    # rerunning resumes the stored experiment, so an interruption costs only the runs in flight
    for ($try = 1; $try -le 3; $try++) {
        Note "study $m start (attempt $try)"
        & uv run python -u scripts/run_local_models.py run --models $m @grid 2>&1 | Out-File -FilePath $log -Append -Encoding utf8
        Note "study $m end"
        if (Select-String -Path $log -Pattern "\[$m\] experiment .*: complete, 0 harness errors" -Quiet) { break }
    }
}
Note "main run finished"
