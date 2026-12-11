#!/bin/bash
# The three solved games whose period starts beyond 2^24, computed past the end of the
# preperiod (Flammenkamp: .054 pre 193,235,616 p 10,015,179; .104 pre 197,769,598
# p 11,770,282; .454 pre 160,949,019 p 60,620,715).  Waits for compute_all.sh.
cd "$(dirname "$0")"
while ! grep -q "^done" data/compute.log; do sleep 30; done
for a in ".054 250000000" ".104 250000000" ".454 400000000"; do
  set -- $a
  [ -s data/long_$1.npy ] || ./compute_game $1 $2 data/long_$1.npy rare
done >> data/compute_long.log 2>&1
echo done >> data/compute_long.log
