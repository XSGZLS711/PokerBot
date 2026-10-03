"""Stress the evaluator on rare hand types (few distinct ranks / one suit / runs)."""
import os, sys, random
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "bot"))
import numpy as np
from macpoker.evaluator import evaluate as ref_eval
from brain.evalnp import evaluate

rng = random.Random(7)
def gen(kind):
    if kind == "fewranks":      # draws from 4 ranks -> quads / full houses / two trips
        ranks = rng.sample(range(13), 4)
        pool = [r + 13 * s for r in ranks for s in range(4)]
    elif kind == "onesuit":     # mostly one suit -> flushes / straight flushes
        s = rng.randrange(4)
        pool = [r + 13 * s for r in range(13)] + rng.sample(range(52), 4)
        pool = list(dict.fromkeys(pool))
    else:                       # a run of 6 consecutive ranks (+ wheel wraps)
        lo = rng.randrange(-1, 8)
        rs = [(lo + i) % 13 for i in range(6)]
        pool = [r + 13 * s for r in rs for s in range(4)]
    return rng.sample(pool, 7)

cats = {}
for kind in ("fewranks", "onesuit", "run"):
    hands = [gen(kind) for _ in range(30000)]
    ours = evaluate(np.array(hands))
    ref = [ref_eval(h) for h in hands]
    for r in ref: cats[r[0]] = cats.get(r[0], 0) + 1
    order = sorted(range(len(hands)), key=lambda i: ref[i])
    bad = sum((ours[a] != ours[b]) if ref[a] == ref[b] else (ours[a] >= ours[b])
              for a, b in zip(order, order[1:]))
    print(kind, "mismatches:", bad)
    assert bad == 0
print("category coverage (0=high..8=straight flush):", dict(sorted(cats.items())))
