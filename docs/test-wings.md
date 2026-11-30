# Wings chosen to build

Three FAAV wings (0.5 mm carbon sheet on a stiff leading edge) for the experiment: a top, a middle and a poor performer at a 1 N·m peak-torque budget, judged at 1 Hz. They were picked at 1 N·m on the 8 × 4 mesh; on the finer 21 × 12 mesh the final designs read 1.14–1.16 N·m at 1 Hz, and more at higher frequencies. The Wings to build tab in the atlas lists them with cut files and plots each one against frequency. On the Wing map they are the stars.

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

The rules pick outlines from the 8 × 4 atlas at 1 N·m. A finer mesh reads more torque for the same outline (about 11 % more for the top wing), so the final designs are not held to 1 N·m on the fine mesh. Each wing's limit is its own torque there:

- **Top: optimized from its pick as seed.** Stage 1 redescribes the outline on 22 stations and solves it on 21 × 4; stage 2 refits it as a smooth curve through 6 control chords on 21 × 12. On each mesh the seed's own torque is the limit. Each round tries ±10 mm (then ±5 mm) on every chord and ±20 mm (then ±10 mm) on the half-span, and keeps the move that raises thrust most without taking torque past the limit. Nothing is cut first to get back under the coarse-mesh budget (`refine_top --limit-from-start`).
- **Middle and poor: not optimized.** A smooth curve through 6 control chords is fitted to the 8 × 4 outline and solved on 21 × 12.
- **Half-spans are multiples of 10 mm.** The top wing's already is (400 mm). The middle and poor wings are rounded down or up from their 8 × 4 half-span, whichever solves closer to the top wing's torque on 21 × 12 (`test_wings --smooth ... --round-span 10`).

| Wing | 8 × 4 pick at 1 Hz | Final design, 21 × 12 at 1 Hz | Root / tip chord |
|---|---|---|---|
| Top 8a3e8172 | 2.89 N at 1.000 N·m, 400 mm | 3.22 N at 1.138 N·m, 400 mm | 200 / 10 mm |
| Middle 3530339b | 2.57 N at 1.000 N·m, 342 mm | 2.91 N at 1.155 N·m, 350 mm (up from 342; 340 mm gives 2.76 N at 1.114 N·m) | 200 / 14 mm |
| Poor 7dac0faa | 2.22 N at 0.957 N·m, 336 mm | 2.52 N at 1.155 N·m, 330 mm (down from 336; 340 mm gives 2.69 N at 1.232 N·m) | 200 / 80 mm |

The top wing's search found nothing. On 21 × 4 the seed read 3.13 N at 1.108 N·m, and on 21 × 12, as a smooth curve, 3.22 N at 1.138 N·m. On neither mesh did any ±10 or ±5 mm chord move or 10 mm span move raise thrust without raising torque, so the final top wing is its pick, smoothed. The half-span is capped at 400 mm (one sheet), so it could not grow.

The order holds on the fine mesh: top 3.22 N, middle 2.91 N, poor 2.52 N, at 1.14–1.16 N·m.

Reproduce: `python -m wingstudy.refine_top --seeds outputs/test-wings/seeds-c.json --sheet-only --limit-from-start --out outputs/test-wings/stage1-limit`, then `--from outputs/test-wings/stage1-limit/summary.json --chord-panels 12 --curve 6 --limit-from-start --out outputs/test-wings/stage2-limit`; `python -m wingstudy.test_wings --smooth 3530339b 7dac0faa --round-span 10`; then `--pick`.

## Cutting the wings

[`docs/cut-files/`](cut-files/) holds each final half-wing at 1:1 in millimetres, as SVG and as DXF (R12, one `LINE` per edge on layer `CUT`). Both are a single closed outline: the leading edge is straight along the top (the rod line), the root edge is on the left, and the trailing edge runs through the 22 solved stations with straight segments between them. Mirror the file for the other wing. The SVG buttons on the Wings to build tab give the same SVG.

| File | Half-span | Root / tip chord |
|---|---|---|
| `test-wing-top-8a3e8172-400mm` | 400 mm | 200 / 10 mm |
| `test-wing-middle-3530339b-350mm` | 350 mm | 200 / 14 mm |
| `test-wing-poor-7dac0faa-330mm` | 330 mm | 200 / 80 mm |

All three fit one 400 mm sheet; the top wing uses its full length. Its 10 mm tip is the narrowest edge to cut. The half-span is the modelled length from the root edge, which sits on the flapping axis, to the tip.

The build: the carbon rod is the leading edge and is flapped up and down; the 0.5 mm sheet pivots on the rod; the root edge is pinned at both corners on the flap axis and free to rotate there. This is the chordwise model (`t0.50`), so the chordwise results below apply. Where the model and the build differ is set out in [What the models assume](#what-the-models-assume).

The torque numbers depend on the sheet pivoting. If it were bonded or clamped to the tube, it could hardly twist, and the model puts the wings far higher (spanwise results in the frequency sweep below).

Regenerate: `python -m wingstudy.test_wings --cut`.

## What the models assume

Every number in this document comes from one of two structural models coupled to Ptera's unsteady vortex-lattice method (UVLM). Neither is validated against the physical wings yet; the water-tank tests are that check.

**Common to both**

- **Flow.** Inviscid, attached flow in water at 0.5 m/s inflow. No flow separation, leading-edge vortex or viscous drag (including the rod's own drag).
- **Motion.** One wing, flapped about its root on the prescribed −26° to +34° stroke at the stated frequency. Thrust is the cycle mean; torque is the peak fluid moment about the root. It is not motor torque: it leaves out the wing's own inertia and any linkage. Two wings are taken as 2 × one wing, with no interaction between them.
- **Sheet.** 0.5 mm plain-weave carbon, assumed E = 50 GPa, G = 4.5 GPa, 1550 kg/m³. These are estimates, not measured laminate values.
- **Chord sections stay straight.** Neither model bends the sheet along the chord: no camber. Each spanwise strip moves as a flat plate.
- **Root.** Clamped to the flapping hub: zero pitch and zero rate of change of pitch at the root.
- **Not modelled.** Camber, span stretching, in-plane bending, full laminate bend–twist coupling, contact.
- **Checks.** "Verified" means the result held when the time step was halved (up to twice). That is numerical repeatability, not physical accuracy.

**Chordwise model** (`t0.50`, all chordwise results and every atlas FAAV wing)

- The leading edge is rigid and stays straight and in place: the rod neither bends nor twists.
- Each strip pitches about the leading edge, resisted only by the sheet's torsional stiffness (G·c·t³/3) plus a warping term. This is what "chordwise" means here: twist, not chordwise bending.
- Pitch is capped at 80°.
- Matches the build in how the sheet pivots on the rod. Differs in three ways: the real rod bends, the real sheet cambers, and the real root is pinned at its two corners rather than clamped (it can warp more near the root, so inboard twist is probably slightly underestimated).

**Spanwise model, sheet clamped to the rod** (`t0.50r` with span bending, the dashed lines in the sweep)

- The 5/3 mm carbon tube (assumed E = 120 GPa) bends along the span with finite rotations, but does not rotate about its own axis.
- The sheet is clamped to the tube. It can pitch only through an equivalent spring for chordwise bending behind the tube (k = 3·E·I/c, a tip-loaded cantilever). The strip stays flat, so this stands in for chordwise bending without modelling its shape.
- That spring is stiff for 0.5 mm carbon, so the sheet barely twists and the wing acts almost rigid.
- Guards: 75° span slope, 80° pitch, tip deflection below 95 % of the span.
- Does not match the build, where the sheet pivots on the rod. It shows what a bonded or clamped sheet would do and how much the rod bends.

**What no current model covers.** A sheet that pivots freely on a rod that bends along the span, with the sheet also bending along the chord. That is the real build. Its behaviour should sit between the two models: it twists like the chordwise model, and its leading edge bends like the spanwise one.

## Frequency sweep and spanwise flexion

**Being re-run for the final designs above.** The numbers in this section are for the earlier designs (340, 316 and 306 mm, resized to 1 N·m on 21 × 12) and will be replaced.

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
