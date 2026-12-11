"""The games of Flammenkamp's tables (data/flammenkamp_tables.json, parsed from
https://wwwhomes.uni-bielefeld.de/achim/octal.html, Tables 2 and 3) in three groups:

  solved     Table 3: period and preperiod known
  partial    Table 2, not solved, with a known sparse space (bitmask); 'final' if
             the rare set is believed complete (no '+'), 'growing' otherwise
  open       Table 2 with unknown sparse space ('?')
"""
import json
from pathlib import Path

HERE = Path(__file__).parent
T = json.loads((HERE / "data" / "flammenkamp_tables.json").read_text())
CODE = {"Grundy's": "grundy", "Couples": "couples", ".6111...": None}


def _num(s):
    s = s.replace("≥", "").replace(" ", "").strip()
    if s.startswith("2^"):
        return 2 ** int(s[2:])
    try:
        return int(s)
    except ValueError:
        return None


def games():
    out = {}
    for r in T["t3"]:
        out[r[0]] = dict(code=r[0], group="solved", period=int(r[1]), preperiod=int(r[2]),
                         type=int(r[6]), mask=r[7], rare=r[8], maxg=int(r[10]), solved=r[16])
    for r in T["t2"]:
        if len(r) < 13 or not r[0]:
            continue
        name = r[0]
        code = CODE.get(name, name)
        if code is None or code in out or name in (".04", "4.44", ".37", "Couples"):
            continue                      # duplicates (Flammenkamp: .04 = .007, 4.44 = .776, .37/couples ~ .6)
        known = r[4] != "?"
        out[code] = dict(code=code, group=("partial" if known else "open"),
                         sub=("growing" if r[6] == "+" else "final") if known else None,
                         type=int(r[2]), mask=r[4], rare=r[5], last=_num(r[7]), maxn=_num(r[8]),
                         maxg=_num(r[9]), seq=r[1])
    return out


if __name__ == "__main__":
    g = games()
    for grp in ("solved", "partial", "open"):
        lst = [v for v in g.values() if v["group"] == grp]
        print(grp, len(lst), " ".join(v["code"] for v in lst))
    print("partial final:", sum(1 for v in g.values() if v.get("sub") == "final"),
          "growing:", sum(1 for v in g.values() if v.get("sub") == "growing"))
