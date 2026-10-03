"""Feed a real game replay through the Brain and show its decisions at one bot's turns.

    POKERBOT_DEBUG=1 .venv/bin/python tools/replay_brain.py data/replays/x.json --bot 6 [--hand 48] [--bot-dir bot]

The Brain sees exactly the messages the engine would send that bot (hello, hand_start, every
action, streets, hand_end) and is asked to act where the real bot acted. Randomness and code
version differences mean it won't always match the original choice - the point is to see *why*
the current code decides what it decides on real opponents' behaviour.
"""
import argparse
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--bot", type=int, required=True)
    ap.add_argument("--hand", type=int, default=None)
    ap.add_argument("--bot-dir", default=os.path.join(ROOT, "bot"))
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    sys.path.insert(0, a.bot_dir)
    from brain.policy import Brain

    hands = json.load(open(a.path))["hands"]
    n = len(hands[0]["seat_map"])
    brain = Brain(seed=7)
    brain.on_match_start({"player": a.bot, "num_players": n, "num_hands": len(hands), "blinds": [1, 2]})
    same = diff = 0
    for h in hands:
        sm = h["seat_map"]
        me = sm.index(a.bot)
        show = a.hand is None or a.hand == h["hand"]
        stacks = [200] * n
        contrib = [0] * n
        sb_seat, bb_seat = (1 % n, 2 % n) if n > 2 else (0, 1)
        contrib[sb_seat], contrib[bb_seat] = 1, 2
        street_bets = [0] * n
        street_bets[sb_seat], street_bets[bb_seat] = 1, 2
        folded = [False] * n
        history = []
        cur, inc, street = 2, 2, "preflop"
        board = []
        brain.on_hand_start({"hand": h["hand"], "seat": me, "button": 0, "stacks": [200] * n,
                             "hole": h["holes"][str(me)], "players": sm})
        for e in h["events"]:
            ev = dict(e, players=sm)
            if e["type"] == "street":
                street, board = e["street"], e["board"]
                street_bets, cur, inc = [0] * n, 0, 2
                brain.on_street(ev)
            elif e["type"] == "action":
                s = e["seat"]
                if s == me:
                    live_stacks = [200 - c for c in contrib]
                    to_call = min(cur - street_bets[s], live_stacks[s])
                    others_can_act = sum(1 for t in range(n) if t != s and not folded[t] and live_stacks[t] > 0)
                    m = {"type": "act", "hand": h["hand"], "seat": s, "street": street, "board": board,
                         "hole": h["holes"][str(me)], "pot": sum(contrib), "to_call": to_call,
                         "min_raise_to": min(cur + inc if cur else 2, live_stacks[s] + street_bets[s]),
                         "max_raise_to": live_stacks[s] + street_bets[s],
                         "can_raise": others_can_act > 0 and live_stacks[s] > to_call,
                         "stacks": live_stacks, "street_bets": list(street_bets), "folded": list(folded),
                         "button": 0, "history": [list(x) for x in history], "clock_ms": 30000, "players": sm}
                    if show:
                        print(f"\n--- hand {h['hand']} {street} board={' '.join(board)} hole={' '.join(m['hole'])} "
                              f"pot={m['pot']} to_call={to_call}")
                    choice = brain.act(m)
                    actual = (e["action"], e["amount"])
                    ok = choice[0] == e["action"] or (choice[0] == "check" and e["action"] == "check")
                    same, diff = (same + 1, diff) if ok else (same, diff + 1)
                    if show:
                        print(f"    replay brain -> {choice}    real bot did -> {actual}   {'same' if ok else 'DIFFERENT'}")
                brain.on_action(ev)
                history.append([street, s, e["action"], e["amount"] if e["action"] in ("raise", "call") else 0])
                if e["action"] == "fold":
                    folded[s] = True
                elif e["action"] == "call":
                    contrib[s] += e["amount"]
                    street_bets[s] += e["amount"]
                elif e["action"] == "raise":
                    add = e["amount"] - street_bets[s]
                    contrib[s] += add
                    inc = max(inc, e["amount"] - cur)
                    cur = e["amount"]
                    street_bets[s] = e["amount"]
            elif e["type"] == "hand_end":
                brain.on_hand_end(ev)
    print(f"\nagreed with the real bot on {same} of {same + diff} decisions")


if __name__ == "__main__":
    main()
