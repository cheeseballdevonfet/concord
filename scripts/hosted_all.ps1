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
# -DryRun runs the same six acts WITHOUT --apply, so nothing is written.
#
# IT CANNOT REACH THE END, AND THAT IS NOT A FAULT. The acts are a CHAIN: act 1
# withdraws 39 records from the approval chain, and acts 4-6 can only touch a
# record that is no longer approved. A dry run rolls act 1 back, so act 4 still
# sees those records as APPROVED and refuses - correctly. A dry run therefore
# proves acts 1-3 against live data and stops; acts 4-6 are proven by the real
# run, where each act commits before the next one reads. Measured 2026-08-27.
#
# THE URL is read from %USERPROFILE%\.concord\hosted-db-url.txt and is never
# printed by this script or by the python it calls.

# -From <n> RESUMES at act n, skipping the ones before it. Each act commits on
# its own, so a run that dies half way (a dropped connection did exactly that
# on 2026-08-27, at act 4) leaves the earlier acts DONE. Re-running them is not
# harmless - act 1 would find no rehearsal set and refuse - so resume instead:
#     .\scripts\hosted_all.ps1 -From 4
# It still takes its own backup before and after. Check the database first and
# resume at the act that did NOT commit.

[CmdletBinding()]
param(
    [switch]$DryRun,
    [ValidateRange(1, 6)]
    [int]$From = 1,
    [ValidateRange(1, 10)]
    [int]$MaxAttempts = 4,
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

# The HOST NAME only, pulled out so the retry can test whether the network is
# back. Never the URL, never the password.
$script:dbHost = ''
if ($Url -match '@([^/:@]+)') { $script:dbHost = $Matches[1] }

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
$script:lastCode = 0

function Invoke-Step {
    param([string]$Title, [string[]]$Arguments)
    Write-Host ''
    # HOSTED-KEEPALIVE-1: every step and every retry attempt is stamped, so a
    # dropped connection can be MEASURED from the log (how long the act ran
    # before the drop) instead of guessed - the 27-Aug logs carried no time.
    $when = Get-Date -Format 'yyyy-MM-dd HH:mm:ss'
    Write-Host "=== $Title ===   [$when]" -ForegroundColor Cyan
    "" | Out-File -FilePath $script:log -Append -Encoding utf8
    "=== $Title ===   [$when]" | Out-File -FilePath $script:log -Append -Encoding utf8

    # `| Out-Host` is NOT optional, and the exit code is NOT returned.
    #
    # Tee-Object passes what it logs on DOWN the pipeline. Without Out-Host
    # those lines land in the function's OUTPUT stream, so a caller writing
    # `$code = Invoke-Step ...` gets an ARRAY of every printed line with the
    # exit code appended - and `$code -ne 0` on an array FILTERS it instead of
    # comparing, giving a non-empty (truthy) result every single time. On
    # 2026-08-27 that reported a backup whose own log said "Backup is PROVEN"
    # as a failed one and stopped the run. Proven here: exit 0 came back as
    # @('line one','line two',0), Count 3.
    #
    # Out-Host sends them to the console instead, leaving the output stream
    # empty; the exit code goes out through a script-scope variable, which
    # cannot be polluted by stray output at all.
    #
    # ErrorActionPreference is dropped to Continue for the call: with 2>&1 a
    # native command writing to stderr can otherwise raise a terminating
    # error. Exit codes are what we judge on, and they are checked below.
    $ErrorActionPreference = 'Continue'
    & $script:python @Arguments 2>&1 | Tee-Object -FilePath $script:log -Append | Out-Host
    $script:lastCode = $LASTEXITCODE
}

# A DROPPED CONNECTION IS NOT A REFUSAL, and the two must never be confused.
#
# On 2026-08-27 the Wi-Fi dropped twice mid-run - once inside act 4's recompute,
# once inside act 5's re-ingest. Both times the act's transaction rolled back
# (Postgres discards an open transaction when the client vanishes; verified
# both times by reading the database afterwards - no partner, no batch, no
# approval row survived). So re-running the act is safe: it re-checks its own
# before-state and either applies or refuses.
#
# ONLY a connection failure is retried. A REFUSAL - "this record is APPROVED",
# "the counts do not match what this act was written against" - is the act
# doing its job, and retrying it would be a way of arguing with a safety check.
# So the retry looks for these signatures in what the act actually printed, and
# retries on nothing else.
$NETWORK_FAILURES = @(
    'getaddrinfo failed',
    'server closed the connection unexpectedly',
    'could not connect to server',
    'connection already closed',
    'consuming input failed',
    'SSL connection has been closed unexpectedly',
    'Connection timed out',
    # psycopg's own wording when the CONNECT never completes
    # (psycopg.errors.ConnectionTimeout). Missing until 2026-10-05, when
    # it stopped two hosted acts as if the act had refused.
    'connection timeout expired',
    'the connection is lost'
)

function Test-WasNetworkFailure {
    param([int]$FromLine)
    $all = @(Get-Content -LiteralPath $script:log -ErrorAction SilentlyContinue)
    if ($all.Count -le $FromLine) { return $false }
    $text = ($all[$FromLine..($all.Count - 1)] -join "`n")
    foreach ($sign in $NETWORK_FAILURES) {
        if ($text -like "*$sign*") { return $true }
    }
    return $false
}

function Wait-ForNetwork {
    param([int]$MaxSeconds = 300)
    if (-not $script:dbHost) { return $true }
    $waited = 0
    while ($waited -lt $MaxSeconds) {
        try {
            $null = [System.Net.Dns]::GetHostEntry($script:dbHost)
            Write-Host "  network is back after ${waited}s." -ForegroundColor DarkGray
            return $true
        } catch { }
        Start-Sleep -Seconds 10
        $waited += 10
        Write-Host "  waiting for the network... ${waited}s" -ForegroundColor DarkGray
    }
    return $false
}

try {
    Invoke-Step -Title 'BACKUP BEFORE (proven by restore)' -Arguments @(
        (Join-Path $repo 'scripts\db_backup.py'), '--out', $pre)
    $code = $script:lastCode
    if ($code -ne 0) {
        Write-Host ''
        Write-Host 'STOPPED: the opening backup failed. Nothing was written.' -ForegroundColor Red
        exit 1
    }

    $n = 0
    foreach ($act in $acts) {
        $n++
        if ($n -lt $From) {
            Write-Host ''
            Write-Host "--- $n/$($acts.Count)  $act  SKIPPED (-From $From)" -ForegroundColor DarkGray
            "--- $n/$($acts.Count)  $act  SKIPPED (-From $From)" |
                Out-File -FilePath $log -Append -Encoding utf8
            continue
        }
        # NOT $args - that is a PowerShell automatic variable and assigning to
        # it at script scope shadows the script's own arguments.
        $actArgs = @((Join-Path $repo "scripts\$act"), '--actor', $Actor)
        if (-not $DryRun) { $actArgs += '--apply' }

        $attempt = 0
        while ($true) {
            $attempt++
            $mark = @(Get-Content -LiteralPath $log -ErrorAction SilentlyContinue).Count
            $label = "$n/$($acts.Count)  $act"
            if ($attempt -gt 1) { $label += "   (attempt $attempt of $MaxAttempts)" }
            Invoke-Step -Title $label -Arguments $actArgs
            $code = $script:lastCode
            if ($code -eq 0) { break }
            if ($attempt -ge $MaxAttempts) { break }
            if (-not (Test-WasNetworkFailure -FromLine $mark)) { break }
            Write-Host ''
            Write-Host 'THE CONNECTION DROPPED - this is not the act refusing.' -ForegroundColor Yellow
            Write-Host 'Its transaction rolled back, so nothing was written. Running it again.' -ForegroundColor Yellow
            if (-not (Wait-ForNetwork)) {
                Write-Host 'The network did not come back within 5 minutes.' -ForegroundColor Red
                break
            }
        }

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
            if ($DryRun -and $n -gt 1) {
                Write-Host ''
                Write-Host 'THIS IS EXPECTED IN A DRY RUN - it is not a defect in the act.' -ForegroundColor Yellow
                Write-Host 'A dry run rolls every act back, so act 1 never lands and the acts' -ForegroundColor Yellow
                Write-Host 'after it still see the database in its BEFORE state. In a real run' -ForegroundColor Yellow
                Write-Host 'each act commits before the next one reads. The acts that DID run' -ForegroundColor Yellow
                Write-Host 'above were checked against live data and are the ones a dry run can' -ForegroundColor Yellow
                Write-Host 'prove; the rest can only be proven by the real run.' -ForegroundColor Yellow
            }
            break
        }
        $ran += $act
    }

    Invoke-Step -Title 'BACKUP AFTER' -Arguments @(
        (Join-Path $repo 'scripts\db_backup.py'), '--out', $post)
    if ($script:lastCode -ne 0) {
        Write-Host ''
        Write-Host 'WARNING: the closing backup did not verify. Take one by hand.' -ForegroundColor Yellow
    }

    Write-Host ''
    if ($failed) {
        Write-Host "RAN $($ran.Count) of $($acts.Count) act(s), then stopped at $failed." -ForegroundColor Yellow
    } elseif ($DryRun) {
        Write-Host "DRY RUN COMPLETE - $($ran.Count) act(s) ran and rolled back. Nothing was written." -ForegroundColor Green
    } elseif ($From -gt 1) {
        Write-Host "DONE - acts $From-$($acts.Count) applied ($($ran.Count) act(s)); 1-$($From - 1) were skipped by -From." -ForegroundColor Green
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
