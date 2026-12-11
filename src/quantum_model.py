# Copyright (c) 2026 Francisco Angulo de Lafuente
# ORCID 0009-0001-1634-7063 | Fran Quantum Lab | SPDX-License-Identifier: MIT
# Preserve the copyright and permission notice in copies or substantial portions.
# Collaboration and citation: https://orcid.org/0009-0001-1634-7063

"""Exact finite-dimensional quantum dynamics for the laboratory demonstrator."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

MODEL_VERSION = "1.0"
AUTHOR = "Francisco Angulo de Lafuente"
ORCID = "0009-0001-1634-7063"
SIZE = 5
NFRAMES = 121
COUPLING = 1.0
DETUNING = 3.0
BARRIER_ENERGY = 9.0
BARRIER_SITES = ((0, 2), (2, 2), (4, 2))
TOLERANCE = 2e-12


def basis(size, index):
    state = np.zeros(size, dtype=np.complex128)
    state[index] = 1
    return state


def state_series(hamiltonian, psi, times):
    if not np.allclose(hamiltonian, hamiltonian.conj().T, atol=TOLERANCE, rtol=0):
        raise ValueError("Hamiltonian must be Hermitian")
    spectrum, vectors = np.linalg.eigh(hamiltonian)
    amplitudes = vectors.conj().T @ psi
    return (np.exp(-1j * np.asarray(times)[:, None] * spectrum) * amplitudes) @ vectors.T


def two_mode(delta, coupling=COUPLING):
    return np.array([[delta / 2, coupling], [coupling, -delta / 2]], dtype=np.float64)


def analytic_dimer(times, delta, coupling=COUPLING):
    omega = np.hypot(coupling, delta / 2)
    return (coupling / omega * np.sin(omega * times)) ** 2 if omega else np.zeros_like(times)


def lattice(barrier_energy):
    out = np.zeros((SIZE**2, SIZE**2), dtype=np.float64)
    for row in range(SIZE):
        for col in range(SIZE):
            site = row * SIZE + col
            if row + 1 < SIZE:
                out[site, site + SIZE] = out[site + SIZE, site] = -COUPLING
            if col + 1 < SIZE:
                out[site, site + 1] = out[site + 1, site] = -COUPLING
    for row, col in BARRIER_SITES:
        out[row * SIZE + col, row * SIZE + col] = barrier_energy * COUPLING
    return out


def crank_nicolson(hamiltonian, state, final_time, steps):
    identity = np.eye(len(state), dtype=np.complex128)
    half_step = 0.5j * final_time / steps * hamiltonian
    transition = np.linalg.solve(identity + half_step, identity - half_step)
    return np.linalg.matrix_power(transition, steps) @ state


def probability(states):
    return np.abs(states) ** 2


def norm_drift(states):
    return float(np.max(np.abs(probability(states).sum(axis=1) - 1)))


def phase_components(states):
    return {"real": states.real.tolist(), "imag": states.imag.tolist()}


def build(delta=DETUNING, barrier_energy=BARRIER_ENERGY, phase_degrees=0.0):
    if not np.all(np.isfinite([delta, barrier_energy, phase_degrees])):
        raise ValueError('Hamiltonian and phase parameters must be finite')
    times = np.linspace(0.0, 8.0, NFRAMES)
    start = basis(2, 0)
    resonant = state_series(two_mode(0), start, times)
    detuned = state_series(two_mode(delta), start, times)
    dimer_error = float(np.max(np.abs(probability(resonant)[:, 1] - analytic_dimer(times, 0))))
    detuned_error = float(np.max(np.abs(probability(detuned)[:, 1] - analytic_dimer(times, delta))))
    bell_state = state_series(two_mode(0), start, [np.pi / 4])[0]
    bell_reference = np.array([1.0, -1.0j]) / np.sqrt(2)
    bell_fidelity = float(abs(np.vdot(bell_reference, bell_state)) ** 2)

    h = lattice(barrier_energy)
    a0 = basis(SIZE**2, SIZE)
    b0 = basis(SIZE**2, 3 * SIZE)
    phase = np.exp(1j * np.deg2rad(phase_degrees))
    coherent_start = (a0 + phase * b0) / np.sqrt(2)
    a = state_series(h, a0, times)
    b = state_series(h, b0, times)
    coherent = state_series(h, coherent_start, times)
    incoherent_p = (probability(a) + probability(b)) / 2
    coherent_p = probability(coherent)
    linearity = float(np.max(np.abs(coherent - (a + phase * b) / np.sqrt(2))))
    energy = np.einsum("ti,ij,tj->t", coherent.conj(), h, coherent).real
    energy_drift = float(np.max(np.abs(energy - energy[0])))
    rewind = state_series(h, coherent[-1], [-times[-1]])[0]
    rewind_error = float(np.linalg.norm(rewind - coherent_start))
    cn = crank_nicolson(h, coherent_start, times[-1], 8192)
    cn_delta = float(np.max(np.abs(probability(cn) - coherent_p[-1])))
    variation = 0.5 * np.sum(np.abs(coherent_p - incoherent_p), axis=1)
    peak = int(np.argmax(variation))
    max_norm_drift = max(map(norm_drift, (resonant, detuned, a, b, coherent)))

    checks = {
        "resonant_probability_max_error": dimer_error,
        "detuned_probability_max_error": detuned_error,
        "bell_mode_fidelity_at_pi_over_4": bell_fidelity,
        "lattice_or_two_mode_norm_max_drift": max_norm_drift,
        "lattice_energy_max_drift": energy_drift,
        "lattice_forward_reverse_state_error": rewind_error,
        "lattice_linearity_max_amplitude_error": linearity,
        "lattice_crank_nicolson_final_probability_max_error": cn_delta,
        "lattice_peak_total_variation_vs_incoherent_mixture": float(variation[peak]),
        "lattice_peak_total_variation_frame": peak + 1,
    }
    for value in (dimer_error, detuned_error, abs(1 - bell_fidelity), max_norm_drift,
                  energy_drift, rewind_error, linearity):
        if not value < TOLERANCE:
            raise AssertionError(checks)
    if not cn_delta < 2e-5:
        raise AssertionError(checks)
    if barrier_energy == BARRIER_ENERGY and phase_degrees == 0 and not variation[peak] > 0.03:
        raise AssertionError(checks)
    trace = {
        "schema": "fran-quantum-lab.trace/1",
        "model_version": MODEL_VERSION,
        "author": AUTHOR,
        "orcid": ORCID,
        "units": "t J / hbar, with J set to one",
        "physics": "Classical numerical simulation of one excitation under closed unitary dynamics",
        "times": times.tolist(),
        "dimer_delta_over_j": delta,
        "resonant_probability_right": probability(resonant)[:, 1].tolist(),
        "detuned_probability_right": probability(detuned)[:, 1].tolist(),
        "resonant_amplitudes": phase_components(resonant),
        "detuned_amplitudes": phase_components(detuned),
        "lattice_size": SIZE,
        "lattice_barriers_row_col": [list(x) for x in BARRIER_SITES],
        "lattice_barrier_over_j": barrier_energy,
        "lattice_relative_input_phase_degrees": phase_degrees,
        "lattice_amplitudes": phase_components(coherent),
        "lattice_probability": coherent_p.tolist(),
        "lattice_incoherent_probability": incoherent_p.tolist(),
        "incoherent_total_variation": variation.tolist(),
    }
    return trace, checks


def json_bytes(obj):
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode()


def export(directory, delta=DETUNING, barrier_energy=BARRIER_ENERGY, phase_degrees=0.0):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    trace, checks = build(delta, barrier_energy, phase_degrees)
    payload = json_bytes(trace)
    path = directory / "quantum_trace.json"
    path.write_bytes(payload)
    proof = {
        "status": "PASS",
        "trace_sha256": hashlib.sha256(payload).hexdigest(),
        "frames": NFRAMES,
        "lattice_sites": SIZE**2,
        "unitary_checks": checks,
        "numpy": np.__version__,
    }
    (directory / "quantum_receipt.json").write_text(json.dumps(proof, indent=2) + "\n", encoding="utf-8")
    return trace, proof


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="evidence")
    parser.add_argument("--delta-over-j", type=float, default=DETUNING)
    parser.add_argument("--barrier-over-j", type=float, default=BARRIER_ENERGY)
    parser.add_argument("--phase-degrees", type=float, default=0)
    cfg = parser.parse_args()
    _, receipt = export(cfg.out, cfg.delta_over_j, cfg.barrier_over_j, cfg.phase_degrees)
    print(json.dumps(receipt, indent=2))
