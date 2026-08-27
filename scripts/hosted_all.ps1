# ONE COMMAND. Brings the hosted database up to date with local.
#
#     .\scripts\hosted_all.ps1
#
# No typing, no per-act confirmation, no pasting a URL. It takes one backup,
# runs all six acts in order, takes a closing backup, and writes everything it
# printed to a single log file you can paste back.
#
# WHY THIS EXISTS. hosted_apply.ps1 does ONE act and asks you to type APPLY.
# Six acts meant six commands, six URL reads, twelve backups and six prompts -
# and on 2026-08-27 a paste landed at the APPLY prompt instead of the word,
# which stopped the run halfway. One command, one prompt-free path.
#
# IT STILL STOPS ON TROUBLE. Every act runs inside one transaction, checks its
# own predicted before/after, and rolls itself back if the database is not the
# state it was written for. The first act that exits non-zero ends the run -
# the remaining acts do NOT run - and the closing backup is still taken so the
# half-way state is captured.
#
# -DryRun runs the same six acts WITHOUT --apply. Every one of them rolls back
# at the end, so nothing is written and you see exactly what each would do.
#
# THE URL is read from %USERPROFILE%\.concord\hosted-db-url.txt and is never
# printed by this script or by the python it calls.

[CmdletBinding()]
param(
    [switch]$DryRun,
    [string]$Actor = 'tanish.ahire',
    [string]$Url = '',
    [string]$UrlFile = "$env:USERPROFILE\.concord\hosted-db-url.txt",
    [string]$BackupDir = "$env:USERPROFILE\concord-backups"
)

$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$python = Join-Path $repo '.venv\Scripts\python.exe'
$stamp = Get-Date -Format 'yyyy-MM-dd-HHmm'

# In the order they must run. The reset must come first: the other acts cannot
# reach records that are still approved and batched by the 2026-08-14
# rehearsal.
$acts = @(
    's103_rehearsal_reset.py',
    's101_rate_acts.py',
    's102_gpa_sme.py',
    's102_july_sheet_overrides.py',
    's101_july_reingest.py',
    's101_payment_terms.py'
)

# --- everything that can be checked before a password is read ---------------

if (-not (Test-Path $python)) {
    Write-Host "REFUSED: no venv python at $python" -ForegroundColor Red
    exit 2
}
foreach ($act in $acts) {
    $p = Join-Path $repo "scripts\$act"
    if (-not (Test-Path $p)) {
        Write-Host "REFUSED: missing act script: $p" -ForegroundColor Red
        Write-Host 'Nothing was run.' -ForegroundColor Red
        exit 2
    }
}
if (-not (Test-Path $BackupDir)) {
    New-Item -ItemType Directory -Path $BackupDir | Out-Null
}

# --- the URL, never printed ------------------------------------------------

if (-not $Url) {
    if (-not (Test-Path $UrlFile)) {
        Write-Host "REFUSED: no URL file at $UrlFile" -ForegroundColor Red
        Write-Host 'Save the External Database URL there once:' -ForegroundColor Red
        Write-Host "  New-Item -ItemType Directory -Force (Split-Path $UrlFile) | Out-Null" -ForegroundColor DarkGray
        Write-Host "  Set-Content -Path $UrlFile -Value '<the URL>'" -ForegroundColor DarkGray
        exit 2
    }
    $Url = (Get-Content $UrlFile -Raw).Trim()
    Write-Host "URL      : read from $UrlFile (never printed)"
}
$Url = $Url.Trim()
if ($Url -notmatch '^postgres(ql)?://' -or $Url -match '[<>]' -or $Url -match '\.\.\.') {
    Write-Host 'REFUSED: that file does not hold a real postgresql:// URL.' -ForegroundColor Red
    Write-Host 'Nothing was run.' -ForegroundColor Red
    exit 2
}

$mode = if ($DryRun) { 'DRY RUN - nothing will be written' } else { 'APPLY - writing to the hosted database' }
$tag = if ($DryRun) { 'dryrun' } else { 'apply' }
$log = Join-Path $BackupDir "concord-hosted-$stamp-$tag.log"
$pre = Join-Path $BackupDir "concord-hosted-$stamp-pre-all.json"
$post = Join-Path $BackupDir "concord-hosted-$stamp-post-all.json"

Write-Host ''
Write-Host "MODE     : $mode" -ForegroundColor Cyan
Write-Host "ACTOR    : $Actor"
Write-Host "ACTS     : $($acts.Count), in order"
Write-Host "LOG      : $log"
Write-Host ''

$env:DATABASE_URL = $Url
if (-not $env:CONCORD_SECRET_KEY) {
    $env:CONCORD_SECRET_KEY = 'hosted-act-local-throwaway'
}

$failed = $null
$ran = @()

function Invoke-Step {
    param([string]$Title, [string[]]$Arguments)
    Write-Host ''
    Write-Host "=== $Title ===" -ForegroundColor Cyan
    "" | Out-File -FilePath $script:log -Append -Encoding utf8
    "=== $Title ===" | Out-File -FilePath $script:log -Append -Encoding utf8
    & $script:python @Arguments 2>&1 | Tee-Object -FilePath $script:log -Append
    return $LASTEXITCODE
}

try {
    $code = Invoke-Step -Title 'BACKUP BEFORE (proven by restore)' -Arguments @(
        (Join-Path $repo 'scripts\db_backup.py'), '--out', $pre)
    if ($code -ne 0) {
        Write-Host ''
        Write-Host 'STOPPED: the opening backup failed. Nothing was written.' -ForegroundColor Red
        exit 1
    }

    $n = 0
    foreach ($act in $acts) {
        $n++
        # NOT $args - that is a PowerShell automatic variable and assigning to
        # it at script scope shadows the script's own arguments.
        $actArgs = @((Join-Path $repo "scripts\$act"), '--actor', $Actor)
        if (-not $DryRun) { $actArgs += '--apply' }
        $code = Invoke-Step -Title "$n/$($acts.Count)  $act" -Arguments $actArgs

        if ($code -ne 0) {
            # s101_payment_terms exits 1 when the value it would write is
            # ALREADY in force. That is a no-op, not a failure - but it is the
            # LAST act, so the run is over either way. Say which it was.
            $failed = $act
            Write-Host ''
            Write-Host "STOPPED at $act (exit $code)." -ForegroundColor Red
            Write-Host 'Its transaction rolled back, so that act changed nothing.' -ForegroundColor Red
            if ($n -lt $acts.Count) {
                Write-Host "The remaining $($acts.Count - $n) act(s) were NOT run." -ForegroundColor Red
            }
            break
        }
        $ran += $act
    }

    $code = Invoke-Step -Title 'BACKUP AFTER' -Arguments @(
        (Join-Path $repo 'scripts\db_backup.py'), '--out', $post)

    Write-Host ''
    if ($failed) {
        Write-Host "RAN $($ran.Count) of $($acts.Count) act(s), then stopped at $failed." -ForegroundColor Yellow
    } elseif ($DryRun) {
        Write-Host "DRY RUN COMPLETE - all $($acts.Count) acts ran and rolled back. Nothing was written." -ForegroundColor Green
    } else {
        Write-Host "DONE - all $($acts.Count) acts applied." -ForegroundColor Green
    }
    Write-Host ''
    Write-Host 'Backups:'
    Write-Host "  before: $pre"
    Write-Host "  after : $post"
    Write-Host "Full log: $log"
    Write-Host 'Send the log path (or its contents) to Claude to check the numbers.'
    if ($failed) { exit 1 }
}
finally {
    Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue
    Write-Host ''
    Write-Host 'DATABASE_URL cleared from this shell.' -ForegroundColor DarkGray
}
