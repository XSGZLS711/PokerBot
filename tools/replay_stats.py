"""Per-bot behaviour statistics from one or more downloaded game replays.

    .venv/bin/python tools/replay_stats.py data/replays/*.json --names "a,b,c,..."

A replay is {"hands": [...]} as saved from the site (same layout as `macpoker play --history`).
Bot index = position in the --names list = seat at hand 0.
"""
import argparse
import json
from collections import defaultdict


def analyse(paths, names):
    n = len(names)
    st = [defaultdict(float) for _ in range(n)]
    for path in paths:
        for h in json.load(open(path))["hands"]:
            sm = h["seat_map"]
            evs = [e for e in h["events"] if e["type"] == "action"]
            pre = [e for e in evs if e["street"] == "preflop"]
            raises = 0
            seen = set()
            vp, pf = set(), set()
            for e in pre:
                b = sm[e["seat"]]
                seen.add(b)
                if raises == 0:
                    if e["action"] == "raise":
                        st[b]["open_raise"] += 1
                        st[b]["open_size_sum"] += e["amount"]
                    st[b]["open_opp"] += 1
                else:
                    st[b]["vs_raise_opp"] += 1
                    st[b]["vs_raise_" + e["action"]] += 1
                if e["action"] in ("call", "raise"):
                    vp.add(b)
                if e["action"] == "raise":
                    pf.add(b)
                    raises += 1
            for b in range(n):
                st[b]["hands"] += 1
            for b in vp:
                st[b]["vpip"] += 1
            for b in pf:
                st[b]["pfr"] += 1
            facing = {}
            street_bet = {}
            cur = None
            for e in evs:
                if e["street"] == "preflop":
                    continue
                b = sm[e["seat"]]
                if e["street"] != cur:
                    cur, street_bet = e["street"], False
                if street_bet:
                    st[b]["post_vsbet_opp"] += 1
                    st[b]["post_vsbet_" + e["action"]] += 1
                else:
                    st[b]["post_bet_opp"] += 1
                    if e["action"] == "raise":
                        st[b]["post_bet"] += 1
                if e["action"] == "raise":
                    street_bet = True
            for b, d in enumerate(h["deltas_by_bot"]):
                st[b]["chips"] += d
            if h["events"][-1].get("revealed"):
                for s in h["events"][-1]["revealed"]:
                    st[sm[int(s)]]["showdowns"] += 1
    return st


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--names", required=True)
    a = ap.parse_args()
    names = [x.strip() for x in a.names.split(",")]
    st = analyse(a.paths, names)
    pc = lambda x, y: f"{100 * x / y:4.0f}%" if y else "  n/a"  # noqa: E731
    print(f"{'bot':<30}{'chips':>7}{'VPIP':>6}{'PFR':>6}{'open%':>7}{'open sz':>8}{'foldVsR':>8}{'3bet%':>7}"
          f"{'bet%':>6}{'foldVsBet':>10}{'raiseVsBet':>11}{'SD':>4}")
    for b, nm in enumerate(names):
        s = st[b]
        osz = s["open_size_sum"] / s["open_raise"] if s["open_raise"] else 0
        print(f"{nm:<30}{s['chips']:>+7.0f}{pc(s['vpip'], s['hands']):>6}{pc(s['pfr'], s['hands']):>6}"
              f"{pc(s['open_raise'], s['open_opp']):>7}{osz:>8.1f}{pc(s['vs_raise_fold'], s['vs_raise_opp']):>8}"
              f"{pc(s['vs_raise_raise'], s['vs_raise_opp']):>7}{pc(s['post_bet'], s['post_bet_opp']):>6}"
              f"{pc(s['post_vsbet_fold'], s['post_vsbet_opp']):>10}{pc(s['post_vsbet_raise'], s['post_vsbet_opp']):>11}{s['showdowns']:>4.0f}")


if __name__ == "__main__":
    main()
