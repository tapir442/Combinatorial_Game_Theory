#!/bin/bash
# Misère quotients of the games in games.py with Siegel's MisereSolver (CGSuite 2.x jar):
# solved games with a 600 s limit, the others with 120 s; JOBS at a time (default 2), at nice 19.  Output:
# data/misere/<code>.txt (full solver output); summary: misere.py.
cd "$(dirname "$0")"
CP="$(ls ~/CGSuite/CGSuite/modules/ext/*.jar | tr '\n' ':')"
python3 -c "import games;[print(v['code'],v['group']) for v in games.games().values()]" |
while read code grp; do
  [ "$code" = grundy ] && continue          # not an octal code
  [ -s "data/misere/$code.txt" ] && continue
  t=120; [ "$grp" = solved ] && t=600
  c=$code; [[ $c == .* ]] && c=0$c
  echo "$code $t $c"
done | xargs -P "${JOBS:-2}" -L 1 nice -n 19 bash -c 'timeout $(( $1 + 60 )) ~/CGSuite/jre/bin/java -Xss64m -Xmx3g -cp "'"$CP"'" org.cgsuite.core.misere.solver.CommandLineInterface --timeout $1 $2 > data/misere/$0.txt 2>&1' 
echo done > data/misere/DONE
