"""Phase E probe E5: prove each calc_runs clobber guard is load-bearing by
NEUTERING it in a scratch copy and showing tests_calc_runs turns RED.

Audit phase E of docs/SPRINT_SYSTEM_AUDIT_PLAN.md. The plan asks: "prove each
guard is load-bearing by neutering it in a scratch copy and showing a test
fails." This copies backend/ to a throwaway dir (NO db.sqlite3 - Django tests
build their own test DB), applies ONE surgical mutation to
core/calc_runs.py's classify()/_recon_posture per drill, and runs
`manage.py test core.tests_calc_runs` from the copy. The real tree is never
touched (the copy is under %TEMP%); only the shared .venv is reused.

Also checks the select_for_update reality on the local sqlite backend (the
row lock the guards' write-time re-check relies on is a NO-OP locally; the
true row lock exists only on Postgres).

Usage:
  .venv\\Scripts\\python docs/audit-2026-08/probes/phaseE_e5_guards.py [scratch_dir]
"""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BACKEND = ROOT / "backend"
VENV_PY = ROOT / ".venv" / "Scripts" / "python.exe"

# Each drill: a label, and a (pattern -> replacement) surgical edit on the
# calc_runs.py source that DISABLES exactly one guard branch. The `expect`
# names the guard whose test must now fail.
DRILLS = [
    ("approved",
     "if record.status == models.CommissionStatus.APPROVED:\n        return SKIP_APPROVED, False",
     "if False and record.status == models.CommissionStatus.APPROVED:\n        return SKIP_APPROVED, False"),
    ("rejected",
     "if record.status == models.CommissionStatus.REJECTED:\n        return SKIP_REJECTED, False",
     "if False and record.status == models.CommissionStatus.REJECTED:\n        return SKIP_REJECTED, False"),
    ("in_chain",
     "if record.current_step:\n        return SKIP_IN_CHAIN, False",
     "if False and record.current_step:\n        return SKIP_IN_CHAIN, False"),
    ("batched",
     "if record.payout_batch_id is not None:\n        return SKIP_BATCHED, False",
     "if False and record.payout_batch_id is not None:\n        return SKIP_BATCHED, False"),
    ("recon_verified (matched item / released hold)",
     "    if verified:\n        return SKIP_RECON_VERIFIED, False",
     "    if False and verified:\n        return SKIP_RECON_VERIFIED, False"),
]


def run_suite(backend_dir):
    """Run core.tests_calc_runs from backend_dir. Return (ok, tail)."""
    env = dict(os.environ, DJANGO_SETTINGS_MODULE="concord.settings",
               PYTHONDONTWRITEBYTECODE="1")
    proc = subprocess.run(
        [str(VENV_PY), "manage.py", "test", "core.tests_calc_runs", "-v1"],
        cwd=str(backend_dir), env=env, capture_output=True, text=True)
    out = (proc.stdout or "") + (proc.stderr or "")
    ok = proc.returncode == 0
    # pull the failing test names + the ran/summary lines
    fails = re.findall(r"(?:FAIL|ERROR): (\w+)", out)
    tail = [ln for ln in out.splitlines()
            if ln.startswith("Ran ") or ln.strip() in ("OK",)
            or ln.startswith("FAILED")]
    return ok, fails, " | ".join(tail)


def main():
    scratch = Path(sys.argv[1]) if len(sys.argv) > 1 else \
        Path(os.environ.get("TEMP", ".")) / "phaseE_e5"
    if scratch.exists():
        shutil.rmtree(scratch, ignore_errors=True)
    scratch.mkdir(parents=True, exist_ok=True)

    # One clean copy of backend (no db, no pyc) - re-mutated per drill.
    src = scratch / "backend"
    shutil.copytree(
        BACKEND, src,
        ignore=shutil.ignore_patterns("db.sqlite3", "__pycache__", "*.pyc"))
    calc = src / "core" / "calc_runs.py"
    original = calc.read_text(encoding="utf-8")

    print("=" * 72)
    print("E5-A  BASELINE (unmutated copy) - the 27 tests must be GREEN")
    print("=" * 72)
    ok, fails, tail = run_suite(src)
    print("  %s  [%s]" % ("GREEN" if ok else "RED", tail))
    if not ok:
        print("  baseline is not green in the copy - aborting")
        return

    print("\n" + "=" * 72)
    print("E5-B  NEUTER EACH GUARD - each mutation must turn the suite RED")
    print("=" * 72)
    for label, pat, repl in DRILLS:
        if pat not in original:
            print("  %-45s PATTERN NOT FOUND (guard code drifted!)" % label)
            continue
        calc.write_text(original.replace(pat, repl, 1), encoding="utf-8")
        ok, fails, tail = run_suite(src)
        verdict = "RED (guard load-bearing)" if not ok else \
            "*** STILL GREEN - guard NOT covered ***"
        print("  neuter %-42s -> %s" % (label, verdict))
        print("       %s   failing: %s" % (tail, ", ".join(sorted(set(fails)))
                                           or "(none)"))
        calc.write_text(original, encoding="utf-8")   # restore for next drill

    print("\n" + "=" * 72)
    print("E5-C  select_for_update on the LOCAL sqlite backend")
    print("=" * 72)
    sys.path.insert(0, str(BACKEND))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "concord.settings")
    import django
    django.setup()
    from django.db import connection
    print("  DB backend: %s" % connection.vendor)
    print("  has_select_for_update = %s"
          % connection.features.has_select_for_update)
    print("  => on sqlite the FOR UPDATE clause is NOT emitted; the calc_runs")
    print("     write-time row lock (calc_runs.py:229 select_for_update) is a")
    print("     silent no-op locally. Serialization comes only from sqlite's")
    print("     whole-DB write lock inside transaction.atomic. The true")
    print("     row-level lock exists ONLY on Postgres (the July-run target).")


if __name__ == "__main__":
    main()
