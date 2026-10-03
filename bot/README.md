# Poker bot – strategy overview

Entry for the MAC Poker Bot Tournament. Pure Python 3 + numpy; no network, no files,
no threads or processes, no AI/LLM calls. All computation happens inside `act()` and
the observer hooks (`on_match_start`, `on_hand_start`, `on_action`, `on_street`,
`on_hand_end`, `on_match_end`).

## Layout

- `main.py` – adapts the macpoker SDK to the `brain` package.
- `brain/policy.py` – `Brain`: per-decision orchestration, clock management, safe fallbacks.
- `brain/tracker.py` – opponent statistics from the public action stream, keyed by player id.
- `brain/oppranges.py` – converts statistics + this hand's actions into a range per opponent.
- `brain/engine.py` – Monte Carlo: range pools, dealing, showdown scoring.
- `brain/evalnp.py` – vectorised 7-card hand evaluator (numpy).
- `brain/decide.py` – expected value of fold / call / raise sizes.
- `brain/preflop.py`, `brain/postflop.py` – street logic.
- `brain/ranges.py`, `brain/preflop_data.py`, `brain/cards.py` – starting-hand strength tables and card helpers.
- `brain/params.py` – every tunable constant.

## How it plays

1. **Learn the table.** Each opponent keeps running frequencies (how often they open, 3-bet,
   bet when checked to, fold to bets). Rates start at what typical bots do and move as
   evidence arrives, so every game begins with sensible priors and adapts within the game.
2. **Read ranges.** An opponent's holdings are modelled from their preflop line and each
   later action (stronger for big bets, capped when a habitual bettor checks), then sampled.
3. **Price the decision.** Thousands of simulated showdowns give our equity against those
   ranges. Calling is valued by pot odds; betting adds the chance each opponent folds (weakest
   hands first). Because fold rates are estimates, a raise must still pay under a pessimistic
   version of them, and pure bluffs need a larger edge.
4. **Preflop.** Opening ranges depend on position and widen when the table folds a lot;
   facing raises we 3-bet/call in proportion to the raiser's range, and re-raise a 3-bet only
   with premium hands.

The bot spends well under one second of its 40-second clock per game and falls back to a
trivial legal action if anything unexpected happens.
