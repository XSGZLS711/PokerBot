"""Run the bot against a fixed set of table compositions and summarise.

    .venv/bin/python tools/suite.py [--seeds 60] [--bot bot/main.py] [--only A,C]

For every table the bot sits with the listed opponents; we print its mbb/hand
(+- standard error over seeds) and its average game points (n = best, 1 = worst).
Compare two versions by pointing --bot at each (copy bot/ to a snapshot first).
"""
import argparse
import math
import multiprocessing as mp
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bench import run_seed  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
O = lambda n: os.path.join(ROOT, "opponents", n + ".py")  # noqa: E731

TABLES = {
    "A mixed-5": [O("tag"), O("lag"), O("station"), O("nit")],
    "B aggro-5": [O("tag"), O("lag"), O("maniac"), O("equitybot")],
    "C eq-heavy-5": [O("equitybot"), O("equitybot"), O("tag"), O("station")],
    "D mixed-6": [O("tag"), O("lag"), O("equitybot"), O("nit"), O("station")],
    "E solid-4": [O("tag"), O("lag"), O("equitybot")],
    "F weak-5": ["house:call", "house:random", "house:allin", O("station")],
    "G tags-5": [O("tag")] * 4,
    "H chart-5": [O("chartbot"), O("eqaggr"), O("limper"), O("bluffer")],
    "I passive-5": [O("limper"), O("station"), O("nit"), O("chartbot")],
    "K quirky-5": [O("minraiser"), O("donker"), O("trapper"), O("fitfold")],
    "L shove-5": [O("shover"), O("fitfold"), O("trapper"), O("donker")],
    "M equity-5": [O("equitybot"), O("equitybot"), O("eqaggr"), O("eqaggr")],
    "N field-8": [O("supernit"), O("supernit"), O("nit"), O("maniac100"), O("limper"), O("tag"), O("chartbot")],
    "O field-8b": [O("supernit"), O("tag"), O("maniac100"), O("lag"), O("limper"), O("eqaggr"), O("nit")],
    "P real-8": [O("tag"), O("tag"), O("tag"), O("tag"), O("chartbot"), O("chartbot"), O("supernit")],
    "Q clone-8": [O("field_std")] * 4 + [O("field_tight")] * 2 + [O("field_loose")],
    "R clone-5": [O("field_std"), O("field_std"), O("field_tight"), O("field_loose")],
    "S top-bot-8": [O("jongwonlike"), O("field_std"), O("field_std"), O("field_std"), O("field_tight"), O("field_tight"), O("field_loose")],
    "T ladder-8": [O("bot_radishv2"), O("bot_tungbot"), O("bot_jongwon"), O("bot_merch_where"), O("bot_dan_negreanu_o"), O("bot_catherine"), O("bot_the_GOON")],
    "U ladder-8b": [O("bot_guaguanco"), O("bot_Phil_Ivey_GOAT"), O("bot_jongwon"), O("bot_radishv2"), O("bot_catherine"), O("bot_tungbot"), O("bot_dan_negreanu_o")],
    "J wild-6": [O("maniac"), O("bluffer"), O("eqaggr"), O("lag"), "house:random"],
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bot", default=os.path.join(ROOT, "bot", "main.py"))
    ap.add_argument("--seeds", type=int, default=60)
    ap.add_argument("--deals", type=int, default=100)
    ap.add_argument("--only", default="")
    ap.add_argument("--procs", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    a = ap.parse_args()
    bot = os.path.abspath(a.bot)
    only = set(x.strip() for x in a.only.split(",") if x.strip())

    t0 = time.time()
    total_pts, total_mbb, count = 0.0, 0.0, 0
    print(f"{'table':<16}{'mbb/hand':>10}{'+-se':>7}{'avg pts':>9}{'/n':>5}")
    with mp.Pool(a.procs) as pool:
        for name, opps in TABLES.items():
            if only and name.split()[0] not in only:
                continue
            specs = [bot] + opps
            n = len(specs)
            out = pool.map(run_seed, [(specs, s, a.deals) for s in range(1, a.seeds + 1)], chunksize=2)
            per = [o[0][0] / 2 / (a.deals * n) * 1000 for o in out]
            mean = sum(per) / len(per)
            se = math.sqrt(sum((x - mean) ** 2 for x in per) / max(1, len(per) - 1) / len(per))
            pts = sum(o[1][0] for o in out) / (len(out) * n)
            bad = [v for o in out for (b, _, v) in o[2] if b == 0]
            flag = f"  !! {len(bad)} non-OK verdicts" if bad else ""
            print(f"{name:<16}{mean:>10.0f}{se:>7.0f}{pts:>9.2f}{n:>5}{flag}")
            total_pts += pts / n
            total_mbb += mean
            count += 1
    print(f"{'AVERAGE':<16}{total_mbb / count:>10.0f}{'':>7}{total_pts / count:>9.3f} (fraction of max)   [{time.time() - t0:.0f}s]")


if __name__ == "__main__":
    main()
