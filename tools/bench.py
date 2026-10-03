"""Run many duplicate sets between bots and summarise the results.

    .venv/bin/python tools/bench.py bot/main.py opponents/tag.py opponents/lag.py \
        house:call opponents/station.py --seeds 30 --deals 100

Each seed is one tournament-style set: one game per seat, same decks, seats
shifted per game. We report total chips, mbb/hand (milli-big-blinds per hand),
the average game points (1st of n = n points ... last = 1, ties share) and a
standard error over seeds so you can tell signal from luck.
"""
import argparse
import math
import multiprocessing as mp
import os
import sys
import time

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def run_seed(args):
    specs, seed, deals = args
    from macpoker.cli import resolve_bot
    from macpoker.match import MatchConfig, play_set
    from macpoker.transport import InProcessTransport

    cfg = MatchConfig(seats=len(specs), deals=deals, seed=str(seed))
    results = play_set(cfg, lambda k: [InProcessTransport(resolve_bot(s), name=s) for s in specs])
    chips = [sum(r.chips[b] for r in results) for b in range(len(specs))]
    points = [0.0] * len(specs)
    bad = []
    n = len(specs)
    for r in results:
        order = sorted(range(n), key=lambda b: -r.chips[b])
        i = 0
        while i < n:  # ties share the average of the places they cover
            j = i
            while j + 1 < n and r.chips[order[j + 1]] == r.chips[order[i]]:
                j += 1
            share = sum(n - p for p in range(i, j + 1)) / (j - i + 1)
            for p in range(i, j + 1):
                points[order[p]] += share
            i = j + 1
        for b, verdict in enumerate(r.verdicts):
            if verdict != "OK":
                bad.append((b, seed, verdict))
    return chips, points, bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("bots", nargs="+")
    ap.add_argument("--seeds", type=int, default=20)
    ap.add_argument("--first-seed", type=int, default=1)
    ap.add_argument("--deals", type=int, default=100)
    ap.add_argument("--procs", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    a = ap.parse_args()

    specs = [s if s.startswith("house:") else os.path.abspath(s) for s in a.bots]
    jobs = [(specs, seed, a.deals) for seed in range(a.first_seed, a.first_seed + a.seeds)]
    t0 = time.time()
    with mp.Pool(a.procs) as pool:
        out = pool.map(run_seed, jobs, chunksize=1)
    n = len(specs)
    hands_per_set = a.deals * n
    print(f"{a.seeds} sets x {n} games x {a.deals} hands  ({time.time() - t0:.0f}s)\n")
    print(f"{'bot':<24}{'chips':>9}{'mbb/hand':>10}{'+-se':>8}{'avg pts':>9}")
    rows = []
    for b in range(n):
        per_seed = [o[0][b] / 2 / hands_per_set * 1000 for o in out]  # mbb/hand per set
        mean = sum(per_seed) / len(per_seed)
        sd = math.sqrt(sum((x - mean) ** 2 for x in per_seed) / max(1, len(per_seed) - 1))
        pts = sum(o[1][b] for o in out) / (len(out) * n)
        rows.append((mean, os.path.basename(specs[b]), sum(o[0][b] for o in out), sd / math.sqrt(len(per_seed)), pts))
    for mean, name, chips, se, pts in sorted(rows, reverse=True):
        print(f"{name:<24}{chips:>+9}{mean:>10.0f}{se:>8.0f}{pts:>9.2f}")
    bad = [x for o in out for x in o[2]]
    if bad:
        print("\nnon-OK verdicts:", [(os.path.basename(specs[b]), s, v) for b, s, v in bad][:10])


if __name__ == "__main__":
    main()
