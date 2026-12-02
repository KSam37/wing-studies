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
Each pick's fine-mesh design is read from atlas/refine-top/*/stage2.json or OUT/stage2*/ (OUT/stage1* while stage 2
runs): the top wing is optimized (refine_top stage 1, then the stage 2 smooth-curve search), while ``--smooth KEY...``
only curve-fits the middle and poor wings: a PCHIP through 6 control chords fitted to the 8 x 4 outline, re-solved on
21 x 12 at its 8 x 4 half-span for a more realistic number (OUT/stage2-curve-fit/summary.json; ``--resize`` instead
resizes the half-span to B on 21 x 12). The top wing's search uses ``refine_top --limit-from-start``: on each finer
mesh the start design's own torque is the limit, so nothing is cut to get back under the 8 x 4 budget.

``--sweep`` solves each pick's design, outline and half-span fixed as built, at every frequency with two structural
models and two meshes (OUT/sweep.json, copied to atlas/test-wings-sweep.json):
  chordwise  the FAAV model: 0.5 mm sheet pivoting on a rigid leading edge, sheet torsion only;
  spanwise   the same sheet behind a 5/3 mm carbon tube (elastic_campaign.ROD_5x3) that bends along the span
             (finite rotations, studies.run.SPANWISE_OPTIONS). The rod does not rotate, and the sheet is clamped
             to it: it pitches only by bending behind the rod (k = 3 E I / c), so it barely twists. The solver
             has no sheet hinged freely on a bending rod, so this brackets the build rather than matching it;
  8 x 4      the atlas's search mesh, the baseline every atlas wing is compared on;
  21 x 12    the fine mesh. Both solve the same outline (its own stations).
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


def _optimized(key8: str, out: Path):
    import glob
    for path, stage in [(out / "stage2-curve-fit" / "summary.json", "curve fit only (21 x 12)")] + [(p, "stage 2 (smooth curve, 21 x 12)") for p in sorted(glob.glob(str(S.ROOT / "atlas" / "refine-top" / "*" / "stage2.json")))] +                        [(p, "stage 2 (smooth curve, 21 x 12)") for p in sorted(out.glob("stage2*/summary.json")) if p.parent.name != "stage2-curve-fit"] +                        [(p, "stage 1 only (21 x 4); stage 2 running") for p in sorted(out.glob("stage1*/summary.json"))]:
        if not Path(path).exists():
            continue
        for x in S.read_json(path)["seeds"]:
            done = x.get("note") and x.get("final") and x["final"].get("thrust") is not None   # note: the search ended
            if x["id"] == f"B1-sheet-{key8}" and done:
                z = x["final"]
                if x.get("limit_rule", "").startswith("start torque"):
                    stage = stage.replace("smooth curve", "smooth curve, limit = start torque").replace("21 x 4)", "21 x 4, limit = start torque)")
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
                      "share": [None if x is None else round(x, 3) for x in share[w["id"]]],
                      "optimized": _optimized(w["id"], out)})
    gaps(out, picks, F)

    def spear(a, b):
        rk = lambda v: {i: j for j, i in enumerate(sorted(range(len(v)), key=lambda i: v[i]))}
        ra, rb, m = rk(a), rk(b), (len(a) - 1) / 2
        return sum((ra[i] - m) * (rb[i] - m) for i in range(len(a))) / sum((ra[i] - m) ** 2 for i in range(len(a)))
    rho = {f"{f:g}": round(spear([pt(w, 1.0)["thrust"] for w in full], [pt(w, f)["thrust"] for w in full]), 2) for f in F}
    return {"budget_Nm": budget, "freqs": F, "sized_at_hz": 1.0, "focus": "1 Hz", "mesh": R["mesh"], "pool": len(R["shapes"]), "solved_everywhere": len(full),
            "eligible": len(el), "population": len(pop), "population_median": med, "best": [best[f] for f in F], "rank_corr_vs_1hz": rho,
            "updated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "picks": picks}


def gaps(out: Path, picks: list, F: list, workers: int = 0) -> None:
    """Where a pick has no share (it does not solve within the budget when resized at that frequency), solve its 8 x 4
    outline at its own 1 Hz half-span instead, chordwise on 8 x 4, and attach the result as pick["at_span"][freq].
    With workers = 0 only cached solves are attached (OUT/gap-cache.jsonl); ``--fill-gaps`` solves the rest. 1 Hz is
    solved too, as a check that this reproduces the pick.
    """
    from .elastic_campaign import _evaluate
    cache_path, cache = out / "gap-cache.jsonl", {}
    if cache_path.exists():
        for line in cache_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                cache[r["key"]] = r
    jobs = []
    for x in picks:
        fs = [f for f, v in zip(F, x["share"]) if v is None]
        for f in ([1.0] if fs else []) + fs:
            jobs.append((x, f, _sweep_task({"chords_mm": x["chords_mm"], "half_span_mm": x["half_span_mm"]}, f, "chordwise", "8x4")))
    todo = [t for *_, t in jobs if t["key"] not in cache]
    if todo and workers > 0:
        keep = ("key", "status", "thrust", "torque", "tip_twist", "spread_pct", "dt", "elapsed", "error")
        with ProcessPoolExecutor(max_workers=min(workers, len(todo))) as pool, cache_path.open("a", encoding="utf-8") as fh:
            for r in pool.map(_evaluate, todo):
                r = {k: v for k, v in r.items() if k in keep}
                cache[r["key"]] = r
                fh.write(json.dumps(r) + "\n")
                print(f"  {r['key'][:10]} {r['status']} {r.get('thrust')} N at {r.get('torque')} N·m, twist {r.get('tip_twist')}")
    for x, f, t in jobs:
        r = cache.get(t["key"])
        if r:
            x.setdefault("at_span", {})[f"{f:g}"] = {"half_span_mm": x["half_span_mm"], "status": r["status"],
                                                      "thrust": r.get("thrust"), "torque": r.get("torque"),
                                                      "tip_twist": r.get("tip_twist")}


CURVE = 6


def smooth(out: Path, keys, budget: float, workers: int, resize: bool = False, round_mm: float = 0,
           target: float | None = None) -> None:
    """Curve fit only: PCHIP through CURVE control chords fitted to each 8 x 4 outline, solved on 21 x 12.

    The 8 x 4 half-span is kept: the finer mesh only gives a more realistic number for the same wing. With ``resize``
    the half-span is instead resized until peak torque is the budget on 21 x 12 (the earlier rule).
    With ``round_mm``, the half-span goes to the multiple of round_mm just below or just above the 8 x 4 one, whichever
    solves closer to ``target`` N·m on 21 x 12 (default: the top wing's final torque), so the leading edge is cut to a
    round length. Solves are cached in OUT/smooth-cache.jsonl.
    """
    import math
    cache_path, cache = out / "smooth-cache.jsonl", {}
    if cache_path.exists():
        for line in cache_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                cache[r["key"]] = r
    if round_mm and target is None:
        top = next((x for x in S.read_json(S.ROOT / "atlas" / "test-wings.json")["picks"] if x["role"] == "top"), None)
        o = _optimized(top["id"], out) if top else None
        if not o or not o["stage"].startswith("stage 2"):
            raise SystemExit("--round-span needs the top wing's stage 2 result (or --target)")
        target = o["torque"]
        print(f"target torque: the top wing's {target:.4f} N·m ({o['stage']})")
    R = S.read_json(out / "results.json")
    tasks = []
    for k in keys:
        w = next(w for w in R["shapes"] if w["id"] == k)
        p1 = next(p for p in w["points"] if abs(p["freq"] - 1.0) < 1e-9)
        root = w["chords_mm"][0] / 1000
        ctrl = RT.fit_curve(w["chords_mm"], CURVE)
        num = RT.numerics_for(21, 12, "pchip", 1.0, root)
        span = p1["half_span_mm"] / 1000
        tasks.append({"key": ER.key_of("t0.50", ctrl, span, num) + f"-B{budget:g}", "model": "t0.50", "ctrl": ctrl, "span": span,
                      "numerics": num, "budget": budget, "span_max": SHEET_M, "span_guess": round(span * 0.93, 4), "_w": w, "_p1": p1})
    d = out / "stage2-curve-fit"
    d.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(max_workers=min(workers, len(tasks))) as pool:
        if resize:
            res = list(pool.map(_project, [{k: v for k, v in t.items() if not k.startswith("_")} for t in tasks]))
        else:
            def job(t, span):
                return {"key": ER.key_of("t0.50", t["ctrl"], span, t["numerics"]), "model": "t0.50", "ctrl": t["ctrl"],
                        "span": round(span, 5), "numerics": t["numerics"]}
            spans = {id(t): [t["span"]] for t in tasks}
            if round_mm:
                for t in tasks:
                    lo = math.floor(t["span"] * 1000 / round_mm + 1e-9) * round_mm / 1000
                    spans[id(t)] += sorted({lo, lo + round_mm / 1000} if abs(lo * 1000 - t["span"] * 1000) > 1e-6 else {lo})
            jobs = [job(t, sp) for t in tasks for sp in spans[id(t)]]
            todo = [j for j in jobs if j["key"] not in cache]
            with cache_path.open("a", encoding="utf-8") as fh:
                for r in pool.map(ER._solve, todo):
                    cache[r["key"]] = r
                    fh.write(json.dumps(r) + "\n")
            res = []
            for t in tasks:
                got = [cache[job(t, sp)["key"]] for sp in spans[id(t)]]
                fixed, opts = got[0], [r for r in got[1:] if r.get("status") in ("ok", "verified")]
                for r in got[1:]:
                    print(f"  {t['_w']['id']} at {1000 * r['span']:.0f} mm: {r.get('thrust')} N at {r.get('torque')} N·m")
                z = min(opts, key=lambda r: abs(r["torque"] - target)) if round_mm else fixed
                res.append({"fixed": fixed, "matched": z if z and z.get("status") in ("ok", "verified") else None,
                            "options": got[1:], "solves": len(got)})
    seeds = []
    for t, r in zip(tasks, res):
        z = r["matched"] or {}
        w, p1 = t["_w"], t["_p1"]
        print(f"{w['id']}: fixed {r['fixed'].get('thrust')} N at {r['fixed'].get('torque')} N·m, {1000 * t['span']:.0f} mm -> "
              f"{z.get('thrust')} N at {z.get('torque')} N·m ({r['solves']} solves)")
        seeds.append({"id": f"B1-sheet-{w['id']}", "budget_Nm": budget, "single_sheet": True, "freq": 1.0, "kind": "curve fit",
                      "source": {"key": w["key"], "chords_mm": w["chords_mm"], "half_span_mm": p1["half_span_mm"],
                                 "thrust_N": p1["thrust"], "torque_Nm": p1["torque"]},
                      "numerics": t["numerics"], "fixed": r["fixed"], "final": z or None, "span_options": r.get("options"),
                      "target_torque_Nm": target,
                      "final_chords_mm": RT.outline_mm(t["ctrl"], t["numerics"]) if z else None,
                      "note": f"curve fit only ({CURVE} control chords), " + (f"half-span resized to {budget:g} N·m at 1 Hz" if resize
                                                                               else f"half-span rounded to {round_mm:g} mm, the side closer to "
                                                                                    f"{target:.3f} N·m on 21 x 12" if round_mm
                                                                               else "8 x 4 half-span kept, re-solved on 21 x 12")})
    S.write_json(d / "summary.json", {"curve": CURVE, "chord_panels": 12, "updated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                      "seeds": seeds})


# Body cutout at the root leading-edge corner, from the built top wing (test-wing-top-8a3e8172-400mm_edited.step):
# a 252.5 mm arc from the leading edge at 25 mm span to the root edge 157.8 mm behind the leading edge. Pairs are
# (span from the root, setback of the leading edge), mm, at the stations the solver uses inside the cutout. The 2 mm
# holes, the 7 x 2 mm leading-edge notch and the 1-3 mm corner radii are left out.
BODY_CUT_MM = ((0.0, 157.77), (5.0, 146.49), (10.0, 133.73), (15.0, 118.36), (20.0, 98.0), (25.0, 0.0))
BODY_CLAMP_MM = 25.0   # held against twist inboard of here: root trailing-edge pin plus the first leading-edge hole (28 mm)
# Wings as built: the paper template printed shrunk to fit the printer's margins. Measured on the built top wing
# (2026-12-01): 390 mm root to tip and 365 mm from the tip to the cutout along the leading edge, against 400 and 375 as
# designed. Least-squares scale of the two; assumed uniform (outline, chords and cutout all shrink together).
AS_BUILT = {"top": round((390 * 400 + 365 * 375) / (400 ** 2 + 375 ** 2), 4)}


def body_stations(chords_mm: list, half_span_mm: float, cut: bool = True, scale: float = 1.0) -> list:
    """[y, leading-edge setback, chord] in m for an outline with the body cutout: the cutout's own stations, then the
    outline's stations from 30 mm out (one within 5 mm of the cutout's edge is dropped). Chords are the outline's,
    read linearly between its stations, less the setback. cut=False keeps the same stations at full chord (control).
    scale shrinks the cutout with the outline (a wing built from a scaled print; pass the outline already scaled)."""
    import numpy as np
    active = [c for c in chords_mm if c > 0]
    span = half_span_mm * (len(active) - 1) / (len(chords_mm) - 1)
    ys = np.linspace(0, span, len(active))
    pts = [(y * scale, d * scale) for y, d in BODY_CUT_MM]
    edge = pts[-1][0]
    st = [(y, d if cut else 0.0, float(np.interp(y, ys, active)) - (d if cut else 0.0)) for y, d in pts]
    st += [(float(y), 0.0, float(c)) for y, c in zip(ys, active) if y >= edge + 5 * scale]
    return [[round(y / 1000, 6), round(d / 1000, 6), round(c / 1000, 6)] for y, d, c in st]


def _sweep_task(design: dict, f: float, structure: str, mesh: str, body=False, scale: float = 1.0) -> dict:
    """body: False (outline as designed), True (body cutout, held against twist inboard of BODY_CLAMP_MM), "free"
    (body cutout, twist held only at the root, as every other wing) or "control" (the cutout's strips, uncut).
    scale: the wing as built from a shrunk print; design is the outline as designed and is scaled here."""
    import hashlib
    from .elastic_campaign import PLAIN_WEAVE, ROD_5x3
    from .studies.run import SPANWISE_OPTIONS, TEMPLATE_CASE
    import numpy as np
    ch = [c * scale for c in design["chords_mm"]] if scale != 1.0 else design["chords_mm"]
    if mesh == "8x4" and len(ch) > 9:                         # a 22-station final outline, read at the atlas's 9 stations
        ch = [round(float(np.interp(j / 8, np.linspace(0, 1, len(ch)), ch)), 3) for j in range(9)]
    sp, cp = (8, 4) if mesh == "8x4" else (21, 12)
    t = {"level": "t0.50" if structure == "chordwise" else "t0.50r", "freq": f, "chords": [round(c / 1000, 6) for c in ch],
         "half_span": round(design["half_span_mm"] * scale / 1000, 6),
         "elastic_options": dict(SPANWISE_OPTIONS) if structure == "spanwise" else {},
         "thickness_mm": 0.5, "rod": ROD_5x3 if structure == "spanwise" else None, "material": PLAIN_WEAVE, "template": TEMPLATE_CASE,
         "steps_per_cycle": 50, "cycles": 4, "span_panels": sp, "chord_panels": cp, "dt_refinements": [1, 2, 4], "numerics": mesh,
         "dt_divisor": None}
    if body:                                                  # model the body cutout: one panel per strip
        t["stations"] = body_stations(ch, design["half_span_mm"] * scale, cut=body in (True, "free"), scale=scale)
        t["span_panels"] = len(t["stations"]) - 1
        if structure == "chordwise" and body is True:
            t["elastic_options"] = {"clamp_span_m": round(BODY_CLAMP_MM * scale / 1000, 6)}
    t["key"] = hashlib.sha1(json.dumps(t, sort_keys=True).encode()).hexdigest()[:20]
    return t


def sweep(out: Path, workers: int) -> dict:
    from .elastic_campaign import _evaluate
    P = S.read_json(S.ROOT / "atlas" / "test-wings.json")
    F = P["freqs"]
    jobs = []
    for x in P["picks"]:
        o = x["optimized"]
        if not o or not o["stage"].startswith(("stage 2", "curve fit")):
            print(f"{x['role']} {x['id']}: no final design yet, skipped")
            continue
        d = {"chords_mm": o["chords_mm"], "half_span_mm": o["half_span_mm"]}
        for body in (False, True, "free", "control"):
            for st in (("chordwise",) if body == "free" else ("chordwise", "spanwise")):
                for mesh in ("8x4", "21x12"):
                    for f in (F if body != "control" else [1.0]):
                        jobs.append((x, st, mesh, f, body, 1.0, _sweep_task(d, f, st, mesh, body)))
        k = AS_BUILT.get(x["role"])
        for body in ((True, "free") if k else ()):
            for st in (("chordwise",) if body == "free" else ("chordwise", "spanwise")):
                for mesh in ("8x4", "21x12"):
                    for f in F:
                        jobs.append((x, st, mesh, f, body, k, _sweep_task(d, f, st, mesh, body, k)))
    cache_path, cache = out / "sweep-cache.jsonl", {}
    if cache_path.exists():
        for line in cache_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                cache[r["key"]] = r
    todo = [t for *_, t in jobs if t["key"] not in cache]
    todo.sort(key=lambda t: -(t["span_panels"] * t["chord_panels"] * (2 if t["elastic_options"] else 1)))
    print(time.strftime("%H:%M:%S"), f"{len(jobs)} solves, {len(todo)} to run", flush=True)
    keep = ("key", "status", "thrust", "torque", "tip_twist", "rms_lift", "spread_pct", "dt", "elapsed", "error")
    if todo and workers > 0:                                  # --workers 0: write what the cache has, solve nothing
        with ProcessPoolExecutor(max_workers=workers) as pool, cache_path.open("a", encoding="utf-8") as fh:
            for r in pool.map(_evaluate, todo):
                r = {k: v for k, v in r.items() if k in keep}
                cache[r["key"]] = r
                fh.write(json.dumps(r) + "\n")
                fh.flush()
                print(time.strftime("%H:%M:%S"), r["key"][:10], r["status"], r.get("thrust"), r.get("torque"), flush=True)
    rows = []
    for x, st, mesh, f, body, k, t in jobs:
        r = cache.get(t["key"]) or {}
        rows.append({"role": x["role"], "id": x["id"], "key": t["key"], "structure": st, "mesh": mesh, "freq": f,
                     "body_cut": body, "as_built": k if k != 1.0 else None,
                     "status": r.get("status"), "chords_mm": [round(c * k, 2) for c in x["optimized"]["chords_mm"]],
                     "thrust": r.get("thrust"), "torque": r.get("torque"), "tip_twist": r.get("tip_twist"),
                     "half_span_mm": round(x["optimized"]["half_span_mm"] * k, 1)})
    res = {"freqs": F, "models": {"chordwise": "0.5 mm sheet pivoting on a rigid leading edge (FAAV model)",
                                  "spanwise": "0.5 mm sheet behind a 5/3 mm carbon tube that bends along the span"},
           "meshes": {"8x4": "8 x 4 panels (atlas baseline)", "21x12": "21 x 12 panels"},
           "steps": "50 steps per cycle, 4 cycles, time step halved up to twice until verified",
           "body_cut": {"stations_mm": BODY_CUT_MM, "clamp_mm": BODY_CLAMP_MM,
                        "note": "root leading-edge cutout for the body, from the built top wing; holes, notch and corner "
                                "radii left out; 5 extra strips inside the first 25 mm. body_cut true: chordwise strips held "
                                "against twist inboard of 25 mm; 'free': held only at the root; 'control': the same strips "
                                "uncut, at 1 Hz"},
           "as_built": {"scale": AS_BUILT,
                        "note": "rows with as_built set: the wing as cut, from a paper template the printer shrank to fit its "
                                "margins. Measured on the built top wing: 390 mm root to tip, 365 mm tip to cutout along the "
                                "leading edge (designed 400 and 375). Outline, chords and cutout scaled uniformly."},
           "updated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "rows": rows}
    S.write_json(out / "sweep.json", res)
    S.write_json(S.ROOT / "atlas" / "test-wings-sweep.json", res)
    return res


def step_text(xy, t: float, name: str, title: str, stamp: str) -> str:
    """STEP (AP214) solid: the closed outline ``xy`` (mm, y = distance behind the leading edge) extruded to ``t`` mm.

    The leading edge lies on y = 0 with the chord toward -y, the sheet from z = 0 to z = t: a closed B-rep with a top
    face, a bottom face and one side face per edge. Mirrors stepText() in elastic_atlas.html byte for byte.
    """
    import math

    def r(v, d):
        v = round(v * 10 ** d) / 10 ** d + 0.0
        return f"{v:.{d}f}".rstrip("0")

    def asc(s):
        s = str(s).replace("·", ".").replace("×", "x")
        return "".join(ch for ch in s if 32 <= ord(ch) <= 126).replace("'", "''")

    P = [[float(r(x, 3)), float(r(-y, 3))] for x, y in xy]
    P = [p for i, p in enumerate(P) if math.hypot(p[0] - P[(i + 1) % len(P)][0], p[1] - P[(i + 1) % len(P)][1]) > 1e-6]
    if sum(P[i][0] * P[(i + 1) % len(P)][1] - P[(i + 1) % len(P)][0] * P[i][1] for i in range(len(P))) < 0:
        P.reverse()
    n, E = len(P), []

    def add(s):
        E.append(s)
        return f"#{len(E)}"

    pt = lambda x, y, z: add(f"CARTESIAN_POINT('',({r(x, 3)},{r(y, 3)},{r(z, 3)}))")
    dr = lambda x, y, z: add(f"DIRECTION('',({r(x, 6)},{r(y, 6)},{r(z, 6)}))")
    cp, vp = [[None] * n, [None] * n], [[None] * n, [None] * n]
    for k in range(2):
        for i in range(n):
            cp[k][i] = pt(P[i][0], P[i][1], k * t)
            vp[k][i] = add(f"VERTEX_POINT('',{cp[k][i]})")

    def edge(ka, ia, kb, ib):
        a, b = [P[ia][0], P[ia][1], ka * t], [P[ib][0], P[ib][1], kb * t]
        d = [b[j] - a[j] for j in range(3)]
        L = math.hypot(*d)
        vec = add(f"VECTOR('',{dr(*[v / L for v in d])},{r(L, 3)})")
        ln = add(f"LINE('',{cp[ka][ia]},{vec})")
        return add(f"EDGE_CURVE('',{vp[ka][ia]},{vp[kb][ib]},{ln},.T.)")

    eb, et, ev = [None] * n, [None] * n, [None] * n
    for i in range(n):
        eb[i], et[i], ev[i] = edge(0, i, 0, (i + 1) % n), edge(1, i, 1, (i + 1) % n), edge(0, i, 1, i)
    oe = lambda e, s: add(f"ORIENTED_EDGE('',*,*,{e},{'.T.' if s else '.F.'})")

    def face(oes, o, nrm, ref):
        loop = add(f"EDGE_LOOP('',({','.join(oes)}))")
        b = add(f"FACE_OUTER_BOUND('',{loop},.T.)")
        ax = add(f"AXIS2_PLACEMENT_3D('',{pt(*o)},{dr(*nrm)},{dr(*ref)})")
        return add(f"ADVANCED_FACE('',({b}),{add(f'PLANE({chr(39)}{chr(39)},{ax})')},.T.)")

    F = [face([oe(e, True) for e in et], [0, 0, t], [0, 0, 1], [1, 0, 0]),
         face([oe(e, False) for e in reversed(eb)], [0, 0, 0], [0, 0, -1], [1, 0, 0])]
    for i in range(n):
        j = (i + 1) % n
        dx, dy = P[j][0] - P[i][0], P[j][1] - P[i][1]
        L = math.hypot(dx, dy)
        F.append(face([oe(eb[i], True), oe(ev[j], True), oe(et[i], False), oe(ev[i], False)], [P[i][0], P[i][1], 0],
                      [dy / L, -dx / L, 0], [dx / L, dy / L, 0]))
    brep = add(f"MANIFOLD_SOLID_BREP('{asc(name)}',{add(f'CLOSED_SHELL({chr(39)}{chr(39)},({chr(44).join(F)}))')})")
    ax0 = add(f"AXIS2_PLACEMENT_3D('',{pt(0, 0, 0)},{dr(0, 0, 1)},{dr(1, 0, 0)})")
    u1 = add("(LENGTH_UNIT()NAMED_UNIT(*)SI_UNIT(.MILLI.,.METRE.))")
    u2 = add("(NAMED_UNIT(*)PLANE_ANGLE_UNIT()SI_UNIT($,.RADIAN.))")
    u3 = add("(NAMED_UNIT(*)SI_UNIT($,.STERADIAN.)SOLID_ANGLE_UNIT())")
    unc = add(f"UNCERTAINTY_MEASURE_WITH_UNIT(LENGTH_MEASURE(1.E-06),{u1},'distance_accuracy_value','confusion accuracy')")
    ctx = add(f"(GEOMETRIC_REPRESENTATION_CONTEXT(3)GLOBAL_UNCERTAINTY_ASSIGNED_CONTEXT(({unc}))"
              f"GLOBAL_UNIT_ASSIGNED_CONTEXT(({u1},{u2},{u3}))REPRESENTATION_CONTEXT('',''))")
    rep = add(f"ADVANCED_BREP_SHAPE_REPRESENTATION('{asc(name)}',({ax0},{brep}),{ctx})")
    ac = add("APPLICATION_CONTEXT('core data for automotive mechanical design processes')")
    add(f"APPLICATION_PROTOCOL_DEFINITION('international standard','automotive_design',2000,{ac})")
    pc = add(f"PRODUCT_CONTEXT('',{ac},'mechanical')")
    prod = add(f"PRODUCT('{asc(name)}','{asc(name)}','',({pc}))")
    pdf = add(f"PRODUCT_DEFINITION_FORMATION('','',{prod})")
    pdc = add(f"PRODUCT_DEFINITION_CONTEXT('part definition',{ac},'design')")
    pd = add(f"PRODUCT_DEFINITION('design','',{pdf},{pdc})")
    pds = add(f"PRODUCT_DEFINITION_SHAPE('','',{pd})")
    add(f"SHAPE_DEFINITION_REPRESENTATION({pds},{rep})")
    add(f"PRODUCT_RELATED_PRODUCT_CATEGORY('part',$,({prod}))")
    return ("ISO-10303-21;\nHEADER;\n" f"FILE_DESCRIPTION(('{asc(title)}'),'2;1');\n"
            f"FILE_NAME('{asc(name)}.step','{stamp}',(''),(''),'wingstudy','wingstudy','');\n"
            "FILE_SCHEMA(('AUTOMOTIVE_DESIGN { 1 0 10303 214 1 1 1 1 }'));\nENDSEC;\nDATA;\n"
            + "\n".join(f"#{i + 1}={s};" for i, s in enumerate(E)) + "\nENDSEC;\nEND-ISO-10303-21;\n")


def cut_files(dest: Path | None = None) -> list[Path]:
    """Each pick's final half-wing as SVG and DXF outlines and a STEP solid (0.5 mm), 1:1 in mm, for the water jet.

    Same geometry as the atlas's cut-file button: leading edge straight along y = 0 (the rod line), root edge at x = 0,
    trailing edge through the solved stations with straight segments between them. Mirror for the other wing.
    """
    P = S.read_json(S.ROOT / "atlas" / "test-wings.json")
    dest = dest or S.ROOT / "docs" / "cut-files"
    dest.mkdir(parents=True, exist_ok=True)
    f = lambda v: f"{round(v, 3):g}"
    written = []
    for x in P["picks"]:
        o = x["optimized"]
        if not o or not o["stage"].startswith(("stage 2", "curve fit")):
            print(f"{x['role']} {x['id']}: no final design, no cut file")
            continue
        ch, hs = o["chords_mm"], o["half_span_mm"]
        pts = [(hs * j / (len(ch) - 1), c) for j, c in enumerate(ch) if c > 0]
        span = pts[-1][0]
        xy = [(0.0, 0.0), (span, 0.0)] + pts[::-1]
        name = f"test-wing-{x['role']}-{x['id']}-{round(hs)}mm"
        title = (f"{x['role']} test wing {x['id']}: final ({o['stage']}), {o['thrust']:.3f} N at {o['torque']:.3f} N·m, 1 Hz, "
                 f"half-span {round(hs)} mm, key {x['key']}. Half-wing, 1:1 mm, straight leading edge on top, root on the left; "
                 "mirror for the other wing.")
        M, H = 10, max(c for _, c in pts)
        d = "M" + " L".join(f"{f(px + M)},{f(py + M)}" for px, py in xy) + " Z"
        (dest / f"{name}.svg").write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{f(span + 2 * M)}mm" height="{f(H + 2 * M)}mm" '
            f'viewBox="0 0 {f(span + 2 * M)} {f(H + 2 * M)}">\n<title>{title}</title>\n'
            f'<path d="{d}" fill="none" stroke="#000" stroke-width="0.1"/>\n</svg>\n', encoding="utf-8")
        # DXF R12, millimetres, one LINE per edge; y flipped so the leading edge is on top in CAD as well
        seg = xy + [xy[0]]
        ents = "".join(f"0\nLINE\n8\nCUT\n10\n{f(a[0])}\n20\n{f(-a[1])}\n30\n0\n11\n{f(b[0])}\n21\n{f(-b[1])}\n31\n0\n"
                       for a, b in zip(seg, seg[1:]))
        (dest / f"{name}.dxf").write_text("0\nSECTION\n2\nHEADER\n9\n$INSUNITS\n70\n4\n0\nENDSEC\n"
                                          f"0\nSECTION\n2\nENTITIES\n{ents}0\nENDSEC\n0\nEOF\n", encoding="ascii")
        stamp = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime())
        (dest / f"{name}.step").write_text(step_text(xy, 0.5, name, title.replace("Half-wing, 1:1 mm, straight leading edge on top, root on the left",
                                                                                  "Half-wing solid, 0.5 mm sheet, 1:1 mm, leading edge on y = 0, chord toward -y"),
                                                     stamp), encoding="ascii")
        written += [dest / f"{name}.svg", dest / f"{name}.dxf", dest / f"{name}.step"]
        print(f"{name}: root {ch[0]:.0f} mm, tip {pts[-1][1]:.0f} mm, half-span {hs:.1f} mm, {len(pts)} stations")
    return written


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
    ap.add_argument("--smooth", nargs="*", help="curve-fit these picks (ids) and re-solve them on 21 x 12 at their 8 x 4 half-span")
    ap.add_argument("--resize", action="store_true", help="with --smooth: resize the half-span to the budget on 21 x 12 instead")
    ap.add_argument("--round-span", type=float, default=0, help="with --smooth: round the half-span to this many mm, "
                    "down or up, whichever is closer to --target N·m on 21 x 12")
    ap.add_argument("--target", type=float, help="with --round-span: torque to match (default: the top wing's final torque)")
    ap.add_argument("--sweep", action="store_true", help="solve every pick's final design at each frequency, both models and meshes")
    ap.add_argument("--fill-gaps", action="store_true", help="solve each pick at its own half-span where it has no share, then --pick")
    ap.add_argument("--cut", action="store_true", help="write each pick's final outline as SVG, DXF and STEP (0.5 mm solid) to docs/cut-files/")
    a = ap.parse_args(argv)
    if a.smooth:
        smooth(a.out, a.smooth, a.budget, a.workers, a.resize, a.round_span, a.target)
        return 0
    if a.sweep:
        sweep(a.out, a.workers)
        return 0
    if a.cut:
        cut_files()
        return 0
    if a.fill_gaps:
        P = S.read_json(S.ROOT / "atlas" / "test-wings.json")
        gaps(a.out, P["picks"], P["freqs"], a.workers)
        a.pick = True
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
