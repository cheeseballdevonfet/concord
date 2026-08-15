# ONE COMMAND for a hosted act: backup -> dry run -> confirm -> apply
# -> backup, with DATABASE_URL always cleared afterwards.
#
# -Act names the python act to run; it defaults to the s97 one this was first
# written for, so every existing instruction that says `.\scripts\
# hosted_apply.ps1` still means exactly what it meant. The act must take
# `--apply` and must write nothing without it - the whole sequence below
# assumes a dry run is free.
#     .\scripts\hosted_apply.ps1 -Act s98_travel_reclassify.py
#
# WHY THIS EXISTS. The act itself is four commands, and handing them over as a
# paste-ready block failed TWICE in one sitting (2026-08-13): both times the
# written-out placeholder in line 1 became the value of DATABASE_URL, because
# a multi-line paste never gives the operator a moment to edit line 1. There
# is nothing to overwrite here - it ASKS.
#
# It also removes the two ways the sequence can be left half-done: the
# variable is cleared in a `finally` even if a step throws or you Ctrl-C, and
# the apply cannot run unless the dry run exited 0 first.
#
# THE URL IS NEVER PRINTED, not by this script and not by the python it calls
# (their DATABASE TARGET banner shows engine/name/host/user, never a
# password). Get it from: Render dashboard -> concord-db -> External Database
# URL.
#
# WHERE THE URL COMES FROM. If %USERPROFILE%\.concord\hosted-db-url.txt holds
# a usable postgresql:// URL it is READ from there and never printed; only if
# that file is missing or unusable does it ask. -NoUrlFile forces the prompt.
#
# Usage (from the repo root):
#     .\scripts\hosted_apply.ps1
#
# -Url exists so this is testable and scriptable; leave it off day to day so
# the URL never lands in your shell history.
#     .\scripts\hosted_apply.ps1 -Url "postgresql://..." -NonInteractive

[CmdletBinding()]
param(
    [string]$Url = '',
    # Skips the typed APPLY confirmation. For tests only - the point of the
    # confirmation is that a human sees the dry run before real rows move.
    [switch]$NonInteractive,
    [string]$BackupDir = "$env:USERPROFILE\concord-backups",
    [string]$Act = 's97_apply.py',
    # Where the URL already lives on this machine. Reading it beats pasting
    # it: a paste into -AsSecureString is silent-or-asterisks depending on the
    # host, so a paste that only half-lands looks identical to one that
    # worked - which is exactly what happened 2026-08-15 (one asterisk, then
    # "does not start with postgresql://"). Pass -NoUrlFile to force the
    # prompt.
    [string]$UrlFile = "$env:USERPROFILE\.concord\hosted-db-url.txt",
    [switch]$NoUrlFile
)

$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$python = Join-Path $repo '.venv\Scripts\python.exe'
$stamp = Get-Date -Format 'yyyy-MM-dd-HHmm'
$actPath = Join-Path $repo "scripts\$Act"
$tag = [System.IO.Path]::GetFileNameWithoutExtension($Act)

if (-not (Test-Path $python)) {
    Write-Host "REFUSED: no venv python at $python" -ForegroundColor Red
    exit 2
}

# A mistyped act name must stop HERE, before a password is asked for and
# before a backup is taken - not three steps in with DATABASE_URL already set.
if (-not (Test-Path $actPath)) {
    Write-Host "REFUSED: no such act script: $actPath" -ForegroundColor Red
    exit 2
}
Write-Host "ACT      : scripts\$Act"

if (-not $Url -and -not $NoUrlFile -and (Test-Path $UrlFile)) {
    $fromFile = (Get-Content $UrlFile -Raw).Trim()
    # Validate the FILE's value before adopting it, so a stale or truncated
    # file falls through to the prompt instead of failing three steps later.
    if ($fromFile -match '^postgres(ql)?://' -and
        $fromFile -notmatch '[<>]' -and $fromFile -notmatch '\.\.\.') {
        $Url = $fromFile
        Write-Host "URL      : read from $UrlFile (never printed)"
    } else {
        Write-Host "NOTE     : $UrlFile does not hold a usable URL - asking instead." `
            -ForegroundColor Yellow
    }
}

if (-not $Url) {
    Write-Host ''
    Write-Host 'Render dashboard -> concord-db -> "External Database URL"'
    # -AsSecureString keeps a live database password out of the console and
    # out of PSReadLine history. What it looks like while you paste depends
    # on the host - some show nothing, some show one asterisk per character -
    # so promising "nothing will appear" made a HALF-LANDED paste look
    # normal. Say what both look like, and say what a good paste looks like.
    Write-Host 'You may see nothing at all, or one * per character. Both are normal.' `
        -ForegroundColor DarkGray
    Write-Host 'A real URL is ~100 characters - a single * means the paste did NOT land.' `
        -ForegroundColor DarkGray
    Write-Host 'Ctrl+V, or right-click to paste. Then press Enter.' -ForegroundColor DarkGray
    $secure = Read-Host 'Paste it here' -AsSecureString
    $Url = [System.Net.NetworkCredential]::new('', $secure).Password
    if ($Url.Length -lt 20) {
        Write-Host ''
        Write-Host "REFUSED: only $($Url.Length) character(s) arrived - the paste did not" -ForegroundColor Red
        Write-Host 'land. Nothing was run. Save the URL once and it is never asked for again:' -ForegroundColor Red
        Write-Host "  New-Item -ItemType Directory -Force (Split-Path $UrlFile) | Out-Null" -ForegroundColor DarkGray
        Write-Host "  Set-Content -Path $UrlFile -Value '<paste it here in the editor>'" -ForegroundColor DarkGray
        exit 2
    }
}
$Url = $Url.Trim()
if (-not $Url) {
    Write-Host 'REFUSED: nothing pasted. Nothing was run.' -ForegroundColor Red
    exit 2
}

# Fail fast and legibly on the shapes that have actually happened, rather
# than letting them reach python. settings.py refuses these too - this is the
# friendlier copy of that guard, not a replacement for it.
if ($Url -match '[<>]' -or $Url -match '\.\.\.') {
    Write-Host ''
    Write-Host 'REFUSED: that still looks like a placeholder, not a real' -ForegroundColor Red
    Write-Host 'connection string. Nothing was run.' -ForegroundColor Red
    Write-Host 'A real one looks like: postgresql://USER:PASSWORD@HOST:5432/NAME'
    exit 2
}
if ($Url -notmatch '^postgres(ql)?://') {
    Write-Host ''
    Write-Host 'REFUSED: that does not start with postgresql:// - so it is' -ForegroundColor Red
    Write-Host 'not the External Database URL. Nothing was run.' -ForegroundColor Red
    exit 2
}

if (-not (Test-Path $BackupDir)) {
    New-Item -ItemType Directory -Path $BackupDir | Out-Null
}
$pre = Join-Path $BackupDir "concord-hosted-$stamp-pre-$tag.json"
$post = Join-Path $BackupDir "concord-hosted-$stamp-post-$tag.json"

$env:DATABASE_URL = $Url
# The python scripts supply their own throwaway key, but set it here too so
# any manual command you run in this same shell behaves the same way.
if (-not $env:CONCORD_SECRET_KEY) {
    $env:CONCORD_SECRET_KEY = 'hosted-act-local-throwaway'
}

try {
    Write-Host ''
    Write-Host '=== 1/4  BACKUP (proven by restore) ===' -ForegroundColor Cyan
    & $python (Join-Path $repo 'scripts\db_backup.py') --out $pre
    if ($LASTEXITCODE -ne 0) {
        Write-Host ''
        Write-Host 'STOPPED: the backup failed. Nothing was written.' -ForegroundColor Red
        exit 1
    }

    Write-Host ''
    Write-Host '=== 2/4  DRY RUN (writes nothing) ===' -ForegroundColor Cyan
    & $python $actPath
    if ($LASTEXITCODE -ne 0) {
        Write-Host ''
        Write-Host 'STOPPED: the dry run failed. Nothing was written.' -ForegroundColor Red
        exit 1
    }

    if (-not $NonInteractive) {
        Write-Host ''
        Write-Host 'Read the dry run above. It says exactly what will change.'
        $ok = Read-Host 'Type APPLY to write it, anything else to stop'
        if ($ok -cne 'APPLY') {
            Write-Host 'Stopped. Nothing was written.' -ForegroundColor Yellow
            exit 0
        }
    }

    Write-Host ''
    Write-Host '=== 3/4  APPLY (writing) ===' -ForegroundColor Cyan
    & $python $actPath --apply
    $applyCode = $LASTEXITCODE

    Write-Host ''
    Write-Host '=== 4/4  CLOSING BACKUP ===' -ForegroundColor Cyan
    # Runs even if the apply failed: the 3-day recovery window makes the
    # AFTER state worth capturing either way, and a failed apply rolled its
    # own transaction back, so this records that too.
    & $python (Join-Path $repo 'scripts\db_backup.py') --out $post

    if ($applyCode -ne 0) {
        Write-Host ''
        Write-Host 'THE APPLY FAILED - see its output above. Its transaction' -ForegroundColor Red
        Write-Host 'rolled back, so the database is as it was.' -ForegroundColor Red
        exit 1
    }

    Write-Host ''
    Write-Host 'DONE. Backups:' -ForegroundColor Green
    Write-Host "  before: $pre"
    Write-Host "  after : $post"
    Write-Host 'Send both filenames plus the output above to Claude to verify.'
}
finally {
    # ALWAYS - including Ctrl-C and any throw above. A DATABASE_URL left set
    # in a shell is how the next innocent local command ends up pointed at
    # the hosted database.
    Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue
    Write-Host ''
    Write-Host 'DATABASE_URL cleared from this shell.' -ForegroundColor DarkGray
}
