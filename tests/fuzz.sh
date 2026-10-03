#!/bin/sh
# Play the bot at odd table sizes / stack depths and make sure nothing errors.
cd "$(dirname "$0")/.."
fail=0
for n in 2 3 4 5 6 7 9; do
  seats="bot/main.py"
  i=1
  while [ $i -lt $n ]; do
    case $((i % 4)) in 0) b=house:call;; 1) b=house:random;; 2) b=house:allin;; 3) b=opponents/lag.py;; esac
    seats="$seats $b"; i=$((i+1))
  done
  for stack in 200 40 7; do
    out=$(.venv/bin/macpoker play $seats --deals 40 --stack $stack --seed fz$n 2>&1)
    if echo "$out" | grep -qE "brain error|hook error|Traceback|TLE|RTE|PV"; then
      echo "FAIL n=$n stack=$stack"; echo "$out" | grep -E "error|Traceback|TLE|RTE|PV" | head -5; fail=1
    else
      echo "ok   n=$n stack=$stack"
    fi
  done
done
exit $fail
