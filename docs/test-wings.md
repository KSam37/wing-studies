# Wings chosen to build

Three FAAV wings (0.5 mm carbon sheet on a stiff leading edge) for the experiment: a top, a middle and a poor performer at a 1 N·m peak-torque budget, judged at 1 Hz. They are sized to 1 N·m at 1 Hz, so at higher frequencies the same built wing runs above 1 N·m. The Wings to build tab in the atlas lists them with cut files and plots each one against frequency. On the Wing map they are the stars.

Reproduce: `python -m wingstudy.test_wings` (the sweep, about 40 minutes on 21 workers), then `python -m wingstudy.test_wings --pick` (writes `atlas/test-wings.json`). Final designs, cut files and the frequency sweep follow below.

## Method

1. **Pool.** 60 distinct one-sheet outlines from the 8 × 4 atlas: the 10 best at 0.9–1 N·m at each of 0.75, 1, 1.25, 1.5 and 2 Hz, plus the 1 Hz population at thrust percentiles 0, 5, 15, …, 95. Two outlines count as distinct when their chords differ by at least 8 mm RMS.
2. **Sweep.** Each outline is solved on 8 × 4 at every frequency, with its half-span resized (150–400 mm) until peak torque is 1 N·m.
3. **Eligible.** At 1 Hz, the wing reaches 0.95–1 N·m within one 400 mm sheet.

## Rules and picks

| Role | Rule | Wing | 8 × 4 at 1 Hz, 1 N·m |
|---|---|---|---|
| Top | Highest 1 Hz thrust; among wings within 1 % of it, the shortest half-span | 8a3e8172 | 2.89 N, 400 mm, best in the atlas |
| Middle | 1 Hz thrust closest to halfway between top and poor (2.56 N); near-ties within 0.02 N go to the shorter span | 3530339b | 2.57 N, 342 mm, 68th percentile |
| Poor | Lowest 1 Hz thrust of the eligible wings | 7dac0faa | 2.22 N, 336 mm, 9th percentile |

Percentiles are within the one-sheet FAAV wings at 0.9–1 N·m and 1 Hz on 8 × 4. The Top tab also shows each wing's share of the best thrust at the other frequencies, for information. The top wing does not solve within 1 N·m at 1.25 or 1.5 Hz, where it twists past the torsion model's 80° limit.

## Is the best 1 Hz wing also best at 2 Hz?

Not by 2 Hz. Rank correlation of thrust at 1 N·m with the 1 Hz ranking, over the 36 outlines that solve at every frequency:

| 0.75 Hz | 1.25 Hz | 1.5 Hz | 2 Hz |
|---|---|---|---|
| 0.46 | 0.82 | 0.43 | 0.14 |

The ranking holds to 1.25 Hz and is mostly reshuffled by 2 Hz. At 2 Hz and 1 N·m many wings sit at 76–80° tip twist, the model's limit.

## Final designs

The rules pick outlines from the 8 × 4 atlas. The outlines cut from sheet come from a second step on the finer 21 × 12 mesh, at 1 Hz and ≤ 1 N·m:

- **Top:** full optimization. Stage 1 is a pattern search on 22 stations (21 × 4 panels). Stage 2 re-solves on 21 × 12, refits the outline as a 6-point smooth curve, and searches again.
- **Middle and poor:** curve fit only. A smooth curve through 6 control chords is fitted to the 8 × 4 outline and solved on 21 × 12, and the half-span is resized until peak torque is 1 N·m. This keeps them where the rules placed them: rounded copies of the chosen outlines, not optimized wings.

| Wing | 8 × 4 at 1 Hz | Final design, 21 × 12 at 1 Hz | Root / tip chord | Tip twist |
|---|---|---|---|---|
| Top 8a3e8172 | 2.89 N, 400 mm | 2.59 N at 0.997 N·m, 340 mm (optimized) | 200 / 20 mm | ±43° |
| Middle 3530339b | 2.57 N, 342 mm | 2.37 N at 0.998 N·m, 316 mm (curve fit) | 200 / 14 mm | ±33° |
| Poor 7dac0faa | 2.22 N, 336 mm | 2.18 N at 0.998 N·m, 306 mm (curve fit) | 200 / 80 mm | ±47° |

The order holds on the fine mesh: the top wing makes 9 % more thrust than the middle and 19 % more than the poor wing at the same torque.

Top wing, step by step: on 21 × 4 at 400 mm it started at 3.13 N but over budget; stage 1 shortened it to 2.49 N, then climbed to 2.58 N at 1.000 N·m. Stage 2 on 21 × 12 moved it to 2.587 N at 0.997 N·m and 340 mm, after which no ±5 mm chord or 10 mm span move improved it.

The finer mesh gives more torque for the same outline (5–25 % at 1 Hz, below), so a design resized to 1 N·m on 21 × 12 is shorter than on 8 × 4 and makes less thrust there. Compare thrust only between results on the same mesh.

Reproduce: `python -m wingstudy.test_wings --smooth 3530339b 7dac0faa`; for the top wing, `python -m wingstudy.refine_top` stage 1 and stage 2 (commands in `wingstudy/test_wings.py`); then `--pick`.

## Cutting the wings

[`docs/cut-files/`](cut-files/) holds each final half-wing at 1:1 in millimetres, as SVG and as DXF (R12, one `LINE` per edge on layer `CUT`). Both are a single closed outline: the leading edge is straight along the top (the rod line), the root edge is on the left, and the trailing edge runs through the 22 solved stations with straight segments between them. Mirror the file for the other wing. The SVG buttons on the Wings to build tab give the same SVG.

| File | Half-span | Root / tip chord |
|---|---|---|
| `test-wing-top-8a3e8172-340mm` | 340.0 mm | 200 / 20 mm |
| `test-wing-middle-3530339b-316mm` | 315.7 mm | 200 / 14 mm |
| `test-wing-poor-7dac0faa-306mm` | 305.9 mm | 200 / 80 mm |

All three fit one 400 mm sheet. The half-span is the modelled length from the root edge, which sits on the flapping axis, to the tip.

The build: the carbon rod is the leading edge and is flapped up and down; the 0.5 mm sheet pivots on the rod; the root edge is pinned at both corners on the flap axis and free to rotate there. This is the chordwise model (`t0.50`), so the chordwise results below apply. Two differences remain:

- The model clamps the root (zero pitch and zero twist gradient at the root). Corner pins hold only the pitch, so the real sheet can warp more near the root and should twist slightly more inboard, giving slightly less torque and thrust. Inboard strips have short moment arms, so the effect should be small; it is not quantified.
- The model holds the leading edge straight. The real rod bends along the span, and no current model combines a bending rod with a sheet that pivots on it.

The 1 N·m budget depends on the sheet pivoting. If it were bonded or clamped to the tube, it could hardly twist, and the model puts these wings at 1.7–3.3 N·m at 1 Hz (next section).

Regenerate: `python -m wingstudy.test_wings --cut`.

## Frequency sweep and spanwise flexion

`python -m wingstudy.test_wings --sweep` solves each final design as built (outline and half-span fixed) at 0.75, 1, 1.25, 1.5 and 2 Hz with two structural models on two meshes, 20 solves per wing, 60 in all. All 60 passed the time-step check (50 steps per cycle, 4 cycles, halved up to twice). Results are in `atlas/test-wings-sweep.json` and on the Wings to build tab; on the Wing map these rows are the stars.

- **Chordwise:** the atlas model and the FAAV build. A 0.5 mm sheet pivots on a rigid leading edge and only the sheet twists.
- **Spanwise, clamped to a rod:** the same sheet on a 5/3 mm carbon tube that bends along the span (finite rotations) but does not rotate. The sheet can then pitch only by bending its own chord behind the tube (an equivalent spring, k = 3EI/c), so it barely twists.
- **8 × 4** is the atlas baseline (the final outline read at the atlas's 9 stations); **21 × 12** is the fine mesh at the 22 solved stations.

The solver has no model of a sheet that pivots freely on a tube that also bends, which is the real build if its tube flexes. The two models bracket it: the build pitches like the chordwise model, and its tube bends like the spanwise one.

Chordwise, 21 × 12 (thrust in N / peak torque in N·m):

| Wing | 0.75 Hz | 1 Hz | 1.25 Hz | 1.5 Hz | 2 Hz |
|---|---|---|---|---|---|
| Top | 1.63 / 0.83 | 2.59 / 1.00 | 3.56 / 1.11 | 4.46 / 1.19 | 5.96 / 1.33 |
| Middle | 1.43 / 0.78 | 2.37 / 1.00 | 3.40 / 1.17 | 4.43 / 1.31 | 5.82 / 1.39 |
| Poor | 1.51 / 0.88 | 2.18 / 1.00 | 2.88 / 1.11 | 3.65 / 1.20 | 5.62 / 1.41 |

- **Frequency.** From 1 to 2 Hz thrust rises 2.3–2.6 times but torque only 33–41 %, because the sheet twists more and unloads: the top wing's tip goes from ±43° to ±71°. At 2 Hz the top wing reaches ±71°, close to the model's 80° limit, so treat its 2 Hz numbers with care.
- **Order.** Top beats middle beats poor from 1 to 2 Hz, but the gap closes: 19 % between top and poor at 1 Hz, 6 % at 2 Hz. At 0.75 Hz the poor wing beats the middle one.
- **Mesh.** 8 × 4 reads low. At 1 Hz it gives 4 % less thrust and 5–7 % less torque for the top and middle wings, and 16 % less thrust and 20 % less torque for the poor wing, whose wide tip the coarse mesh resolves worst. At 2 Hz the shortfall is 12–20 % in thrust and 19–25 % in torque, and on 8 × 4 the poor wing comes out ahead of the top one. The 8 × 4 ranking is reliable near 1 Hz, not at 2 Hz.
- **Clamped to a bending rod.** Tip twist drops to under 1° for the top and middle wings and to ±15° for the poor wing at 1 Hz, so the wings act almost rigid. At 1 Hz thrust rises 1.3–2.2 times and torque 1.7–3.3 times, well over budget, and the poor wing makes the most thrust (4.85 N at 3.25 N·m). The two meshes agree within about 5 % in this model. The thin edges matter less here than the lost pitch: the top and middle wings, with 20 and 14 mm tips, barely twist, while the 80 mm-tip poor wing still does.

The leading edge stays straight in the chordwise model, so it says nothing about how much a long, thin outboard section bends. The Top tab lists, for each pick, the length of span where the chord is under 30 mm; the poor wing has none.

## How the optimization can lower thrust

The first plan optimized every pick on the fine mesh at 1 Hz and ≤ 1 N·m. Both stages accept a move only if it raises thrust while staying within 1 N·m. A wing that starts a stage over budget first gets shorter (in 10 to 20 mm steps), and only then climbs.

Thrust can still come out lower than the 8 × 4 number, because the finer mesh gives higher torque for the same outline. The poor wing showed this:

1. Stage 1 left it at 2.29 N and 0.999 N·m on 21 × 4.
2. Re-solved on 21 × 12 as a smooth curve, it gave 2.66 N but 1.23 N·m.
3. Two 20 mm span cuts brought it to 2.10 N at 0.97 N·m.
4. The search then climbed to 2.198 N at 0.999 N·m, 296 mm half-span.

Optimizing the middle and poor wings would also move them away from the outlines the rules picked, so they are only curve-fitted (above).
