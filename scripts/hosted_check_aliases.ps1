# hosted_check_aliases.ps1 - READ-ONLY. Does the HOSTED database carry any
# client answer that exists only as history?
#
#     .\scripts\hosted_check_aliases.ps1
#
# WHY IT EXISTS. s106 found nine membership aliases on the LOCAL database
# that encoded Pooja's own SME answers (D-15 / D-16 / D-18 / D-37) and were
# never declared in core/grid_name_maps.py PAIRS - so the next book load
# would delete them and the documented per-month re-run would NOT bring them
# back. They are declared now, and a gate runs in preship every turn.
#
# But preship checks whatever database THIS checkout is pointed at, which is
# the local one. Hosted is a different database with its own applied acts
# (D-01: hosted is the client venue). It should read clean once this code
# ships, because the same nine were applied there too - but "should" is not
# a measurement, and stating a local number as a platform fact is the exact
# mistake s105 was corrected for. This command settles it.
#
# IT IS A READ. check_alias_declarations opens the database, compares the
# MEMBERSHIP_ALIAS_ADDED audit trail against the declared pairs, prints the
# verdict and writes NOTHING - no INSERT, no UPDATE, no migration. That is
# why it takes no backup: there is nothing to roll back. (Every hosted WRITE
# act still ends with an export + db_backup.py copy - that rule is unchanged
# and this script is simply not one of those acts.)
#
# THE URL is read from %USERPROFILE%\.concord\hosted-db-url.txt, the same
# file scripts/hosted_apply.ps1 and hosted_all.ps1 use. It is never printed,
# never passed on the command line (argv lands in shell history and the
# process list), and DATABASE_URL is cleared from the shell in a finally
# block - including on Ctrl-C.
#
# EXIT CODES (from the command itself):
#   0 = every live applied alias is declared. Hosted is safe for a rollover.
#   1 = at least one is NOT declared - each is named. Add it to PAIRS.
#   2 = the hosted database holds no applied aliases at all, so a pass would
#       be vacuous. Reported as its own state, never as a green.

[CmdletBinding()]
param(
    [string]$UrlFile = "$env:USERPROFILE\.concord\hosted-db-url.txt",
    [string]$LogFile = ''
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if (-not $LogFile) {
    $stamp = Get-Date -Format 'yyyy-MM-dd-HHmm'
    $LogFile = Join-Path $env:TEMP "concord-hosted-alias-check-$stamp.txt"
}

if (-not (Test-Path $UrlFile)) {
    throw ("No URL file at $UrlFile. Put the Render External Database URL " +
           "in that file (one line), or pass -UrlFile <path>.")
}
$url = (Get-Content $UrlFile -Raw).Trim()
if (-not $url) { throw "The URL file $UrlFile is empty." }
if ($url -match '[<>]') {
    throw ("The URL file still contains a PLACEHOLDER, not a connection " +
           "string. Paste the real External Database URL into $UrlFile.")
}

Write-Host ''
Write-Host 'HOSTED ALIAS DECLARATION CHECK - READ-ONLY (writes nothing).'
Write-Host "  url file : $UrlFile  (value not printed)"
Write-Host "  log      : $LogFile"
Write-Host ''

$transcript = $false
try {
    Start-Transcript -Path $LogFile -Force | Out-Null
    $transcript = $true
} catch {
    Write-Host "note: could not start a transcript ($($_.Exception.Message)) - the check still runs, just copy the output by hand." -ForegroundColor DarkYellow
}

$code = 1
try {
    $env:DATABASE_URL = $url
    if (-not $env:CONCORD_SECRET_KEY) {
        # A local command against a remote database signs nothing; settings.py
        # requires the variable to be SET whenever DATABASE_URL is, so it is
        # never the published dev key.
        $env:CONCORD_SECRET_KEY = 'hosted-read-only-throwaway'
    }
    Write-Host '--- manage.py check_alias_declarations (HOSTED) ---'
    & (Join-Path $root '.venv\Scripts\python.exe') `
        (Join-Path $root 'backend\manage.py') check_alias_declarations
    $code = $LASTEXITCODE
} finally {
    Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue
    Remove-Item Env:CONCORD_SECRET_KEY -ErrorAction SilentlyContinue
    Write-Host ''
    Write-Host 'DATABASE_URL cleared from this shell.' -ForegroundColor DarkGray
}

Write-Host ''
switch ($code) {
    0 { Write-Host 'HOSTED CLEAN: every applied client answer is declared, so a book load restores all of them.' -ForegroundColor Green }
    1 { Write-Host 'HOSTED HAS UNDECLARED ANSWERS (named above). They are one book load from vanishing - add each to core/grid_name_maps.py PAIRS.' -ForegroundColor Red }
    2 { Write-Host 'NOTHING TO CHECK: the hosted database holds no applied aliases. This is NOT a pass - say so rather than reporting green.' -ForegroundColor Yellow }
    default { Write-Host "UNEXPECTED EXIT $code - treat as a failure and paste the log." -ForegroundColor Red }
}
Write-Host ''
Write-Host "Paste this file back: $LogFile"

if ($transcript) { try { Stop-Transcript | Out-Null } catch { } }
exit $code
