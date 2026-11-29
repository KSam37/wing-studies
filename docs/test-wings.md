# Wings chosen to build

Three FAAV wings (0.5 mm carbon sheet on a stiff leading edge) for the experiment: a top, a middle and a poor performer at a 1 N·m peak-torque budget. All three are sized to 1 N·m at 1 Hz, so at higher frequencies the same built wing runs above 1 N·m. The Top performing wings tab shows them with cut files.

Reproduce: `python -m wingstudy.test_wings` (the sweep, about 40 minutes on 21 workers), then `python -m wingstudy.test_wings --pick` (writes `atlas/test-wings.json`).

## Method

1. **Pool.** 60 distinct one-sheet outlines from the 8 × 4 atlas: the 10 best wings at 0.9–1 N·m at each of 0.75, 1, 1.25, 1.5 and 2 Hz, plus the 1 Hz population at thrust percentiles 0, 5, 15, …, 95. Two outlines count as distinct when their chords differ by at least 8 mm RMS, since the searches leave clusters of near-copies at the top.
2. **Sweep.** Each outline is solved at every frequency on 8 × 4, with its half-span resized (150–400 mm) until peak torque is 1 N·m. Shapes are thereby compared at equal torque.
3. **Eligible.** The wing solves within 1 N·m at every frequency (36 of 60), and at 1 Hz it reaches 0.95–1 N·m within one sheet (21 of those 36).
4. **Share** at a frequency = thrust ÷ the best thrust in the pool at that frequency.

## Rules and picks

| Role | Rule | Wing | 8 × 4 at 1 Hz, 1 N·m | Share at 0.75 / 1 / 1.25 / 1.5 / 2 Hz | Chord under 30 mm |
|---|---|---|---|---|---|
| Top | Highest worst-case share over all five frequencies | e5effbc5 | 2.85 N, 400 mm, 95th percentile | 93 / 99 / 98 / 98 / 98 % | 128 mm of span |
| Middle | 1 Hz thrust closest to halfway between top and poor (2.53 N); among near-ties (0.02 N), the most consistent share | ffc5210b | 2.53 N, 353 mm, 61st percentile | 95 / 87 / 88 / 91 / 92 % | 107 mm |
| Poor | Lowest 1 Hz thrust of the eligible wings | 7dac0faa | 2.22 N, 336 mm, 9th percentile | 85 / 77 / 75 / 91 / 59 % | none (80 mm tip) |

Percentiles are within the one-sheet FAAV wings at 0.9–1 N·m and 1 Hz on 8 × 4.

The best 1 Hz wing in the atlas (8a3e8172, 2.89 N) is not eligible. At 1.25 and 1.5 Hz it twists past the torsion model's 80° limit, and at 2 Hz it gives 2.20 N.

## Is the best 1 Hz wing also best at 2 Hz?

Not by 2 Hz. Rank correlation of thrust at 1 N·m with the 1 Hz ranking, over the 36 outlines solved everywhere:

| 0.75 Hz | 1.25 Hz | 1.5 Hz | 2 Hz |
|---|---|---|---|
| 0.46 | 0.82 | 0.43 | 0.14 |

The ranking holds to 1.25 Hz and is mostly reshuffled by 2 Hz. At 2 Hz and 1 N·m many wings sit at 76–80° tip twist, at the torsion model's limit, so the 2 Hz ranking is the least reliable.

## Spanwise flexion

The model holds the leading edge rigid, so it cannot price how much a long, thin outboard section bends. The picks bracket this: the top wing has 128 mm of span with chord under 30 mm, and the poor wing has none. If thin edges bend and lose thrust, the top wing will fall short of its prediction by more than the poor wing does. The test measures that.

## Optimization

Each pick then gets the fine-mesh optimization at 1 Hz and ≤ 1 N·m:

- **Stage 1:** pattern search on 22 stations (21 × 4 panels).
- **Stage 2:** recheck on 21 × 12, refit as a 6-point smooth curve, then search again.

| Role | After stage 1 | After stage 2 |
|---|---|---|
| Top | 2.81 N, 380 mm | 2.715 N at 0.999 N·m, 360 mm (`atlas/refine-top/1-free-span-seeds`) |
| Middle | 2.38 N at 1.000 N·m, 313 mm | running |
| Poor | 2.29 N at 0.999 N·m, 336 mm | running |

On the finer mesh the middle wing's torque rose to 1.10 N·m, so stage 1 shortened it from 353 to 313 mm. That leaves middle and poor only 4% apart. If stage 2 keeps them that close, the next wing by the middle rule replaces ffc5210b.
