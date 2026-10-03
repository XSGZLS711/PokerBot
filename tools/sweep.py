"""Compare parameter settings on the evaluation suite (paired: same decks every run).

    .venv/bin/python tools/sweep.py "keep_repeat=0.5" "keep_repeat=0.7,check_cap=0" ...

Each argument is one complete setting (comma separated key=val pairs, passed as
POKERBOT_TUNE); the shipped defaults are run first as the baseline. Runs use a
frozen copy of bot/ so edits made while a sweep is running do not leak in.
Environment: SWEEP_TABLES (default A,B,C,E,H,K,L,M), SWEEP_SEEDS (default 40).
"""
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
TABLES = os.environ.get("SWEEP_TABLES", "A,B,C,E,H,K,L,M")
SEEDS = os.environ.get("SWEEP_SEEDS", "40")


def run(frozen, tune):
    env = dict(os.environ, POKERBOT_TUNE=tune)
    out = subprocess.run(
        [sys.executable, os.path.join(ROOT, "tools", "suite.py"), "--bot", os.path.join(frozen, "main.py"),
         "--seeds", SEEDS, "--only", TABLES],
        capture_output=True, text=True, env=env, cwd=ROOT).stdout
    per = {}
    for line in out.splitlines():
        m = re.match(r"^([A-R]) \S+\s+(-?\d+)\s+\d+\s+([\d.]+)", line)
        if m:
            per[m.group(1)] = (int(m.group(2)), float(m.group(3)))
    avg = [l for l in out.splitlines() if l.startswith("AVERAGE")][0].split()
    return float(avg[1]), float(avg[2]), per


def main():
    frozen = os.path.join(ROOT, "snapshots", "sweep_frozen")
    shutil.rmtree(frozen, ignore_errors=True)
    shutil.copytree(os.path.join(ROOT, "bot"), frozen, ignore=shutil.ignore_patterns("__pycache__"))
    base_mbb, base_pts, base_per = run(frozen, "")
    cols = "  ".join(f"{k}{v[0]:>6}" for k, v in base_per.items())
    print(f"{'baseline':<34}mbb {base_mbb:6.0f}        pts {base_pts:.3f}        {cols}", flush=True)
    for tune in sys.argv[1:]:
        mbb, pts, per = run(frozen, tune)
        cols = "  ".join(f"{k}{per[k][0] - base_per[k][0]:>+6}" for k in per if k in base_per)
        print(f"{tune:<34}mbb {mbb:6.0f} ({mbb - base_mbb:+4.0f}) pts {pts:.3f} ({pts - base_pts:+.3f})  {cols}", flush=True)


if __name__ == "__main__":
    main()
