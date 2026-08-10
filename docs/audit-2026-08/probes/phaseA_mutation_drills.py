#!/usr/bin/env python
"""phaseA_mutation_drills.py - Phase A / A2: sampled mutation kill-rate.

Answers, dynamically, the question A2 asks about the 1360-test suite: if a
money-path module silently regressed, would ANY test fail? Eight targeted
mutations across eight modules OUTSIDE the frozen engine region (the freeze
drill covers inside): each one is applied to a SCRATCH git worktree of HEAD
(never the real tree), the full suite is run, the failing tests are named,
and the file is restored (proven byte-identical via git status).

A mutation SURVIVING (suite green) is itself a finding: no test pins that
behaviour. Run from the repo root:
    python docs/audit-2026-08/probes/phaseA_mutation_drills.py
Takes ~12 minutes (8 full-suite runs through the project venv).

SELF-CONTAINED and SAFE: the worktree lives under %TEMP% and is removed at
the end; the project venv is junction-linked into it (Windows mklink /J,
no admin needed) so the suite runs exactly as the behavior gate does.
"""
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile

_PROBES = os.path.dirname(os.path.abspath(__file__))       # probes/
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(_PROBES)))  # repo root

MUTATIONS = [
    ('M1 normalize: unrecognised transaction type guessed into FRESH',
     'backend/core/normalize.py',
     'return _TRANSACTION_MAP.get(key)',
     'return _TRANSACTION_MAP.get(key, TRANSACTION_FRESH)'),
    ('M2 rate_resolver: multi-cell AMBIGUOUS hold neutered (first cell wins)',
     'backend/core/rate_resolver.py',
     '    if len(top_cells) > 1:',
     '    if len(top_cells) > 999999:'),
    ('M3 payout_holds: held_gross doubled (gross identity broken)',
     'backend/core/payout_holds.py',
     '    held_gross = g - paid_gross',
     '    held_gross = (g - paid_gross) * 2'),
    ('M4 approvals: same-actor guard blinded (prior_step_approval -> None)',
     'backend/core/approvals.py',
     '    idx = _step_index(record.current_step)',
     '    return None\n    idx = _step_index(record.current_step)'),
    ('M5 recon: premium mismatch always reports matched',
     'backend/core/recon.py',
     '    premium_matched = (abs(premium_variance) <= tolerance)',
     '    premium_matched = True'),
    ('M6 ingestion: money differences invisible to duplicate/conflict sigs',
     'backend/core/ingestion.py',
     'def _sig_money(value):',
     "def _sig_money(value):\n    return 'MUTATED'"),
    ('M7 calc_runs: APPROVED clobber guard neutered',
     'backend/core/calc_runs.py',
     '    if record.status == models.CommissionStatus.APPROVED:\n'
     '        return SKIP_APPROVED, False',
     '    if False:\n'
     '        return SKIP_APPROVED, False'),
    ('M8 invoices: rounding-adjustment LOUD bound loosened x1000',
     'backend/core/invoices.py',
     "    bound = Decimal('0.01') * row_count",
     "    bound = Decimal('10.00') * row_count"),
]


def sh(args, cwd):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True)


def main():
    try:
        sys.stdout.reconfigure(errors='replace')
    except Exception:
        pass
    if not os.path.exists(os.path.join(ROOT, 'scripts', 'preship.py')):
        print('cannot locate repo root from probe location')
        return 99
    wt = tempfile.mkdtemp(prefix='phaseA_mut_wt_')
    os.rmdir(wt)   # git worktree add creates it
    r = sh(['git', 'worktree', 'add', '--detach', wt, 'HEAD'], cwd=ROOT)
    if r.returncode != 0:
        print('worktree add failed: %s' % (r.stderr or r.stdout))
        return 99
    venv_link = os.path.join(wt, '.venv')
    sh(['powershell', '-NoProfile', '-Command',
        "New-Item -ItemType Junction -Path '%s' -Target '%s' | Out-Null"
        % (venv_link, os.path.join(ROOT, '.venv'))], cwd=ROOT)
    venv_py = os.path.join(venv_link, 'Scripts', 'python.exe')
    backend = os.path.join(wt, 'backend')
    killed = survived = 0
    try:
        if not os.path.exists(venv_py):
            print('venv junction failed - cannot run the suite')
            return 99
        for title, rel, old, new in MUTATIONS:
            path = os.path.join(wt, rel)
            src = io.open(path, encoding='utf-8', newline='').read()
            print('\n##### %s' % title)
            if src.count(old) != 1:
                print('SKIP: anchor not unique (%d) in %s'
                      % (src.count(old), rel))
                continue
            io.open(path, 'w', encoding='utf-8', newline='').write(
                src.replace(old, new))
            r = sh([venv_py, 'manage.py', 'test', '--noinput', '-v', '1'],
                   cwd=backend)
            out = (r.stdout or '') + (r.stderr or '')
            ran = re.search(r'^Ran (\d+) tests', out, re.M)
            fails = re.search(r'FAILED \(([^)]*)\)', out)
            print('  suite exit=%d | %s | %s'
                  % (r.returncode, ran.group(0) if ran else 'NO Ran-line',
                     fails.group(0) if fails else
                     ('OK' if r.returncode == 0 else '?')))
            if r.returncode == 0:
                survived += 1
                print('  >>> MUTANT SURVIVED - no test pins this behaviour')
            else:
                killed += 1
                for nm in re.findall(r'^(?:FAIL|ERROR): (\S+ \(\S+\))',
                                     out, re.M)[:8]:
                    print('    killed-by: %s' % nm)
            sh(['git', 'checkout', '--', rel], cwd=wt)
            residue = sh(['git', 'status', '--porcelain'], cwd=wt).stdout
            print('  restored: %s'
                  % ('CLEAN' if not residue.strip() else residue.strip()))
            if residue.strip():
                print('ABORT: restore failed')
                return 1
        print('\n##### MUTATION SUMMARY: %d killed / %d survived / %d total'
              % (killed, survived, killed + survived))
        return 0 if survived == 0 else 1
    finally:
        sh(['cmd', '/c', 'rmdir', venv_link], cwd=ROOT)
        sh(['git', 'worktree', 'remove', '--force', wt], cwd=ROOT)
        shutil.rmtree(wt, ignore_errors=True)


if __name__ == '__main__':
    sys.exit(main())
