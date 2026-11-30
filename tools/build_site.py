"""Build the FAAV Wing Studies website into _site/ (what GitHub Pages serves).

    python tools/build_site.py            # -> _site/index.html, _site/atlas/index.html, media, files

The atlas page is a build artifact: its data comes from atlas/data/*.json, so nobody
edits (or merge-conflicts on) a 12 MB HTML file. The same output also works offline:
open _site/atlas/index.html directly, no server needed.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))
import atlas_data  # noqa: E402
from wingstudy.studies import atlas as study_atlas  # noqa: E402

REPO_URL = "https://github.com/KSam37/wing-studies"
TEMPLATE = ROOT / "wingstudy" / "elastic_atlas.html"


def _js(obj) -> str:
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=False, allow_nan=False).replace("</", "<\\/")


def _commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                              text=True, check=True).stdout.strip()
    except Exception:
        return "local"


def landing_figure(D: dict, max_points: int = 9000) -> dict:
    """Data for the landing page's background figure: a sample of the atlas's thrust-torque
    points (verified / settled only) and the observed frontier."""
    C = D["cols"]
    good = {i for i, s in enumerate(D["statuses"]) if s in ("verified", "ok")}
    # The elastic campaigns share one root chord, stroke and speed; the older rigid catalog
    # spans much larger wings and would squash the figure, so it is left out of this plate.
    campaign = {i for i, st in enumerate(D["studies"]) if st["id"] != "catalog"}
    pts = [(q, t) for q, t, s, st in zip(C["Q"], C["T"], C["S"], C["s"])
           if s in good and st in campaign and q is not None and t is not None and q > 0 and t > 0]
    qs, ts = sorted(p[0] for p in pts), sorted(p[1] for p in pts)
    qmax, tmax = qs[int(.99 * (len(qs) - 1))], ts[int(.99 * (len(ts) - 1))]
    inside = [p for p in pts if p[0] <= qmax and p[1] <= tmax]
    step = max(1, len(inside) // max_points)
    sample = [[round(q, 4), round(t, 4)] for q, t in inside[::step]]
    frontier, best = [], -1.0
    for q, t in sorted(inside):
        if t > best:
            best = t
            frontier.append([round(q, 4), round(t, 4)])
    return {"scatter": sample, "frontier": frontier, "axes": [round(qmax, 3), round(tmax, 3)]}


def study_queue() -> list[dict]:
    """One row per study folder for the builder's queue view (valid specs only)."""
    from wingstudy.studies import spec as S
    rows = []
    for folder in sorted((ROOT / "studies").glob("*/")):
        try:
            spec = S.read_json(folder / "spec.json")
        except (OSError, ValueError):
            continue
        if S.validate(spec):
            continue
        status = S.read_json(folder / "status.json") if (folder / "status.json").exists() else {}
        counts = None
        if (folder / "results.json").exists():
            counts = S.read_json(folder / "results.json").get("counts")
        rows.append({"id": spec["id"], "title": spec["title"], "author": spec["author"], "kind": spec["kind"],
                     "parent": spec.get("parent"), "cases": S.case_count(spec), "state": status.get("state", "proposed"),
                     "done": status.get("done"), "counts": counts})
    rows.sort(key=lambda r: r["id"], reverse=True)
    return rows


def build(out: Path) -> None:
    now = dt.datetime.now(dt.timezone.utc)
    commit = _commit()
    D = atlas_data.assemble(ROOT / "atlas" / "data")
    dropped = atlas_data.drop_models(D)
    if dropped:
        print(f"left out {dropped} rows of {', '.join(atlas_data.DROPPED_MODELS)} (not a standard sheet)")
    atlas_data.attach_evolution(D, ROOT / "atlas" / "media")
    atlas_data.attach_run_dates(D)
    planned = study_atlas.completed(ROOT / "studies")
    if planned:
        print(f"planned studies: {len(planned)} ({study_atlas.merge(D, planned)} map rows)")
    fav = ROOT / "atlas" / "favorites.json"
    D["favorites"] = json.loads(fav.read_text(encoding="utf-8")).get("favorites", []) if fav.exists() else []
    # wingstudy.refine_top runs, one folder each under atlas/refine-top/: stage1.json (tripled chord stations,
    # 21 x 4), stage2.json (21 x 12 and smooth curve), baseline.json (the starting wings on 21 x 12)
    runs = sorted(d for d in (ROOT / "atlas" / "refine-top").glob("*") if d.is_dir())
    for key, name in (("refine_top", "stage1"), ("refine_curve", "stage2"), ("refine_baseline", "baseline")):
        parts = [json.loads((d / f"{name}.json").read_text(encoding="utf-8")) for d in runs if (d / f"{name}.json").exists()]
        if parts:
            D[key] = {**parts[0], "runs": [d.name for d in runs], "seeds": [s for x in parts for s in x["seeds"]]}
    # wingstudy.optimize_tops runs (atlas/fine-top/<run>/summary.json): each top wing searched straight on 21 x 12 as a
    # smooth curve. Same seed format as stage2, so they join refine_curve; each seed's recheck is the top wing itself on
    # that mesh, which the Top tab compares the optimized wing against (fine_pick, by source key).
    fine = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((ROOT / "atlas" / "fine-top").glob("*/summary.json"))]
    if fine:
        rc = D.get("refine_curve") or {**fine[-1], "runs": [], "seeds": []}
        by_id = {x["id"]: x for x in rc["seeds"]}
        for x in (q for f in fine for q in f["seeds"]):
            by_id[x["id"]] = x                                  # a later run of the same seed replaces the earlier one
        D["refine_curve"] = {**rc, "seeds": list(by_id.values())}
        D["fine_pick"] = {x["source"]["key"]: {"id": x["id"], "numerics": x.get("numerics"),
                                               **{k: x["recheck"].get(k) for k in ("status", "thrust", "torque", "tip_twist", "span")}}
                          for f in fine for x in f["seeds"] if x.get("recheck") and (x.get("source") or {}).get("key")}
        print(f"fine-mesh optimized top wings: {sum(len(f['seeds']) for f in fine)} seeds in {len(fine)} runs")
    n = study_atlas.merge_refinement(D, [D.get("refine_top"), D.get("refine_curve")])
    if n:
        print(f"optimized shapes: {n} map rows")
    ff = ROOT / "atlas" / "frontier-fine.json"      # wingstudy.frontier_fine output: the frontier on 21 x 12
    if ff.exists():
        print(f"frontier re-solves: {study_atlas.merge_frontier(D, json.loads(ff.read_text(encoding='utf-8')))} map rows")
    fs = ROOT / "atlas" / "frequency-sweep.json"    # wingstudy.frequency_sweep --mesh 8 4: optimized wings at every frequency
    if fs.exists():
        D["frequency_sweep"] = json.loads(fs.read_text(encoding="utf-8"))
        n = study_atlas.merge_optimized_search_mesh(D, D["frequency_sweep"])
        if n:
            print(f"optimized shapes on 8 x 4: {n} map rows")
    tw = ROOT / "atlas" / "test-wings.json"          # wingstudy.test_wings --pick: the three wings chosen to build
    if tw.exists():
        D["test_wings"] = json.loads(tw.read_text(encoding="utf-8"))
        print(f"wings chosen to build: {', '.join(x['role'] + ' ' + x['id'] for x in D['test_wings']['picks'])}")
    tws = ROOT / "atlas" / "test-wings-sweep.json"    # wingstudy.test_wings --sweep: the three wings against frequency
    if tws.exists():
        D["test_wings_sweep"] = json.loads(tws.read_text(encoding="utf-8"))
        print(f"wings to build, frequency sweep: {len(D['test_wings_sweep']['rows'])} solves, "
              f"{study_atlas.merge_test_wings(D, D['test_wings_sweep'])} map rows")
    fx = ROOT / "atlas" / "freq-explore.json"       # wingstudy.freq_explore output: top shapes at higher frequencies
    if fx.exists():
        print(f"higher frequencies on 8 x 4: {study_atlas.merge_freq_explore(D, json.loads(fx.read_text(encoding='utf-8')))} map rows")
    for bp in sorted((ROOT / "atlas" / "bayes").glob("*.json")):   # wingstudy.bayes_search runs (tools/bayes_queue.sh)
        print(f"Bayesian search {bp.stem}: {study_atlas.merge_bayes(D, json.loads(bp.read_text(encoding='utf-8')))} map rows")
    # wingstudy.refine_top --search-mesh runs, one folder each under atlas/optimize-8x4/ (summary.json): the top wings
    # optimized as smooth outlines on the 8 x 4 search mesh, so they rank with everything else
    for d in sorted(x for x in (ROOT / "atlas" / "optimize-8x4").glob("*") if x.is_dir()):
        sm = d / "summary.json"
        if sm.exists():
            n = study_atlas.merge_refinement(D, [json.loads(sm.read_text(encoding="utf-8"))], {
                "id": f"optimize-8x4-{d.name}", "label": f"Optimized on the 8 × 4 search mesh ({d.name})",
                "short": f"Optimized on 8 × 4 ({d.name})",
                "about": "The best FAAV wing under each torque budget, re-described as a smooth curve through 6 control "
                         "chords and optimized on the 8 × 4 search mesh (wingstudy.refine_top --search-mesh).",
                "evolution_note": "The starting wing (8 × 4), then every accepted step of the smooth-curve search on the same "
                                  "8 × 4 mesh, so every step compares directly."})
            print(f"optimized on 8 x 4 ({d.name}): {n} map rows")
    from wingstudy import shapes
    new = shapes.assign(D, ROOT / "atlas" / "shape-ids.json")   # permanent shape numbers; append-only registry
    print(f"wing shapes: {len(set(x for x in D['cols']['g'] if x)):,} ({new:,} newly numbered)")
    mp = ROOT / "atlas" / "mesh-pairs.json"         # wingstudy.mesh_pairs output: 8 x 4 against finer meshes, same wings
    if mp.exists():
        D["mesh_pairs"] = json.loads(mp.read_text(encoding="utf-8"))
    ml = ROOT / "atlas" / "mesh-ladder.json"        # wingstudy.mesh_ladder output: the recommended wings on finer meshes
    if ml.exists():
        D["mesh_ladder"] = json.loads(ml.read_text(encoding="utf-8"))
    tm = ROOT / "atlas" / "top-media.json"          # wingstudy.top_media output: animations of the Top-tab performers
    if tm.exists():
        D["media"] = {**(D.get("media") or {}), **{k: {n: v[n] for n in ("main", "front", "top", "poster")}
                                                  for k, v in json.loads(tm.read_text(encoding="utf-8")).items()}}
    gifs = ROOT / "atlas" / "media" / "refine-top"   # wingstudy.refine_top --gif output
    D["refine_gifs"] = sorted(g.stem for g in gifs.glob("*.gif")) if gifs.exists() else []
    D["built"] = now.strftime("%Y-%m-%d %H:%M UTC")
    D["build_id"] = f"{now:%Y%m%d%H%M%S}-{commit}"

    if out.exists():
        shutil.rmtree(out)
    (out / "atlas").mkdir(parents=True)

    page = TEMPLATE.read_text(encoding="utf-8").replace("/*__ATLAS_DATA__*/", _js(D))
    (out / "atlas" / "index.html").write_text(page, encoding="utf-8", newline="\n")
    for sub in ("media", "files"):
        src = ROOT / "atlas" / sub
        if src.exists():
            shutil.copytree(src, out / "atlas" / sub)

    site = {"wings": len(D["cols"]["s"]) + sum(1 for p in D.get("span_comparisons", [])
                                               for k in ("baseline", "spanwise") if isinstance(p.get(k), dict)
                                               and p[k].get("mean_thrust_N") is not None),
            "studies": len(D["studies"]), "top": len(D["winners"]),
            "span_pairs": len(D.get("span_comparisons", [])), **landing_figure(D)}
    landing = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
    landing = (landing.replace("/*__SITE_DATA__*/", _js(site)).replace("__REPO__", REPO_URL)
               .replace("__BUILT__", f"{D['built']} ({commit})"))
    (out / "index.html").write_text(landing, encoding="utf-8", newline="\n")
    (out / ".nojekyll").write_text("", encoding="utf-8")

    # study builder and queue (site/new): validator constants come from spec.py, never a second copy
    from wingstudy.studies import run as study_run, spec as study_spec
    builder = {"limits": study_spec.limits(), "seconds": study_run.SECONDS, "repo": REPO_URL,
               "studies": study_queue(), "built": D["built"]}
    (out / "new").mkdir()
    page = (ROOT / "site" / "new" / "index.html").read_text(encoding="utf-8").replace("/*__BUILDER_DATA__*/", _js(builder))
    (out / "new" / "index.html").write_text(page, encoding="utf-8", newline="\n")
    shutil.copy2(ROOT / "site" / "new" / "spec.js", out / "new" / "spec.js")

    size = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
    print(f"built {out} ({size / 1e6:.1f} MB): {len(D['cols']['s']):,} atlas rows, build {D['build_id']}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=ROOT / "_site")
    build(ap.parse_args(argv).out)


if __name__ == "__main__":
    main()
