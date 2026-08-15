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
    [string]$Act = 's97_apply.py'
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

if (-not $Url) {
    Write-Host ''
    Write-Host 'Render dashboard -> concord-db -> "External Database URL"'
    # -AsSecureString keeps a live database password out of the console and
    # out of PSReadLine history. The cost is that the paste is INVISIBLE,
    # which looks broken - so say so before it happens.
    Write-Host 'Nothing will appear on screen as you paste. That is normal.' `
        -ForegroundColor DarkGray
    Write-Host 'Paste, then press Enter.' -ForegroundColor DarkGray
    $secure = Read-Host 'Paste it here' -AsSecureString
    $Url = [System.Net.NetworkCredential]::new('', $secure).Password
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
