#!/bin/bash
# Values of every game in games.py: N = 2^24 with the rare-value method (60 s limit),
# else 2^20 (blocked); open games with the blocked method at 2^20.  Log: data/compute.log
cd "$(dirname "$0")"
python3 games.py >/dev/null
python3 -c "import games;[print(v['code'],v['group']) for v in games.games().values()]" | while read code grp; do
  f=data/g_${code}.npy
  [ -s "$f" ] && continue
  if [ "$grp" = open ]; then
    timeout 900 ./compute_game "$code" 1048576 "$f" blocked || echo "$code FAILED" ;
  else
    timeout 60 ./compute_game "$code" 16777216 "$f" rare || { rm -f "$f"; timeout 900 ./compute_game "$code" 1048576 "$f" blocked || echo "$code FAILED"; }
  fi
done >> data/compute.log 2>&1
echo done >> data/compute.log
