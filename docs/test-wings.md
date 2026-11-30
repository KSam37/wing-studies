# Wings chosen to build

Three FAAV wings (0.5 mm carbon sheet on a stiff leading edge) for the experiment: a top, a middle and a poor performer at a 1 N·m peak-torque budget, judged at 1 Hz. They are sized to 1 N·m at 1 Hz, so at higher frequencies the same built wing runs above 1 N·m. The Wings to build tab in the atlas lists them with cut files and plots each one against frequency. On the Wing map they are the stars.

Reproduce: `python -m wingstudy.test_wings` (the sweep, about 40 minutes on 21 workers), then `python -m wingstudy.test_wings --pick` (writes `atlas/test-wings.json`).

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

## Spanwise flexion

The model holds the leading edge rigid, so it cannot say how much a long, thin outboard section bends. The Top tab lists, for each pick, the length of span where the chord is under 30 mm. The poor wing has none (its tip is 80 mm wide), so the set brackets this question.

## Final designs

The rules pick outlines from the 8 × 4 atlas. The outlines cut from sheet come from a second step on the finer 21 × 12 mesh, at 1 Hz and ≤ 1 N·m:

- **Top:** full optimization. Stage 1 is a pattern search on 22 stations (21 × 4 panels). Stage 2 re-solves on 21 × 12, refits the outline as a 6-point smooth curve, and searches again.
- **Middle and poor:** curve fit only. A smooth curve through 6 control chords is fitted to the 8 × 4 outline and solved on 21 × 12, and the half-span is resized until peak torque is 1 N·m. This keeps them where the rules placed them: rounded copies of the chosen outlines, not optimized wings.

| Wing | 8 × 4 at 1 Hz | Final design, 21 × 12 at 1 Hz |
|---|---|---|
| Top 8a3e8172 | 2.89 N, 400 mm | running |
| Middle 3530339b | 2.57 N, 342 mm | 2.37 N at 0.998 N·m, 316 mm (curve fit) |
| Poor 7dac0faa | 2.22 N, 336 mm | 2.18 N at 0.998 N·m, 306 mm (curve fit) |

The finer mesh gives about 12–20 % more torque for the same outline, so a design resized to 1 N·m on 21 × 12 is shorter than on 8 × 4 and makes less thrust there. Compare thrust only between results on the same mesh.

Reproduce: `python -m wingstudy.test_wings --smooth 3530339b 7dac0faa`; for the top wing, `python -m wingstudy.refine_top` stage 1 and stage 2 (commands in `wingstudy/test_wings.py`); then `--pick`.

## Frequency sweep and spanwise flexion

`python -m wingstudy.test_wings --sweep` solves each final design as built (outline and half-span fixed) at 0.75, 1, 1.25, 1.5 and 2 Hz with two structural models on two meshes, 60 solves per wing:

- **Chordwise:** the atlas model. A 0.5 mm sheet pivots on a rigid leading edge and only the sheet twists.
- **Spanwise + rod:** the same sheet behind a 5/3 mm carbon tube that bends along the span (finite rotations). The sheet pitches freely behind the rod.
- **8 × 4** is the atlas baseline; **21 × 12** is the fine mesh. Both solve the same outline.

The output is `atlas/test-wings-sweep.json`. The Wings to build tab plots thrust and torque against frequency for each wing, 8 × 4 against 21 × 12 and chordwise against spanwise, and tabulates how much spanwise flexion changes each wing's thrust and torque.

## How the optimization can lower thrust

Each pick then gets the fine-mesh optimization at 1 Hz and ≤ 1 N·m:

- **Stage 1:** pattern search on 22 stations (21 × 4 panels).
- **Stage 2:** recheck on 21 × 12, refit as a 6-point smooth curve, then search again.

Both stages accept a move only if it raises thrust while staying within 1 N·m. A wing that starts a stage over budget first gets shorter (in 10 to 20 mm steps), and only then climbs.

Thrust can still come out lower than the 8 × 4 number, because the finer mesh gives higher torque for the same outline. The poor wing shows this:

1. Stage 1 left it at 2.29 N and 0.999 N·m on 21 × 4.
2. Re-solved on 21 × 12 as a smooth curve, it gave 2.66 N but 1.23 N·m.
3. Two 20 mm span cuts brought it to 2.10 N at 0.97 N·m.
4. The search then climbed to 2.198 N at 0.999 N·m, 296 mm half-span.

Compare thrust only between results on the same mesh.
