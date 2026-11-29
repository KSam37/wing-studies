"""Keep the Top tab's optimized wings current: optimize every new top wing on the fine mesh.

    python -m wingstudy.optimize_tops [--freqs 0.75 1 1.25 1.5 2] [--levels 0.75 1 1.25 1.5] [--workers 21] [--dry]

A top wing is the highest-thrust verified single-sheet FAAV wing (t0.50, chordwise, 8 x 4 mesh) at or under a torque
budget, at one frequency: the wing the Top tab shows for that budget and frequency. Candidates come from the whole
atlas (campaigns and completed studies), the Bayesian runs (atlas/bayes) and the 8 x 4 result files
(atlas/freq-explore.json, atlas/frequency-sweep.json).

Every refine_top result already in the atlas counts as done: atlas/refine-top/<run>/stage2.json and
atlas/fine-top/<run>/summary.json. A seed is done for its (frequency, budget) when its final wing verified within the
budget, and failed when it did not (most often because the start twists past the solver's 80 deg limit on the finer
mesh). For each (frequency, budget) whose top wing has not been optimized, the best wing that has not failed is
searched with refine_top: a smooth curve through 6 control chords on 21 x 12 panels, single sheet. A failed seed is
replaced by the next-best wing on the next pass, up to ``--passes`` passes and ``--attempts`` failures per slot.

Each pass writes outputs/fine-top/<stamp>/ and copies its summary to atlas/fine-top/<stamp>/summary.json, which
tools/build_site.py adds to the Top tab. Rerunning is safe: with nothing new it only prints the table.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

from . import refine_top as RT
from .studies import spec as S

FREQS = (0.75, 1.0, 1.25, 1.5, 2.0)
LEVELS = (0.75, 1.0, 1.25, 1.5)
ATLAS = S.ROOT / "atlas"


def _close(a, b) -> bool:
    return abs(a - b) < 1e-9


def candidates(freqs) -> list[dict]:
    """Every verified FAAV 8 x 4 wing at these frequencies, as refine_top case dicts (with "freq")."""
    sys.path.insert(0, str(S.ROOT / "tools"))
    import atlas_data
    from .studies import atlas as A
    D = atlas_data.assemble(ATLAS / "data")
    atlas_data.drop_models(D)
    A.merge(D, A.completed(S.ROOT / "studies"))
    c, n = D["cols"], len(D["cols"]["s"])
    mi = next(i for i, m in enumerate(D["models"]) if m["id"] == "t0.50")
    cat = D.get("catalog") or {}
    out, seen = [], set()
    for i in range(n):
        f = D["freqs"][c["f"][i]]
        if (cat and cat.get("first", n) <= i < cat.get("end", n)) or c["m"][i] != mi or not any(_close(f, x) for x in freqs):
            continue
        if D["statuses"][c["S"][i]] != "verified" or not c["T"][i] or not c["Q"][i] or c["k"][i] in seen:
            continue
        seen.add(c["k"][i])
        out.append({"key": c["k"][i], "model": "t0.50", "structure": "chordwise", "freq": f, "status": "verified",
                    "chords_mm": list(c["C"][8 * i:8 * i + 8]), "half_span_mm": c["H"][i],
                    "thrust_N": c["T"][i], "torque_Nm": c["Q"][i], "study": D["studies"][c["s"][i]]["id"]})
    bayes = [S.read_json(p) for p in sorted((ATLAS / "bayes").glob("*.json"))]
    extra = [p for p in (ATLAS / "freq-explore.json", ATLAS / "frequency-sweep.json") if p.exists()]
    for f in freqs:
        for x in RT.faav_cases(bayes, f) + (RT.extra_cases(extra, f) if extra else []):
            if x["key"] not in seen:
                seen.add(x["key"])
                out.append({**x, "freq": f, "study": x.get("study") or "bayes"})
    return out


def done_runs() -> list[dict]:
    """Every fine-mesh search already in the atlas: one entry per seed, with whether it ended within budget."""
    paths = sorted((ATLAS / "refine-top").glob("*/stage2.json")) + sorted((ATLAS / "fine-top").glob("*/summary.json"))
    out = []
    for p in paths:
        for x in S.read_json(p).get("seeds", []):
            src, z, B = x.get("source") or {}, x.get("final") or {}, x["budget_Nm"]
            ok = z.get("thrust") is not None and z.get("torque") is not None and z["torque"] <= B + 1e-9
            out.append({"key": src.get("key"), "freq": x.get("freq", (x.get("numerics") or {}).get("freq", 1.0)),
                        "budget": B, "ok": ok, "thrust": z.get("thrust") if ok else None, "run": p.parent.name, "id": x["id"]})
    return out


def plan(cases, runs, freqs, levels, attempts):
    """Per (frequency, budget): the top wing, and the seed to search next (None when the top wing is done)."""
    failed = {r["key"] for r in runs if not r["ok"]}
    rows = []
    for f in freqs:
        pool = [c for c in cases if _close(c["freq"], f) and RT.effective_span_mm(c) <= RT.SHEET_M * 1000 + 0.5]
        for B in levels:
            ranked = sorted((c for c in pool if c["torque_Nm"] <= B), key=lambda c: -c["thrust_N"])
            if not ranked:
                continue
            here = [r for r in runs if _close(r["freq"], f) and _close(r["budget"], B)]
            ok = {r["key"] for r in here if r["ok"]}
            tries = sum(1 for r in here if not r["ok"])
            nxt = next((c for c in ranked if c["key"] not in failed), None)
            state = ("done" if nxt and nxt["key"] in ok else "gave up" if tries >= attempts else
                     "none left" if nxt is None else "to optimize")
            best = max((r for r in here if r["ok"]), key=lambda r: r["thrust"], default=None)
            rows.append({"freq": f, "budget": B, "top": ranked[0], "next": nxt if state == "to optimize" else None,
                         "state": state, "best_opt": best})
    return rows


def seed_of(c, B) -> dict:
    f = c["freq"]
    return {"id": f"{'' if _close(f, 1.0) else f'F{f:g}-'}B{B:g}-sheet-{c['key'][:8]}", "budget": B, "single_sheet": True,
            "case": c, "freq": f}


def show(rows):
    for r in rows:
        t, o = r["top"], r["best_opt"]
        print(f"{r['freq']:>5g} Hz  <= {r['budget']:<4g} N·m  top {t['thrust_N']:.3f} N ({t['key'][:8]}, {t['study']})"
              f"  optimized {'%.3f N' % o['thrust'] if o else '-':>8}  {r['state']}"
              + (f": {r['next']['key'][:8]} {r['next']['thrust_N']:.3f} N" if r["next"] else ""))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--freqs", type=float, nargs="+", default=list(FREQS))
    ap.add_argument("--levels", type=float, nargs="+", default=list(LEVELS))
    ap.add_argument("--workers", type=int, default=21)
    ap.add_argument("--passes", type=int, default=3, help="search passes; a pass after a failure tries the next-best wing")
    ap.add_argument("--attempts", type=int, default=3, help="give up on a (frequency, budget) after this many failed seeds")
    ap.add_argument("--chord-panels", type=int, default=12)
    ap.add_argument("--curve", type=int, default=6)
    ap.add_argument("--check", action="store_true", help="exit 0 when something needs optimizing, 3 when nothing does")
    ap.add_argument("--dry", action="store_true", help="print the table and the seeds, solve nothing")
    a = ap.parse_args(argv)
    cases = candidates(a.freqs)
    for n in range(a.passes):
        rows = plan(cases, done_runs(), a.freqs, a.levels, a.attempts)
        show(rows)
        seeds = [seed_of(r["next"], r["budget"]) for r in rows if r["next"]]
        if a.check:
            return 0 if seeds else 3
        if not seeds:
            print("every top wing is optimized")
            return 0
        print(f"pass {n + 1}: {len(seeds)} wing(s) to optimize")
        if a.dry:
            return 0
        stamp = time.strftime("%Y%m%d-%H%M")
        out = S.ROOT / "outputs" / "fine-top" / stamp
        out.mkdir(parents=True, exist_ok=True)
        (out / "seeds.json").write_text(json.dumps(seeds, indent=1), encoding="utf-8")
        rc = RT.main(["--seeds", str(out / "seeds.json"), "--sheet-only", "--chord-panels", str(a.chord_panels),
                      "--curve", str(a.curve), "--workers", str(a.workers), "--out", str(out)])
        if rc or not (out / "summary.json").exists():
            print(f"refine_top exit {rc}")
            return rc or 1
        dest = ATLAS / "fine-top" / stamp
        dest.mkdir(parents=True, exist_ok=True)
        shutil.copy(out / "summary.json", dest / "summary.json")
        print(f"wrote {dest / 'summary.json'}")
    show(plan(cases, done_runs(), a.freqs, a.levels, a.attempts))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
