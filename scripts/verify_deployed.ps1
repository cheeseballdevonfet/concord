# verify_deployed.ps1 - browser-verify the DEPLOYED site (phase 5 of
# docs/SPRINT_E2E_PLAN.md).
#
# WHY IT EXISTS. FM-10: "hosted" names two independent things - the DATABASE a
# local script writes to directly, and the DEPLOYMENT that only a push
# updates. Gates passing locally say NOTHING about the deployed site. This
# drives the real URL, over the real network, signed in as a real role, so
# "verified on hosted" has exactly one meaning.
#
# It is READ-ONLY: it signs in, navigates, screenshots and times. It clicks no
# action button, so it cannot generate, stage or settle anything.
#
# The password is READ-HOST prompted and never echoed, never passed on the
# command line (argv lands in shell history and the process list), and never
# written to disk. playwright-core is installed for the run and removed
# afterwards, so frontend/package.json is left exactly as it was.
#
# USAGE - paste the whole block:
#   .\scripts\verify_deployed.ps1

param(
    [string]$BaseUrl = 'https://concord-81gy.onrender.com',
    [string]$OutDir  = ''
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot

if (-not $OutDir) {
    $stamp = Get-Date -Format 'yyyy-MM-dd-HHmm'
    $OutDir = Join-Path $env:TEMP "concord-deployed-$stamp"
}

Write-Host "TARGET   : $BaseUrl"
Write-Host "SHOTS    : $OutDir"
Write-Host ""

# --- the deployed build, before anything else ---------------------------
# A content-hashed asset name can only match if the SOURCE matches, so this
# answers "is what I tested what is actually live" without trusting a memory
# of whether a push happened.
$localAsset = $null
$distAssets = Join-Path $root 'frontend\dist\assets'
if (Test-Path $distAssets) {
    $localAsset = (Get-ChildItem $distAssets -Filter 'index-*.js' |
                   Select-Object -First 1).Name
}
try {
    $html = (Invoke-WebRequest -Uri $BaseUrl -UseBasicParsing `
             -TimeoutSec 240).Content
    $live = [regex]::Match($html, 'index-[A-Za-z0-9_-]+\.js').Value
} catch {
    Write-Host "could not reach $BaseUrl : $_"
    exit 2
}
Write-Host "deployed bundle : $live"
Write-Host "local build     : $(if ($localAsset) { $localAsset } else { '(no frontend/dist - run npm run build to compare)' })"
if ($localAsset -and $live -ne $localAsset) {
    Write-Host ""
    Write-Host "MISMATCH - the deployed site is NOT running this checkout's build."
    Write-Host "Either the push has not deployed yet, or local has unbuilt changes."
    Write-Host "Re-run once they agree, or the screenshots below describe other code."
}
Write-Host ""

$user = Read-Host "Concord username (an ACTIVE account on the deployed site)"
$sec  = Read-Host "Password for $user" -AsSecureString
$plain = [System.Runtime.InteropServices.Marshal]::PtrToStringAuto(
    [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec))

Push-Location $root
$installed = $false
try {
    Write-Host ""
    Write-Host "installing playwright-core for this run..."
    Push-Location (Join-Path $root 'frontend')
    npm i -D playwright-core --no-audit --no-fund | Out-Null
    Pop-Location
    $installed = $true

    $env:CONCORD_UI_USER = $user
    $env:CONCORD_UI_PASS = $plain
    Write-Host ""
    node (Join-Path $root 'scripts\deployed_sweep.cjs') $OutDir $BaseUrl
    $code = $LASTEXITCODE
} finally {
    $env:CONCORD_UI_PASS = $null
    $env:CONCORD_UI_USER = $null
    $plain = $null
    if ($installed) {
        Write-Host ""
        Write-Host "removing playwright-core (package.json restored)..."
        Push-Location (Join-Path $root 'frontend')
        npm uninstall playwright-core --no-audit --no-fund | Out-Null
        Pop-Location
    }
    Pop-Location
}

Write-Host ""
Write-Host "screenshots in $OutDir"
exit $code
