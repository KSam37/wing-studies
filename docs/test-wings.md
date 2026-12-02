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

Percentiles are within the one-sheet FAAV wings at 0.9–1 N·m and 1 Hz on 8 × 4.

**How close each wing is to the best at its own torque.** The Wings to build tab takes each final design as built (chordwise, 8 × 4, the star on the Wing map) at every frequency, and divides its thrust by the best other verified one-sheet FAAV wing with a 200 mm root on 8 × 4 at that frequency with the same or lower peak torque. 100 % means nothing in the atlas beats it at that torque or less.

| Wing | 0.75 Hz | 1 Hz | 1.25 Hz | 1.5 Hz | 2 Hz |
|---|---|---|---|---|---|
| Top | 99 % | 100 % | 100 % | 100 % | 98 % |
| Middle | 89 % | 92 % | 91 % | 92 % | 93 % |
| Poor | 83 % | 78 % | 79 % | 90 % | – (did not verify) |

Every wing it is compared with is a full 400 mm sheet (397 mm in one case). An earlier version of this column resized each 8 × 4 pick to 1 N·m at each frequency and compared it with the best wing at 1 N·m; where the resize could not reach 1 N·m (the top wing at 2 Hz stopped at 197 mm and 0.62 N·m), that gave misleading figures such as 44 %.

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

[`docs/cut-files/`](cut-files/) holds each final half-wing at 1:1 in millimetres, as SVG and as DXF (R12, one `LINE` per edge on layer `CUT`), and as a STEP solid (AP214): the same outline extruded to 0.5 mm, leading edge on y = 0 with the chord toward −y. Both are a single closed outline: the leading edge is straight along the top (the rod line), the root edge is on the left, and the trailing edge runs through the 22 solved stations with straight segments between them. Mirror the file for the other wing. The SVG and STEP buttons on the Wings to build tab give the same files; the wing inspector on the map has both buttons for any wing (STEP always 0.5 mm).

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

`python -m wingstudy.test_wings --sweep` solves each final design as built (outline and half-span fixed) at 0.75, 1, 1.25, 1.5 and 2 Hz with two structural models on two meshes: 20 solves per wing, 60 in all. 59 passed the time-step check (50 steps per cycle, 4 cycles, step halved up to twice). The poor wing at 2 Hz, chordwise on 8 × 4, did not settle and is left out. Results are in `atlas/test-wings-sweep.json` and on the Wings to build tab; on the Wing map these rows are the numbered stars. The two models are described in [What the models assume](#what-the-models-assume).

Chordwise, 21 × 12 (thrust in N / peak torque in N·m):

| Wing | 0.75 Hz | 1 Hz | 1.25 Hz | 1.5 Hz | 2 Hz |
|---|---|---|---|---|---|
| Top, 400 mm | 2.15 / 1.01 | 3.22 / 1.14 | 4.21 / 1.22 | 5.06 / 1.29 | 6.13 / 1.32 |
| Middle, 350 mm | 1.83 / 0.95 | 2.91 / 1.16 | 3.99 / 1.31 | 4.73 / 1.31 | 6.05 / 1.40 |
| Poor, 330 mm | 1.74 / 0.99 | 2.52 / 1.16 | 3.40 / 1.31 | 4.42 / 1.47 | 7.10 / 1.79 |

- **Frequency.** From 1 to 2 Hz the top wing's thrust rises 1.9 times while its torque rises only 16 %, because the sheet twists more and unloads: tip twist goes from ±54° to ±77°, close to the model's 80° limit. The middle wing behaves the same way (thrust 2.1 times, torque +21 %). The poor wing, with its wide 80 mm tip, twists less (±48° to ±56°) and its torque climbs 54 %.
- **Order.** Top beats middle beats poor from 0.75 to 1.5 Hz. At 1 Hz the top wing makes 11 % more thrust than the middle and 28 % more than the poor wing at about the same torque. At 2 Hz the poor wing makes the most thrust (7.10 N), but at 1.79 N·m against the top wing's 1.32 N·m.
- **Mesh.** 8 × 4 reads low. At 1 Hz it gives 8–10 % less thrust and 10–11 % less torque for the top and middle wings, and 16 % less thrust and 21 % less torque for the poor wing, whose wide tip the coarse mesh resolves worst. At 2 Hz the top and middle wings read 20–23 % less torque on 8 × 4. The three wings keep their order on 8 × 4 at 1 Hz.
- **Clamped to a bending rod.** Tip twist drops to under 1° for the top and middle wings and to ±15° for the poor wing at 1 Hz, so the wings act almost rigid. At 1 Hz thrust rises 1.5–2.4 times and torque 2.0–3.4 times, to 2.4–4.0 N·m. The two meshes agree within about 8 % in this model. This is what a bonded or clamped sheet would do, not the build.

## Body cutout

The built top wing has a cutout at the root leading-edge corner so it clears the body (`test-wing-top-8a3e8172-400mm_edited.step`). The cutout follows a 252.5 mm arc from the leading edge at 25 mm span to the root edge, 157.8 mm behind the leading edge, which leaves about 40 mm of chord at the root. The same cutout is applied to all three wings in `python -m wingstudy.test_wings --sweep` (`BODY_CUT_MM`). The solver gets extra stations at 0, 5, 10, 15, 20 and 25 mm, each with its leading edge set back and its chord shortened; the outline's own stations continue from 30 mm out. The 2 mm holes, the 7 × 2 mm leading-edge notch and the 1–3 mm corner radii are left out.

The result depends on how the sheet is held at the root, and the strip model cannot resolve it. Inboard of 25 mm the sheet is a neck 40–90 mm wide between the root trailing-edge pin and the first rod hole at 28 mm. Two root conditions bracket it:

- **Held:** the strips inboard of 25 mm cannot twist (`BODY_CLAMP_MM`).
- **Free:** the neck twists as a 0.5 mm plate strip, clamped only at the root like every other wing in the atlas. It is soft in torsion, so the whole wing twists more and unloads.

A control with the same strips but no cutout matches the uncut wing within 1 %, so the differences below come from the cutout and its root, not from the extra strips.

Chordwise model, 21 × 12, 1 Hz (thrust in N / peak torque in N·m):

| Wing | As designed | Cutout, held | Cutout, free |
|---|---|---|---|
| Top, 400 mm | 3.22 / 1.14 | 3.37 / 1.21 (+5 % / +7 %) | 2.60 / 0.85 (−19 % / −25 %) |
| Middle, 350 mm | 2.91 / 1.16 | 3.04 / 1.24 (+5 % / +7 %) | 2.38 / 0.88 (−18 % / −24 %) |
| Poor, 330 mm | 2.52 / 1.16 | 2.79 / 1.33 (+10 % / +15 %) | 2.41 / 1.03 (−5 % / −11 %) |

- **The root condition matters more than the lost area.** Holding the neck raises thrust and torque a little, because the first 25 mm no longer twists. Letting it twist drops torque by a quarter on the top and middle wings. The build sits somewhere between the two; a bench check of how far the root patch twists under load would settle which end is closer.
- **Order.** Held, the top wing leads from 0.75 to 1.5 Hz, as before (at 0.75 Hz the poor wing edges past the middle one). Free, the top wing leads only at 0.75 and 1 Hz; from 1.25 Hz the poor wing, whose wide 80 mm tip carries more of its load outboard, makes the most thrust, at more torque.
- **Thrust per torque.** Free, the top wing gives 3.04 N per N·m at 1 Hz against 2.83 as designed, so the cutout costs thrust but not efficiency.
- **Spanwise model.** The sheet is clamped to the rod there, so the cutout only removes area: about −1 % in thrust and torque for the top and middle wings, and −5 % thrust and −8 % torque for the poor wing at 1 Hz on 21 × 12.
- **Check.** Middle, free, 1.25 Hz on 21 × 12 reads 1.41 N·m against 0.88 and 0.85 N·m at 1 and 1.5 Hz. It passed the time-step check, but the jump is out of line with its neighbours and should be re-solved before it is used.

All 102 cutout and control solves are in `atlas/test-wings-sweep.json` (`body_cut`: true for held, `"free"`, `"control"`), and on the Wings to build tab, where a switch picks which version the charts show. The stars on the Wing map are still the wings as designed.

## As built

The paper template for the top wing printed small: the outline ran to the page edges for borderless printing, the printer could not do that, and it shrank each page to fit its margins. The built wing measures 390 mm from root to tip and 365 mm from the tip to the cutout along the leading edge, against 400 and 375 mm as designed. The least-squares scale of the two is 0.9742 (`AS_BUILT` in `wingstudy/test_wings.py`). The sweep solves this wing too, with the outline, chords and cutout scaled uniformly; the chord scale was not measured. Rows with `as_built` set in `atlas/test-wings-sweep.json` are these solves. Compare test results with them, not with the 400 mm design.

Top wing as built, 21 × 12 (thrust in N / peak torque in N·m; in brackets, the change from the full-size wing with the same cutout and root):

| Model, root | 0.75 Hz | 1 Hz | 1.25 Hz | 1.5 Hz | 2 Hz |
|---|---|---|---|---|---|
| Chordwise, held | 2.10 / 1.01 (−6 % / −5 %) | 3.22 / 1.17 (−5 % / −4 %) | 4.31 / 1.28 (−4 % / −3 %) | 5.31 / 1.38 (−3 % / −4 %) | 7.01 / 1.59 (+2 % / +4 %) |
| Chordwise, free | 1.72 / 0.77 (−4 % / −3 %) | 2.51 / 0.84 (−3 % / −2 %) | 3.19 / 0.85 (−2 % / −2 %) | 3.76 / 0.88 (−2 % / −5 %) | 4.64 / 0.99 (−3 % / −7 %) |
| Spanwise | 3.16 / 1.98 (−9 % / −10 %) | 5.44 / 2.88 (−8 % / −10 %) | 8.21 / 3.90 (−7 % / −9 %) | 11.33 / 4.99 (−7 % / −8 %) | 17.98 / 7.24 (−4 % / −7 %) |

The chordwise numbers drop less than the 5 % loss of area because the smaller wing also twists a little less. The spanwise model, where the sheet barely twists, drops close to what the smaller area and span alone give. All 30 solves verified. On the Wings to build tab the switch shows the as-built wing; only the top wing has these rows.

Future cutting templates keep the outline inside normal printer margins and carry a scale bar to measure before cutting.

## Earlier rule, superseded

The first run held every wing to 1 N·m on the fine mesh. Because the fine mesh reads about 11 % more torque, the search had to get back under budget before it could climb, and it did so by cutting span in 20 mm steps (top wing 400 → 340 mm, 3.13 → 2.49 N) before climbing to 2.59 N. The middle and poor wings were resized to 1 N·m the same way (316 and 306 mm). The rule above replaced this: on a finer mesh the design's own torque is the limit.
