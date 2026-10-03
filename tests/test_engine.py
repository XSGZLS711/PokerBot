import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "bot"))
import numpy as np
from brain.cards import parse_all
from brain.engine import build_pool, simulate, showdown_share

rng = np.random.default_rng(3)

def run(hero, board, k, keep=1.0, lo=0.0, hi=1.0, n=3000):
    hero = parse_all(hero); board = parse_all(board)
    t0 = time.perf_counter()
    pools = [build_pool(rng, hero + board, board, lo, hi, keep) for _ in range(k)]
    t1 = time.perf_counter()
    sim = simulate(rng, hero, board, pools, n)
    share = showdown_share(sim.hero, sim.opp, np.ones_like(sim.opp, dtype=bool))
    t2 = time.perf_counter()
    return share.mean(), (t1 - t0) * 1000, (t2 - t1) * 1000, sim.n

print("AA vs 3 random preflop  (table says 0.641):", run(["As", "Ah"], [], 3))
print("72o vs 3 random preflop (table ~0.14)    :", run(["7s", "2d"], [], 3))
print("AKs vs 1 random, flop K72 :", run(["As", "Ks"], ["Kd", "7h", "2c"], 1))
print("flop, 3 opps, range top 30%, keep 50%    :", run(["Qs", "Jd"], ["Kd", "Th", "2c"], 3, keep=0.5, lo=0, hi=0.3))
print("turn, 2 opps                             :", run(["Qs", "Jd"], ["Kd", "Th", "2c", "9s"], 2, keep=0.5))
print("river, 1 opp                             :", run(["Qs", "Jd"], ["Kd", "Th", "2c", "9s", "3h"], 1, keep=0.4))
