"""Check the numpy evaluator orders hands exactly like the reference engine."""
import os, sys, random, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "bot"))
import numpy as np
from macpoker.evaluator import evaluate as ref_eval
from brain.evalnp import evaluate

rng = random.Random(1)
for n in (5, 6, 7):
    hands = [rng.sample(range(52), n) for _ in range(40000)]
    ours = evaluate(np.array(hands))
    ref = [ref_eval(h) for h in hands]
    # same category and same relative order => rank-compare via sorting
    order_ref = sorted(range(len(hands)), key=lambda i: ref[i])
    bad = 0
    # walk sorted-by-ref list: ours must be non-decreasing, equal iff ref equal
    for a, b in zip(order_ref, order_ref[1:]):
        if ref[a] == ref[b]:
            bad += ours[a] != ours[b]
        else:
            bad += ours[a] >= ours[b]
    print(f"n={n}: {len(hands)} hands, order mismatches: {bad}")
    assert bad == 0

big = np.array([rng.sample(range(52), 7) for _ in range(20000)])
t = time.perf_counter(); evaluate(big); dt = time.perf_counter() - t
print(f"20000 x 7-card evals: {dt*1000:.1f} ms  ({dt/20000*1e6:.2f} us each)")
