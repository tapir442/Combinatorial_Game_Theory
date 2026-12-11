"""Summary of the MisereSolver runs (misere_all.sh -> data/misere/<code>.txt).

Per game: solved (with heap of the solution, |Q|, |P|, tame, quotient period / preperiod, last
rogue) or not within the time limit (largest |Q| tried, last heap reached).  Joined with the
normal-play data (period, preperiod, line share, rare values) for the table in README.md.

Output: results/misere.json, results/misere.txt, results/misere.png
"""
import json
import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import games as gm
from plots import COL, INK, INK2, RES

HERE = Path(__file__).parent


def growth(text):
    """[(h, |Q_h|, |P_h|)]: the quotient of the heaps up to h, each time the presentation changed."""
    out = []
    for m in re.finditer(r"=== Presentation Changed at Heap (\d+) ===\n(?:.*\n)*?\|Q\| = (\d+); \|P\| = (\d+)", text):
        out.append((int(m.group(1)), int(m.group(2)), int(m.group(3))))
    return out


def parse(text):
    r = {"growth": growth(text)}
    m = re.search(r"=== Solution Found at Heap (\d+) ===", text)
    if m:
        r["solved"] = True
        r["heap"] = int(m.group(1))
        for key, pat in (("period", r"Period\s*:\s*(\d+)"), ("preperiod", r"Preperiod\s*:\s*(\d+)"),
                         ("Q", r"Q-Size\s*:\s*(\d+)"), ("P", r"P-Size\s*:\s*(\d+)"),
                         ("last_rogue", r"LastRogue\s*:\s*(-?\d+)")):
            mm = re.search(pat, text)
            if mm:
                r[key] = int(mm.group(1))
        mm = re.search(r"Tame\?\s*:\s*(\w+)", text)
        r["tame"] = mm.group(1) == "Yes" if mm else None
        mm = re.search(r"StdForm\s*:\s*(\S+)", text)
        r["stdform"] = mm.group(1) if mm else None
    else:
        r["solved"] = False
        sizes = [int(x) for x in re.findall(r"\|Q\| = (\d+)", text)]
        r["Q_max_tried"] = max(sizes) if sizes else None
        r["timeout"] = True                     # the solver's own limit, or the outer `timeout` (+60 s)
        mm = re.findall(r"[Hh]eap (\d+)", text)
        r["heap_reached"] = max(int(x) for x in mm) if mm else None
        if not text.strip():
            r["error"] = "no output"
        elif "Exception" in text or "Error" in text:
            r["error"] = text.strip().splitlines()[-1][:120]
    mm = re.search(r"\n\s*([\d.]+) sec\n", text)
    r["seconds"] = float(mm.group(1)) if mm else None
    return r


def main():
    info = gm.games()
    S = {r["code"]: r for r in json.loads((RES / "spectra.json").read_text())}
    out = []
    for c, gi in info.items():
        f = HERE / "data" / "misere" / f"{c}.txt"
        if not f.exists():
            continue
        r = parse(f.read_text(errors="replace"))
        r.update(code=c, group=gi["group"], sub=gi.get("sub"), rare=gi.get("rare"),
                 normal_period=gi.get("period"), normal_preperiod=gi.get("preperiod"),
                 line_share=S.get(c, {}).get("line_share"))
        out.append(r)
    (RES / "misere.json").write_text(json.dumps(out, indent=1))
    with open(RES / "misere.txt", "w") as fh:
        fh.write(f"{'code':8s} {'group':8s} {'misère quotient':52s} {'normal play':30s}\n")
        for r in sorted(out, key=lambda r: ({"solved": 0, "partial": 1, "open": 2}[r["group"]],
                                            not r["solved"], r.get("Q") or 0, r["code"])):
            if r["solved"]:
                q = (f"|Q| = {r['Q']}, |P| = {r['P']}, {'tame' if r['tame'] else 'wild'}, heap {r['heap']}, "
                     f"per {r.get('period')}")
            else:
                g = r["growth"]
                q = (f"time limit; Q_h stable to h = {g[-1][0]}: |Q_h| = {g[-1][1]}" if g else "time limit")
            npl = (f"p = {r['normal_period']:,}, pre = {r['normal_preperiod']:,}" if r["normal_period"]
                   else f"rare {r['rare']}")
            fh.write(f"{r['code']:8s} {r['group']:8s} {q:52s} {npl}\n")
    print(open(RES / "misere.txt").read())
    plot(out)


def plot(out):
    fig, axs = plt.subplots(1, 2, figsize=(12, 4.4), sharey=True)
    for ax, grp in zip(axs, ("solved", "partial")):
        for r in out:
            if r["group"] != grp and not (grp == "partial" and r["group"] == "open"):
                continue
            g = r["growth"]
            if not g:
                continue
            h = [1] + [x[0] for x in g]
            q = [1] + [x[1] for x in g]
            col = COL[r["group"]]
            lw = 1.6 if r["solved"] else 0.8
            ax.step(h, q, where="post", color=col, lw=lw, alpha=0.95 if r["solved"] else 0.45)
            if r["solved"] or r["code"] in (".6", ".007", ".45", ".127", ".024"):
                ax.annotate(r["code"] + (f" (|Q| = {r['Q']})" if r["solved"] else ""), (h[-1], q[-1]),
                            xytext=(3, 0), textcoords="offset points", fontsize=7, color=INK)
        ax.set_yscale("log")
        ax.set_xscale("log")
        ax.set_xlabel("heap h: quotient of the heaps up to h")
        ax.set_xlim(1, 3e4)
        ax.set_title({"solved": "Solved games (normal play)",
                      "partial": "Partly solved (orange) and open (aqua) games"}[grp], loc="left", fontsize=9, color=INK)
    axs[0].set_ylabel("|Q_h| (misère quotient of the heaps up to h)")
    fig.suptitle("Misère quotients with MisereSolver: growth of the partial quotients; thick = full quotient found",
                 x=0.06, ha="left", fontsize=9.5, color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(RES / "misere.png")
    plt.close(fig)


if __name__ == "__main__":
    main()
