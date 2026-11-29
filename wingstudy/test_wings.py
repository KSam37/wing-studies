"""Candidate FAAV wings for the build-and-test study, compared at one torque budget across every frequency (8 x 4).

    python -m wingstudy.test_wings [--budget 1.0] [--freqs 0.75 1 1.25 1.5 2] [--top 10] [--workers 21] [--dry]

Pool (one 400 mm sheet, FAAV build, verified 8 x 4 results from wingstudy.optimize_tops.candidates):
  top      the --top highest-thrust distinct wings with peak torque in (0.9 B, B] at each frequency;
  spread   at 1 Hz, wings with peak torque in (0.85 B, B] at thrust percentiles 0, 5, 15, ..., 95, so middle
           and poor designs are sampled from the same population the top ones come from.
A wing is distinct when its chord, sampled every 25 mm out to 400 mm (zero past the tip), differs from every wing
already taken by at least --distinct mm RMS; the searches leave clusters of near-copies at the top.

Each outline is then solved at every frequency with its half-span rescaled until peak torque sits on the budget
(frequency_sweep._project: secant on torque ~ span^2.5, 150 to 400 mm, a failed solve retried at the predicted
span). Every shape is thereby compared at the same torque, so a shape's thrust at f is what that outline gives if
cut to the span that loads the motor to B at f. Cached in OUT/cache.jsonl; OUT/results.json has one entry per shape.

``--pick`` (after a run) applies the selection rules below and writes atlas/test-wings.json for the Top tab. The
build is sized to B at 1 Hz and judged there. Eligible: at 1 Hz, reaches 0.95 B to B within one sheet.
  top      highest 1 Hz thrust; among wings within 1 % of it, the shortest half-span;
  middle   1 Hz thrust closest to halfway between the top and poor picks (evenly spaced thrust); near-ties within
           0.02 N go to the shorter half-span;
  poor     lowest 1 Hz thrust.
Share = thrust / best thrust in the pool at each frequency, shown for information (None where the wing does not
solve within the budget at that frequency).
Each pick's fine-mesh optimization (refine_top stage 1 then the stage 2 smooth-curve fit, 1 Hz, budget B) is read from
atlas/refine-top/*/stage2.json or OUT/stage2 (OUT/stage1 while stage 2 runs).
"""
from __future__ import annotations

import argparse
import json
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import elastic_refine as ER
from . import refine_top as RT
from .frequency_sweep import SHEET_M, _project
from .studies import spec as S

FREQS = (0.75, 1.0, 1.25, 1.5, 2.0)
OUT = S.ROOT / "outputs" / "test-wings"


def profile(ch, span):
    out = []
    for y in range(0, 401, 25):
        u = y / span * (len(ch) - 1) if span else 1e9
        j = int(u)
        out.append(0.0 if u > len(ch) - 1 else ch[j] if j >= len(ch) - 1 else ch[j] + (u - j) * (ch[j + 1] - ch[j]))
    return out


def shapes(budget: float, freqs, top: int, distinct: float = 8.0) -> list[dict]:
    from .optimize_tops import candidates
    cs = []
    for c in candidates(freqs):
        ch = [x for x in c["chords_mm"] if x > 0]
        span = RT.effective_span_mm(c)
        if span <= SHEET_M * 1000 + 0.5 and len(ch) >= 2:
            cs.append({**c, "ch": ch, "span_mm": span})
    picked: dict = {}

    def add(c, why):
        pr = profile(c["ch"], c["span_mm"])
        if any((sum((a - b) ** 2 for a, b in zip(pr, q)) / len(pr)) ** 0.5 < distinct for q in picked):
            return False
        if True:
            picked[tuple(pr)] = {"id": c["key"][:8], "key": c["key"], "study": c["study"], "found_at": c["freq"], "why": why,
                         "chords_mm": c["ch"], "half_span_mm": c["span_mm"], "thrust_N": c["thrust_N"], "torque_Nm": c["torque_Nm"]}
        return True
    for f in freqs:
        r = sorted((c for c in cs if abs(c["freq"] - f) < 1e-9 and 0.9 * budget < c["torque_Nm"] <= budget), key=lambda c: -c["thrust_N"])
        n = 0
        for j, c in enumerate(r):
            if n >= top:
                break
            n += add(c, f"top {j + 1} at {f:g} Hz")
    r = sorted((c for c in cs if abs(c["freq"] - 1.0) < 1e-9 and 0.85 * budget < c["torque_Nm"] <= budget), key=lambda c: c["thrust_N"])
    for p in [0] + list(range(5, 100, 10)):
        j = round(p / 100 * (len(r) - 1))
        while j < len(r) and not add(r[j], f"1 Hz thrust percentile {p}"):   # next one up if a near-copy is taken
            j += 1
    return list(picked.values())


def task(w: dict, f: float, budget: float) -> dict:
    ch = w["chords_mm"]
    num = {"stations": len(ch), "span_panels": 8, "chord_panels": 4, "steps_per_cycle": 50, "cycles": 4,
           "dt_refinements": [1, 2, 4], "param": "exact", "freq": f}
    num = RT._with_root(num, ch[0] / 1000)
    ctrl, span = [x / 1000 for x in ch[1:]], w["half_span_mm"] / 1000
    return {"key": ER.key_of("t0.50", ctrl, span, num) + f"-B{budget:g}", "model": "t0.50", "ctrl": ctrl, "span": span,
            "numerics": num, "budget": budget, "span_max": SHEET_M,
            "span_guess": round(span * (w["found_at"] / f) ** 0.8 * (budget / w["torque_Nm"]) ** 0.4, 4)}


def thin_mm(ch, span, c0=30.0):
    """Length of span (mm) where the chord is under c0 mm (linear between stations)."""
    n, L = len(ch), 0.0
    h = span / (n - 1)
    for a, b in zip(ch, ch[1:]):
        if a < c0 and b < c0:
            L += h
        elif (a < c0) != (b < c0):
            L += h * (c0 - min(a, b)) / abs(a - b)
    return L


def _optimized(key8: str, out: Path):
    import glob
    for path, stage in [(p, "stage 2 (smooth curve, 21 x 12)") for p in sorted(glob.glob(str(S.ROOT / "atlas" / "refine-top" / "*" / "stage2.json")))] +                        [(p, "stage 2 (smooth curve, 21 x 12)") for p in sorted(out.glob("stage2*/summary.json"))] +                        [(p, "stage 1 only (21 x 4); stage 2 running") for p in sorted(out.glob("stage1*/summary.json"))]:
        if not Path(path).exists():
            continue
        for x in S.read_json(path)["seeds"]:
            done = x.get("note") and x.get("final") and x["final"].get("thrust") is not None   # note: the search ended
            if x["id"] == f"B1-sheet-{key8}" and done:
                z = x["final"]
                return {"stage": stage, "thrust": z["thrust"], "torque": z["torque"], "tip_twist": z.get("tip_twist"),
                        "half_span_mm": round(1000 * z["span"], 1), "chords_mm": [round(c, 2) for c in x["final_chords_mm"]],
                        "run": Path(path).parent.name}
    return None


def pick(out: Path, budget: float) -> dict:
    from .optimize_tops import candidates
    R = S.read_json(out / "results.json")
    F = R["freqs"]
    pt = lambda w, f: next(p for p in w["points"] if abs(p["freq"] - f) < 1e-9)
    ok = lambda p: p["thrust"] is not None and p["torque"] <= budget + 1e-6
    best = {f: max(pt(w, f)["thrust"] for w in R["shapes"] if ok(pt(w, f))) for f in F}
    full = [w for w in R["shapes"] if all(ok(pt(w, f)) for f in F)]
    el = [w for w in R["shapes"] if ok(pt(w, 1.0)) and pt(w, 1.0)["torque"] >= 0.95 * budget]
    share = {w["id"]: [pt(w, f)["thrust"] / best[f] if ok(pt(w, f)) else None for f in F] for w in el}
    pop = sorted(c["thrust_N"] for c in candidates([1.0]) if RT.effective_span_mm(c) <= SHEET_M * 1000 + 0.5
                 and 0.9 * budget < c["torque_Nm"] <= budget)
    med = pop[len(pop) // 2]
    T1 = lambda w: pt(w, 1.0)["thrust"]
    S1 = lambda w: pt(w, 1.0)["half_span_mm"]
    t1 = max(T1(w) for w in el)
    top = min((w for w in el if T1(w) >= 0.99 * t1), key=lambda w: (S1(w), -T1(w)))
    poor = min(el, key=T1)
    mid = (T1(top) + T1(poor)) / 2
    d0 = min(abs(T1(w) - mid) for w in el)
    middle = min((w for w in el if abs(T1(w) - mid) <= d0 + 0.02), key=lambda w: (S1(w), abs(T1(w) - mid)))
    rules = {"top": "highest 1 Hz thrust; within 1 % of it, the shortest half-span",
             "middle": f"1 Hz thrust closest to halfway between top and poor ({mid:.2f} N); near-ties to the shorter span",
             "poor": "lowest 1 Hz thrust of the eligible wings"}
    picks = []
    for role, w in (("top", top), ("middle", middle), ("poor", poor)):
        p1 = pt(w, 1.0)
        picks.append({"role": role, "id": w["id"], "key": w["key"], "study": w["study"], "rule": rules[role],
                      "chords_mm": w["chords_mm"], "half_span_mm": p1["half_span_mm"], "thrust": p1["thrust"], "torque": p1["torque"],
                      "tip_twist": p1["tip_twist"], "percentile": round(100 * sum(x < p1["thrust"] for x in pop) / len(pop)),
                      "share": [None if x is None else round(x, 3) for x in share[w["id"]]], "thin_mm": round(thin_mm(w["chords_mm"], p1["half_span_mm"])),
                      "optimized": _optimized(w["id"], out)})

    def spear(a, b):
        rk = lambda v: {i: j for j, i in enumerate(sorted(range(len(v)), key=lambda i: v[i]))}
        ra, rb, m = rk(a), rk(b), (len(a) - 1) / 2
        return sum((ra[i] - m) * (rb[i] - m) for i in range(len(a))) / sum((ra[i] - m) ** 2 for i in range(len(a)))
    rho = {f"{f:g}": round(spear([pt(w, 1.0)["thrust"] for w in full], [pt(w, f)["thrust"] for w in full]), 2) for f in F}
    return {"budget_Nm": budget, "freqs": F, "sized_at_hz": 1.0, "focus": "1 Hz", "mesh": R["mesh"], "pool": len(R["shapes"]), "solved_everywhere": len(full),
            "eligible": len(el), "population": len(pop), "population_median": med, "best": [best[f] for f in F], "rank_corr_vs_1hz": rho,
            "updated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "picks": picks}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m wingstudy.test_wings", description=__doc__.split("\n\n")[0])
    ap.add_argument("--budget", type=float, default=1.0)
    ap.add_argument("--freqs", type=float, nargs="+", default=list(FREQS))
    ap.add_argument("--top", type=int, default=10)
    ap.add_argument("--distinct", type=float, default=8.0, help="minimum RMS chord difference (mm) between pool wings")
    ap.add_argument("--workers", type=int, default=21)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--pick", action="store_true", help="apply the selection rules to OUT/results.json; write atlas/test-wings.json")
    a = ap.parse_args(argv)
    if a.pick:
        P = pick(a.out, a.budget)
        S.write_json(S.ROOT / "atlas" / "test-wings.json", P)
        for x in P["picks"]:
            o = x["optimized"]
            print(f"{x['role']:6} {x['id']} {x['thrust']:.3f} N at {x['torque']:.3f} N·m, {x['half_span_mm']} mm, pct {x['percentile']}, "
                  f"share {x['share']}" + (f" -> {o['thrust']:.3f} N at {o['torque']:.3f} N·m, {o['half_span_mm']} mm ({o['stage']})" if o else ""))
        print("rank correlation with 1 Hz:", P["rank_corr_vs_1hz"])
        return 0
    W = shapes(a.budget, a.freqs, a.top, a.distinct)
    tasks = [(w, f, task(w, f, a.budget)) for w in W for f in a.freqs]
    print(f"{len(W)} shapes x {len(a.freqs)} frequencies = {len(tasks)} rescaled solves")
    if a.dry:
        for w in W:
            print(f"  {w['id']} {w['why']:28} {w['thrust_N']:.3f} N at {w['torque_Nm']:.3f} N·m, {w['half_span_mm']:.0f} mm, {w['study']}")
        return 0
    a.out.mkdir(parents=True, exist_ok=True)
    cache_path, cache = a.out / "cache.jsonl", {}
    if cache_path.exists():
        for line in cache_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                cache[r["key"]] = r
    todo = [t for _, _, t in tasks if t["key"] not in cache]
    todo.sort(key=lambda t: -t["span"] * t["numerics"]["freq"])
    print(time.strftime("%H:%M:%S"), f"{len(todo)} to run ({len(tasks) - len(todo)} cached)", flush=True)
    if todo:
        with ProcessPoolExecutor(max_workers=a.workers) as pool, cache_path.open("a", encoding="utf-8") as fh:
            for r in pool.map(_project, todo):
                cache[r["key"]] = r
                fh.write(json.dumps(r) + "\n")
                fh.flush()
                m = r["matched"] or {}
                print(time.strftime("%H:%M:%S"), r["key"][:12], r["fixed"].get("status"), "matched", m.get("thrust"),
                      m.get("torque"), m.get("span"), flush=True)
    out = []
    for w in W:
        pts = []
        for _, f, t in (x for x in tasks if x[0] is w):
            r = cache.get(t["key"]) or {}
            m, fx = r.get("matched") or {}, r.get("fixed") or {}
            pts.append({"freq": f, "thrust": m.get("thrust"), "torque": m.get("torque"), "tip_twist": m.get("tip_twist"),
                        "half_span_mm": None if not m else round(1000 * m["span"], 1), "status": m.get("status") or fx.get("status")})
        out.append({**w, "points": pts})
    S.write_json(a.out / "results.json", {"budget_Nm": a.budget, "freqs": a.freqs, "mesh": "8 x 4, 50 steps per cycle, 4 cycles",
                                          "updated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "shapes": out})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
