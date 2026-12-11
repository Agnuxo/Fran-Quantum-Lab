# Fran Quantum Lab

![Fran Quantum Lab. A simulated excitation travels across the 27-site QBOX lattice.](media/cover.gif)

**Francisco Angulo de Lafuente** · Independent researcher · 11 December 2026  
[ORCID](https://orcid.org/0009-0001-1634-7063) · [Kaggle research notebook](https://www.kaggle.com/code/franciscoangulo/fran-quantum-lab-femoco-and-dqi) · [English slides](presentation/Fran-Quantum-Lab-en.pdf) · [English video](presentation/Fran-Quantum-Lab-en.mp4) · [Static cover](media/cover.png)

## Abstract

A reversible lookup can return the right molecular rotation when its target starts at zero and fail when the same target already carries quantum information. We compile the stronger XOR operation required by Google's FeMoCo benchmark. On the same public table of 1,219 addresses and 75 angles, changing the binary basis and selecting layouts with **NeuroChip Twin V2** reduced a pass through fifteen loaders from **7,107 to 7,086 Toffoli gates**. A separate **Blender** node graph reduced a DQI field-point operation from **98 to 78 Toffoli equivalents** across the tested designs. The results refer to different circuits. The team's official public score for the full three-task competition is **33.63194**. The target is **50**. [Chemistry experiment](evidence/shared.json) · [DQI point control](evidence/point-outer.json) · [DQI point result](evidence/point-four.json) · [Scored reference](evidence/portfolio-comparison.json)

## 1. Reversible lookup for FeMoCo

Each address selects an orbital preparation. The 75 seven-bit rotation words are read in groups of five. If two successive groups are $w_{k-1}(a)$ and $w_k(a)$, the loader must implement $|a,z\rangle\mapsto|a,z\oplus w_{k-1}(a)\oplus w_k(a)\rangle$ for an arbitrary target $z$, with the initial group taken as zero. The compiler factors Boolean coefficient matrices over $\mathrm{GF}(2)$. Changing to an invertible basis of low-address functions and compensating on the coefficient side preserves this map.

![One actual seven-bit lane. An arbitrary incoming target is XORed with the difference between adjacent table groups.](media/angle-xor.gif)

*The example holds the incoming register at 85 and moves through real addresses. Native checks varied the target, measurement seed and address and verified scratch restoration and phase.* [Still image](media/angle-xor.png) · [Compiler](src/shared_basis.py) · [Native checks](evidence/native.json)

## 2. Selecting circuit layouts with NeuroChip Twin V2

We transfer the information-gain and query-selection functions from DoseCompass in NeuroChip Twin V2. Five loaders supplied the calibration costs for all 24 layouts. The remaining ten received four adaptive queries each. A fixed four-query policy learned on the same calibration loaders and an exhaustive 24-query search both achieved the same confirmation total as the Twin. This comparison measures the value of the search policy separately from the value of the new compiler basis.

![Four actual layout queries for confirmation loader 13 and the lowest Toffoli count seen after each query.](media/twin-search.gif)

| Policy or circuit design | Toffoli on ten confirmation loaders |
|---|---:|
| Original natural-order circuit | 4,699 |
| Four random queries, mean over 512 policies | 4,691.19 |
| Fixed four queries | 4,688 |
| Four Twin queries | 4,688 |
| Exhaustive search | 4,688 |

*The animation reveals only the costs queried for loader 13. The full matrix is available for independent replay. The confirmation loaders had already appeared in an earlier wire-order study.* [Still image](media/twin-search.png) · [Preregistered comparison](PROTOCOL.md) · [DoseCompass adaptation](src/twin_acquisition.py) · [All measured layouts](evidence/shared.json)

## 3. Compiling a DQI phase operation from Blender

The editable node graph computes the multiplicative inverse of a three-bit field element when its selector is active. The synthesis search found a circuit with four binary products and proved budgets of two and three infeasible within its XOR/AND model. Opening the saved Blender file in a fresh process recovers the actual links and the truth table for all sixteen inputs. The GF(8) component feeds a larger GF(4096) decoder. Native tests of three field-point schedules used the same two seeds and 8,192 trials per seed.

![The four GF(8) products evaluate a selected inverse. The highlighted values change with the field input and selector.](media/dqi-canvas.gif)

| Field-point schedule | Physical qubits | Toffoli equivalents per point | Value, workspace and phase failures |
|---|---:|---:|---:|
| Outer | 72 | 98 | 0 / 16,384 |
| All | 78 | 89 | 0 / 16,384 |
| Four-product | 78 | 78 | 0 / 16,384 |

*The field-point counts exclude the rest of the decoder. A complete experimental decoder used 891 qubits and produced two phase errors in 409,600 default-distribution tests. The targeted low-weight panel passed.* [Still image](media/dqi-canvas.png) · [Editable DQI scene](media/DQI-Canvas.blend) · [Reopened graph](evidence/dqi-canvas.json) · [SAT search](src/leaf_search.py) · [Point receipts](evidence/point-all.json) · [Full-decoder results](evidence/dqi.json)

## 4. Checking the quantum dynamics displayed in Blender

QBOX supplies a cubic geometry with 27 sites and 54 nearest-neighbor bonds. A single excitation starts at a corner and evolves under a uniform hopping Hamiltonian $H=JA$. Diagonalizing the adjacency matrix and independently multiplying three analytic open-chain propagators gave a maximum complex-amplitude difference of $3.58\times10^{-15}$. At $Jt/\hbar=\pi/\sqrt{2}$ the opposite corner has unit occupation to numerical precision. Blender stores the complex amplitudes and animates the site radii. Reading its 3,267 populations back from the saved scene gave a maximum error of $7.64\times10^{-8}$.

![Simulated populations on a cubic lattice and corresponding time traces at the launch and opposite corners.](media/quantum-walk.gif)

*The animation plots the computed trajectory. Edge lengths, time units and the Hamiltonian are explicit in the simulation. These figures describe a numerical model.* [Still image](media/quantum-walk.png) · [Editable physics scene](media/Fran-Quantum-Lab.blend) · [Model](src/physics.py) · [Solver receipt](evidence/physics.json) · [Blender readback](evidence/blender.json)

## 5. Optical propagation and detector controls

![Ideal Mach–Zehnder output ports exchange power as the discrete phase setting advances through a full turn.](media/optics.gif)

| Laboratory component | Observable checked | Recorded result |
|---|---|---|
| Neuro3D | Mach–Zehnder output power for 128 discrete phase commands | Maximum error $3.00\times10^{-15}$ |
| Neuro3D-Lab | Plane-wave propagation and adjoint round trip | Round-trip error $2.75\times10^{-17}$ |
| Silice / Neuro3D-Cube | Two-port response for real symmetric generators | 242 cases, maximum amplitude error $1.14\times10^{-16}$ |
| NeuroPixel | Pack and recover a fixed set of eight probes | 121 frames checked |
| PixelFlow | Calibrate a fixed linear detector, then change the test trajectory | 31 calibration frames, 121 confirmation frames, maximum population error $3.27\times10^{-11}$ |

*The animation displays the ideal two-port law. The records identify which original implementations were run. These controls describe simulated optical propagation and synthetic detector readouts.* [Still image](media/optics.png) · [Source checksums and measurements](evidence/legacy.json) · [Optional source-specific replay](src/legacy_controls.py)

## 6. Paired costs and submission decisions

![The incumbent, original laboratory design and Twin design are compared on the same zero-based chemistry-cost scale.](media/evaluation.gif)

| Measured quantity | Natural-basis lab control | Twin + shared basis |
|---|---:|---:|
| Loader Toffoli per pass | 7,107 | 7,086 |
| Whole chemistry Toffoli in the organizer's evaluator | 20,636 | 20,594 |
| Whole chemistry logical qubits | 405 | 405 |
| Local organizer chemistry cost, lower is better | 391,656,075.93 | 390,858,946.88 |
| Native verifier shots per evaluated build | 78,016 | 78,016 |

Across control, adaptive and exhaustive builds, **329,130 native cases passed**. The scored incumbent's chemistry cost was **244,111,283.61** on the matched evaluation. Holding DQI and inverse square root fixed gives this Twin build a portfolio ratio of **0.85478** against the incumbent. We kept the incumbent. Kaggle evaluates the geometric mean of the three task improvements. A local gate reduction therefore needs a complete portfolio comparison before submission. [Still image](media/evaluation.png) · [Organizer's evaluation](https://www.kaggle.com/competitions/google-verifiable-quantum-circuit-compilation/overview/evaluation) · [Control cost](evidence/control-metric.json) · [Twin cost](evidence/twin-metric.json) · [Matched incumbent](evidence/incumbent-chemistry.json)

## Observations

**One fewer active bit increased circuit cost.** Each Givens rotation has a sign freedom. A backward pass over the tree moved every integer into the lower half of the same seven-bit grid. All 1,219 orbital vectors matched up to a row sign, with a maximum component error of $6.67\times10^{-16}$. The 75 angles per row then needed only six active value bits. On the same Twin compiler, the layout cost rose from 7,086 to 7,274 Toffoli per pass. The Boolean structure of the angle differences influenced the synthesis cost as well as the number of active bits.

![Original and sign-canonicalized angle words for real orbital rows, with the corresponding measured compiler totals.](media/sign-gauge.gif)

*A global sign cancels from each orbital projector. The nominal rotation precision stays at seven bits. The gate counts above are static compiler counts.* [Still image](media/sign-gauge.png) · [Sign transformation](src/hemisphere.py) · [Complete numerical experiment](evidence/hemisphere.json)

**Remaining DQI work.** The 891-qubit decoder passed its targeted low-weight cases, but independent seeds exposed residual phase errors and a higher total resource cost than the scored decoder. Further candidates must preserve both phase and workspace and improve the complete paired evaluation. [Per-seed results](evidence/dqi.json)

**A stronger chemistry reference exists.** A separate exact compiler reduced its own loader family from 3,728 to 3,672 Toffoli per pass. Its local chemistry cost was 261.27 million, compared with 244.11 million for the scored incumbent. This gives a second reference for future work alongside the fully reproduced Twin ablation above. [Archived comparison and scope](evidence/grouped-comparison.json)

## Reproduce the experiments

Python 3.11 or newer runs the CPU experiments. The recorded chemistry replay used Python 3.13 and NumPy 2.5.4. The figure generator uses Pillow. The bounded Boolean search uses Z3. Run from the repository root.

```bash
python -m pip install -r requirements.txt
python tools/reproduce.py
python tools/figures.py
```

The first command below builds the selected-inverse graph from its synthesis result. The second reads its links from the saved file in a new Blender process. For the physics scene, reproduce the numerical trace before checking the animated values. Blender 4.5 LTS supports both scripts.

```bash
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P src/blender_dqi.py -- --spec evidence/leaf-search.json --save runs/DQI.blend --export runs/built.json
blender -b runs/DQI.blend --disable-autoexec --python-exit-code 1 -P src/blender_dqi.py -- --export runs/reopened.json
blender -b media/Fran-Quantum-Lab.blend --disable-autoexec --python-exit-code 1 -P src/blender_walk.py -- verify runs/physics/walk.json runs/blender-check.json
```

For native chemistry verification, download the organizer's Linux x86-64 Kickmix extension and the credited public V12 chemistry parameter file. The compiler checks the complete parameter file's SHA-256 before building. Put the compatible extension directory on `PYTHONPATH` and run the command below. The organizer's chemistry verifier can then evaluate each generated directory with the same salt. [Organizer's SDK and verifier](https://www.kaggle.com/competitions/google-verifiable-quantum-circuit-compilation/data) · [Public upstream chemistry notebook](https://www.kaggle.com/code/goodpjw2008/qcc-past-the-one-norm-kink-lb-33-63200) · [Data provenance](NOTICE.md)

```bash
python src/benchmark.py data/angle_words.npz runs/shared.json --native-out runs/native --npz /path/to/dfthcsos/submission.npz
```

## Authorship and collaboration

Original research code, figures and laboratory adaptations are copyright © 2026 **Francisco Angulo de Lafuente**. The original software uses the standard MIT License. Retain its copyright and permission notice in copies or substantial portions. Please credit the author by name and ORCID when using this architecture, software or figures. The numerical input has separate Apache-2.0 terms and upstream acknowledgments. [MIT License](LICENSE) · [Attribution and third-party notices](NOTICE.md) · [Citation metadata](CITATION.cff)

We welcome collaborations through an official Kaggle team. We ask independent participants to contact Francisco before entering a derivative in this competition. Prospective teammates can agree in advance on credit and prize allocation, subject to the competition rules. This is a voluntary request. [Contact Francisco](https://www.kaggle.com/franciscoangulo) · [Competition rules](https://www.kaggle.com/competitions/google-verifiable-quantum-circuit-compilation/rules) · [Author's ORCID](https://orcid.org/0009-0001-1634-7063)
