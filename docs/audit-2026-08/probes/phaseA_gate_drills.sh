#!/bin/bash
# phaseA_gate_drills.sh - Phase A / A1: prove every preship gate turns RED
# when it should, and GREEN again after restore. (docs/SPRINT_SYSTEM_AUDIT_PLAN.md)
#
# SELF-CONTAINED and SAFE: builds its OWN scratch git worktree of HEAD under
# %TEMP%, junctions the project venv into it, mutates ONLY the scratch copy,
# and removes the worktree at the end. The real working tree is never
# touched. Run from the repo root under git-bash:
#     bash docs/audit-2026-08/probes/phaseA_gate_drills.sh
# Takes ~10 minutes (the behavior gate runs the full 1360-test suite on
# every drill - that is the production preship path, deliberately unshort-
# circuited).
set -u
ROOT="$(pwd)"
if [ ! -f "$ROOT/scripts/preship.py" ]; then
    echo "run me from the repo root"; exit 99
fi
ROOTWIN="$(cygpath -w "$ROOT")"
WT="$(mktemp -d "${TMP:-/tmp}/phaseA_wt_XXXXXX")"
rmdir "$WT"   # git worktree add wants to create it
git worktree add --detach "$WT" HEAD >/dev/null 2>&1 || { echo "worktree add failed"; exit 99; }
WTWIN="$(cygpath -w "$WT")"
powershell -NoProfile -Command \
    "New-Item -ItemType Junction -Path '$WTWIN\.venv' -Target '$ROOTWIN\.venv' | Out-Null"
if [ ! -f "$WT/.venv/Scripts/python.exe" ]; then
    # A sick harness would turn every drill's behavior gate red for the
    # WRONG reason - refuse to drill rather than produce fake evidence.
    echo "venv junction FAILED - aborting (no drill evidence produced)"
    git worktree remove --force "$WT" >/dev/null 2>&1
    exit 99
fi
cleanup () {
    powershell -NoProfile -Command \
        "if (Test-Path '$WTWIN\.venv') { (Get-Item '$WTWIN\.venv').Delete() }" 2>/dev/null
    git worktree remove --force "$WT" >/dev/null 2>&1
}
trap cleanup EXIT
cd "$WT" || exit 99

run_preship () {
    out=$(python scripts/preship.py $1 2>&1)
    rc=$?
    echo "$out" | grep -E "FAIL|summary|PRESHIP|note: behavior"
    echo "preship_exit=$rc"
}
clean_check () {
    s=$(git status --porcelain)
    if [ -z "$s" ]; then echo "RESTORED: git status --porcelain EMPTY (tree == HEAD)"; else echo "RESTORE FAILED: $s"; fi
}

echo "##### DRILL 1: ascii gate RED (non-ASCII byte appended to backend/core/normalize.py)"
printf '# caf\xc3\xa9 non-ascii drill byte\n' >> backend/core/normalize.py
run_preship "--fast"
git checkout -- backend/core/normalize.py; clean_check

echo ""
echo "##### DRILL 2: syntax gate RED (broken def appended to backend/core/normalize.py)"
printf 'def broken(:\n' >> backend/core/normalize.py
run_preship "--fast"
git checkout -- backend/core/normalize.py; clean_check

echo ""
echo "##### DRILL 3: freeze gate RED (one char inside the frozen region) + the --hook exit-2 contract"
sed -i 's/HUNDRED = Decimal(100)/HUNDRED = Decimal(101)/' backend/core/engine.py
run_preship "--fast"
out=$(python scripts/preship.py --fast --hook 2>/dev/null); rc=$?
err=$(python scripts/preship.py --fast --hook 2>&1 >/dev/null | head -4)
echo "hook_exit=$rc"
echo "hook_stderr: $err"
git checkout -- backend/core/engine.py; clean_check

echo ""
echo "##### DRILL 4: behavior gate RED (deliberately failing TestCase appended to backend/core/tests.py)"
cat >> backend/core/tests.py <<'EOF'

from django.test import TestCase as _PhaseADrillTC

class PhaseAGateDrill(_PhaseADrillTC):
    def test_phase_a_deliberate_red(self):
        self.assertTrue(False, 'A1 drill: the behavior gate must surface this')
EOF
run_preship "--fast"
git checkout -- backend/core/tests.py; clean_check

echo ""
echo "##### DRILL 5: audit gate RED (deliberate failing check inserted into scripts/audit.py; FULL preship)"
sed -i "s/^    category_example()$/    category_example()\n    check('phaseA-drill-deliberate-red', False, 'drill')/" scripts/audit.py
run_preship ""
git checkout -- scripts/audit.py; clean_check

echo ""
echo "##### DRILL 6: gate-CRASH path (corrupt scripts/ascii_baseline.json must FAIL, never pass silently)"
printf '{invalid json' > scripts/ascii_baseline.json
run_preship "--fast"
git checkout -- scripts/ascii_baseline.json; clean_check

echo ""
echo "##### FINAL: full preship GREEN-again control on the restored worktree"
run_preship ""
clean_check
echo "##### A1 DRILLS COMPLETE"
