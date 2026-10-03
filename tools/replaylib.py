"""Replay a recorded game from one bot's point of view, yielding each decision point.

For every action the chosen bot took, yields the `act` message the engine would have sent it,
together with everyone's true hole cards (the replay records them, even for folded hands) and
the action it actually took. The Brain passed in is fed all hooks, so its stats are the ones it
would have had at that moment.
"""
import json


def iter_decisions(path, bot, brain):
    hands = json.load(open(path))["hands"]
    n = len(hands[0]["seat_map"])
    brain.on_match_start({"player": bot, "num_players": n, "num_hands": len(hands), "blinds": [1, 2]})
    for h in hands:
        sm = h["seat_map"]
        me = sm.index(bot)
        stacks_total = 200
        contrib = [0] * n
        sb_seat, bb_seat = (1 % n, 2 % n) if n > 2 else (0, 1)
        contrib[sb_seat], contrib[bb_seat] = 1, 2
        street_bets = [0] * n
        street_bets[sb_seat], street_bets[bb_seat] = 1, 2
        folded = [False] * n
        history = []
        cur, inc, street, board = 2, 2, "preflop", []
        brain.on_hand_start({"hand": h["hand"], "seat": me, "button": 0, "stacks": [stacks_total] * n,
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
                    live = [stacks_total - c for c in contrib]
                    to_call = min(cur - street_bets[s], live[s])
                    others = sum(1 for t in range(n) if t != s and not folded[t] and live[t] > 0)
                    m = {"type": "act", "hand": h["hand"], "seat": s, "street": street, "board": list(board),
                         "hole": h["holes"][str(me)], "pot": sum(contrib), "to_call": to_call,
                         "min_raise_to": min(cur + inc if cur else 2, live[s] + street_bets[s]),
                         "max_raise_to": live[s] + street_bets[s], "can_raise": others > 0 and live[s] > to_call,
                         "stacks": live, "street_bets": list(street_bets), "folded": list(folded),
                         "button": 0, "history": [list(x) for x in history], "clock_ms": 30000, "players": sm}
                    yield h, m, e, h["holes"]
                brain.on_action(ev)
                history.append([street, s, e["action"], e["amount"] if e["action"] in ("raise", "call") else 0])
                if e["action"] == "fold":
                    folded[s] = True
                elif e["action"] == "call":
                    contrib[s] += e["amount"]
                    street_bets[s] += e["amount"]
                elif e["action"] == "raise":
                    contrib[s] += e["amount"] - street_bets[s]
                    inc = max(inc, e["amount"] - cur)
                    cur = e["amount"]
                    street_bets[s] = e["amount"]
            elif e["type"] == "hand_end":
                brain.on_hand_end(ev)
