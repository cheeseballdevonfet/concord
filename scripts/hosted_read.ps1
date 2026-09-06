# hosted_read.ps1 - run a READ-ONLY act script against the HOSTED database.
#
#     .\scripts\hosted_read.ps1 -Act recon_cycle_run.py -ActArgs '--readback'
#     .\scripts\hosted_read.ps1 -Act motorcat1.py            # a dry run
#
# WHY IT EXISTS (HOSTEDRECON-1, s107 follow-on 39). Every hosted WRITE goes
# through hosted_apply.ps1, which reads the URL from the file, never prints
# it and clears it in a finally. Hosted READS - a --readback, a dry run -
# were typed by hand with DATABASE_URL set in the shell, and on 2026-09-05
# one was typed WITHOUT it and ran against LOCAL; it was stopped only by an
# actor name that happened to differ between the instances. This is the
# same shape as hosted_check_aliases.ps1, for any act script.
#
# IT IS A READ, BY CONSTRUCTION: the act runs WITHOUT --apply (every act
# script is dry-run by default and writes nothing without it), and any
# argument that writes or redirects - --apply, --rerun, --sandbox - is
# REFUSED before the URL is read. It therefore takes no backup: there is
# nothing to roll back. A write goes through hosted_apply.ps1 (with
# -ActArgs for a re-run), never through here.
#
# THE URL is read from %USERPROFILE%\.concord\hosted-db-url.txt, the same
# file the other wrappers use. It is never printed, never passed on the
# command line, and DATABASE_URL is cleared from the shell in a finally
# block - including on Ctrl-C. A shell that ALREADY has DATABASE_URL set is
# refused: this wrapper owns the variable for the duration of the act, and
# an inherited value is exactly the state this script exists to end.

[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Act,
    [string[]]$ActArgs = @(),
    [string]$UrlFile = "$env:USERPROFILE\.concord\hosted-db-url.txt"
)

$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$python = Join-Path $repo '.venv\Scripts\python.exe'
$actPath = Join-Path $repo "scripts\$Act"

if (-not (Test-Path $python)) {
    Write-Host "REFUSED: no venv python at $python" -ForegroundColor Red
    exit 2
}
if (-not (Test-Path $actPath)) {
    Write-Host "REFUSED: no such act script: $actPath" -ForegroundColor Red
    exit 2
}
foreach ($extra in $ActArgs) {
    if ($extra -eq '--apply' -or $extra -eq '--rerun' -or $extra -like '--sandbox*') {
        Write-Host "REFUSED: '$extra' writes or redirects - this wrapper is READ-ONLY." -ForegroundColor Red
        Write-Host 'A hosted write goes through .\scripts\hosted_apply.ps1 (use -ActArgs there' -ForegroundColor Red
        Write-Host 'for a re-run). Nothing was run.' -ForegroundColor Red
        exit 2
    }
}
if ($env:DATABASE_URL) {
    Write-Host 'REFUSED: DATABASE_URL is already set in this shell. This wrapper sets and' -ForegroundColor Red
    Write-Host 'clears its own; clear the inherited one first:' -ForegroundColor Red
    Write-Host '  Remove-Item Env:DATABASE_URL' -ForegroundColor DarkGray
    exit 2
}
if (-not (Test-Path $UrlFile)) {
    Write-Host "REFUSED: no URL file at $UrlFile. Nothing was run." -ForegroundColor Red
    exit 2
}
$url = (Get-Content $UrlFile -Raw).Trim()
if ($url -notmatch '^postgres(ql)?://' -or $url -match '[<>]' -or $url -match '\.\.\.') {
    Write-Host "REFUSED: $UrlFile does not hold a usable postgresql:// URL. Nothing was run." -ForegroundColor Red
    exit 2
}

Write-Host "ACT      : scripts\$Act $($ActArgs -join ' ')"
Write-Host "MODE     : READ-ONLY (no --apply; no backup - nothing to roll back)"
Write-Host "URL      : read from $UrlFile (never printed)"

$env:DATABASE_URL = $url
if (-not $env:CONCORD_SECRET_KEY) {
    # settings.py requires the variable to be SET whenever DATABASE_URL is;
    # a local read signs nothing, so a throwaway is exactly right.
    $env:CONCORD_SECRET_KEY = 'hosted-read-local-throwaway'
}
$code = 1
try {
    & $python $actPath @ActArgs
    $code = $LASTEXITCODE
} finally {
    Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue
    Write-Host ''
    Write-Host 'DATABASE_URL cleared from this shell.' -ForegroundColor DarkGray
}
exit $code
