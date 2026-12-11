# Copyright (c) 2026 Francisco Angulo de Lafuente
# ORCID 0009-0001-1634-7063 | Fran Quantum Lab | SPDX-License-Identifier: MIT
# Preserve the copyright and permission notice in copies or substantial portions.
# Collaboration and citation: https://orcid.org/0009-0001-1634-7063

"""CPU controls that call the author's existing implementations without bundling them."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

from quantum_model import build, two_mode


def require(satisfied, control):
    if not satisfied:
        raise AssertionError(control)


def source_info(repo, relative, role):
    path = repo / relative
    return {
        "file": relative,
        "checkout": subprocess.check_output(
            ["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip(),
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "role": role,
    }


def check_optical(roots):
    from optlab.propagation import angular_spectrum, angular_spectrum_adjoint
    from silice.coupler import reduced_prediction

    wavelength = 1.55e-6
    distance = 3.25e-6
    field = np.ones((32, 32), dtype=np.complex128)
    actual = angular_spectrum(field, 3.0e-6, wavelength, distance)
    plane_wave = field * np.exp(2j * np.pi * distance / wavelength)
    plane_error = float(np.max(np.abs(actual - plane_wave)))
    reverse = angular_spectrum_adjoint(actual, 3.0e-6, wavelength, distance)
    reverse_error = float(np.max(np.abs(reverse - field)))
    require(max(plane_error, reverse_error) < 1e-12, "Neuro3D plane-wave propagation")

    traces, _ = build()
    errors = []
    for gap, label in ((0, "resonant"), (3, "detuned")):
        classical = np.array([reduced_prediction(two_mode(gap), t, [1, 0]) for t in traces["times"]])
        quantum = traces[label + "_amplitudes"]
        complex_quantum = np.array(quantum["real"]) + 1j * np.array(quantum["imag"])
        errors.append(float(np.max(np.abs(classical - complex_quantum.conj()))))
    require(max(errors) < 1e-12, "Silice real two-mode generator conjugation")
    return {
        "neuro3d_lab": {
            "status": "PASS",
            "source": source_info(roots.neuro3d, "src/optlab/propagation.py", "Plane-wave and adjoint control"),
            "plane_wave_max_amplitude_error": plane_error,
            "adjoint_roundtrip_max_amplitude_error": reverse_error,
            "wavelength_m": wavelength,
        },
        "silice_neuro3d_cube": {
            "status": "PASS",
            "source": source_info(roots.silice, "src/silice/coupler.py", "Two-port reduced-model comparison"),
            "max_conjugate_amplitude_error": max(errors),
            "cases": 2 * len(traces["times"]),
            "scope": "Real symmetric two-mode generators only. Classical optical propagation is distinct from the quantum state.",
        },
    }


def check_readouts(roots):
    import torch
    from neuropixel.research.frozen_readout import pack_visible_state, unpack_visible_state
    from pixelflow.readouts.linear import RidgeReadout

    torch.set_num_threads(1)
    traces, _ = build()
    distribution = np.asarray(traces["lattice_probability"])
    start = np.asarray(traces["resonant_probability_right"])
    holdout = np.asarray(traces["detuned_probability_right"])
    camera_gain, camera_offset = 0.62, 0.08
    readout = RidgeReadout(alpha=1e-10, task="regression")
    indices = np.arange(0, len(start), 4, dtype=int)
    readout.fit((camera_gain * start[indices] + camera_offset)[:, None], start[indices])
    actual = readout.predict((camera_gain * holdout + camera_offset)[:, None])
    maximum_error = float(np.max(np.abs(holdout - actual)))
    constant_error = float(np.mean(np.abs(holdout - np.mean(start[indices]))))
    require(maximum_error < 1e-8, "Fixed detector, separate detuned dynamics")
    require(constant_error > 0.1, "Constant baseline must be informative")

    probe_rows, probe_cols = np.unravel_index([1, 8, 15, 20, 25, 34, 41, 45], (8, 8))
    source_sites = [1, 3, 5, 9, 15, 16, 20, 24]
    visible = distribution[:, source_sites]
    count = len(visible)
    canvas = torch.zeros(count, 8, 8, dtype=torch.long, device="cpu")
    canvas[:, probe_rows, probe_cols] = 1
    canvas[:, 7, 6] = 12
    sensor = torch.zeros(count, 48, 8, 8, dtype=torch.float64, device="cpu")
    sensor[:, 0, probe_rows, probe_cols] = torch.from_numpy(visible)
    sensor[:, 0, 7, 7] = torch.from_numpy(distribution[:, 12].copy())
    packed = pack_visible_state(sensor, canvas)
    unpacked = unpack_visible_state(packed)
    preserved = torch.equal(sensor, unpacked)
    algebraic = torch.equal(packed["facts"][:, :, 0], torch.from_numpy(visible))
    require(preserved and algebraic, "NeuroPixel eight-cell frozen sensor readout")

    return {
        "neuro_pixel": {
            "status": "PASS",
            "source": source_info(roots.neuropixel, "neuropixel/research/frozen_readout.py",
                                  "Fixed eight-probe state packing and rehydration"),
            "checked_frames": count,
            "fixed_probes": 8,
            "preserves_probe_values_exactly": True,
            "scope": "Eight fixed samples and an output channel. The complete physics trace is archived separately.",
        },
        "pixel_flow": {
            "status": "PASS",
            "source": source_info(roots.pixelflow, "pixelflow/readouts/linear.py",
                                  "Fit one fixed linear detector, confirm on a separate trajectory"),
            "calibration_frames": len(indices),
            "detuned_confirmation_frames": len(holdout),
            "max_population_error": maximum_error,
            "constant_control_mean_absolute_error": constant_error,
            "scope": "Synthetic fixed gain and offset control. No physical detector was calibrated.",
        },
    }


parser = argparse.ArgumentParser(description=__doc__)
for repo in ("neuro3d", "silice", "neuropixel", "pixelflow"):
    parser.add_argument("--" + repo, type=Path, required=True)
parser.add_argument("--out", type=Path, required=True)
args = parser.parse_args()
sys.dont_write_bytecode = True
sys.path.extend(str(path) for path in (args.neuro3d / "src", args.silice / "src", args.neuropixel, args.pixelflow))
proof = {"status": "PASS", **check_optical(args), **check_readouts(args)}
args.out.parent.mkdir(parents=True, exist_ok=True)
args.out.write_text(json.dumps(proof, indent=2) + "\n", encoding="utf-8")
print(json.dumps({key: value["status"] for key, value in proof.items() if isinstance(value, dict)}))
