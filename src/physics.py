# Copyright (c) 2026 Francisco Angulo de Lafuente
# ORCID 0009-0001-1634-7063 | Fran Quantum Lab | SPDX-License-Identifier: MIT
# Preserve the copyright and permission notice in copies or substantial portions.
# Collaboration and citation: https://orcid.org/0009-0001-1634-7063
"""Reproduce the 27-site unitary walk and a seven-bit Mach–Zehnder phase diagnostic."""
from __future__ import annotations

import argparse
import ast
from dataclasses import replace
import hashlib
import importlib.util
import itertools
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np


def original_grid(path, points):
    # Isolate the original CPU spatial index from the private program's CUDA runtime.
    # An explicit local source file is required only for this additional lineage check.
    source = ast.parse(path.read_text(encoding="utf-8-sig"))
    node, = [c for c in source.body if isinstance(c, ast.ClassDef) and c.name == "Grid"]
    scope = {"np": np}
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(path), "exec"), scope)
    grid = scope["Grid"]((3, 3, 3), 1.0)
    items = [SimpleNamespace(x=x, y=y, z=z, label=i) for i, (x, y, z) in enumerate(points)]
    for i, item in enumerate(items):
        grid.add_neuron(item, i)
    edges = set()
    for i, item in enumerate(items):
        for neighbor in grid.get_neighbors(item, items):
            j = neighbor.label
            if j > i and np.abs(points[i] - points[j]).sum() == 1:
                edges.add((i, j))
    return sorted(edges)


def original_interferometer(path, phases):
    name = "fran_source_mz"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    base = module.default_scene()
    results = [module.trace_mz(replace(base, mirror1=replace(base.mirror1, phase_shift=float(phi))))
               for phi in phases]
    if not all(r.status == "ok" and r.interference_valid for r in results):
        raise AssertionError("A ray failed the original scene geometry checks")
    return np.asarray([[r.signal_a, r.signal_b] for r in results])


def fingerprint(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def model(qbox=None, neuro3d=None):
    coordinates = np.asarray(list(itertools.product(range(3), repeat=3)))
    analytic_edges = [(i, j) for i in range(27) for j in range(i + 1, 27)
                      if np.abs(coordinates[i] - coordinates[j]).sum() == 1]
    edges = original_grid(qbox, coordinates) if qbox else analytic_edges
    if edges != analytic_edges or len(edges) != 54:
        raise AssertionError("Grid disagrees with the independent cubic geometry")
    h = np.zeros((27, 27))
    for i, j in edges:
        h[i, j] = h[j, i] = 1.0
    energies, vectors = np.linalg.eigh(h)
    time = np.linspace(0, 2 * np.pi / np.sqrt(2), 121)
    psi = (np.exp(-1j * np.outer(time, energies)) * vectors[0]) @ vectors.T
    # Product of three analytic length-three, open-boundary chain propagators.
    k = np.arange(1, 4)
    sine = np.sqrt(0.5) * np.sin(np.outer(np.arange(1, 4), k) * np.pi / 4)
    one_axis = (np.exp(-1j * np.outer(time, 2 * np.cos(k * np.pi / 4))) * sine[0]) @ sine.T
    closed = np.stack([np.prod(one_axis[:, xyz], axis=1) for xyz in coordinates], axis=1)
    prob = np.abs(psi) ** 2
    phase = np.arange(128) * (2 * np.pi / 128)
    ports = np.stack([np.sin(phase / 2) ** 2, np.cos(phase / 2) ** 2], axis=1)
    measured = original_interferometer(neuro3d, phase) if neuro3d else None
    result = dict(sites=27, edges=54, frames=len(time), exclusive_target_frame=61,
                  max_complex_error=float(np.max(np.abs(psi - closed))),
                  norm_drift=float(np.abs(prob.sum(axis=1) - 1).max()),
                  far_corner_peak=float(prob[60, 26]), return_probability=float(prob[-1, 0]),
                  qbox_grid_source_sha256=fingerprint(qbox) if qbox else None,
                  neuro3d_mz_source_sha256=fingerprint(neuro3d) if neuro3d else None,
                  mz_two_port_cases=0 if measured is None else len(measured),
                  mz_max_error=None if measured is None else float(np.max(np.abs(ports - measured))),
                  phase_convention="One optical phase turn per 128 integer diagnostic commands.")
    if result["max_complex_error"] > 1e-12 or result["norm_drift"] > 1e-12 or abs(result["far_corner_peak"] - 1) > 1e-12:
        raise AssertionError(result)
    if measured is not None and result["mz_max_error"] > 1e-12:
        raise AssertionError(result)
    trace = dict(coordinates=coordinates.tolist(), edges=edges, time=time.tolist(),
                 real=psi.real.tolist(), imaginary=psi.imag.tolist(), probabilities=prob.tolist(),
                 analytic_ports=ports.tolist())
    return result, trace


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--qbox", type=Path)
    p.add_argument("--neuro3d", type=Path)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    receipt, trace = model(args.qbox, args.neuro3d)
    for name, value in (("physics", receipt), ("walk", trace)):
        (args.out / f"{name}.json").write_text(json.dumps(value) + "\n", encoding="utf-8")
    print(json.dumps(receipt))
