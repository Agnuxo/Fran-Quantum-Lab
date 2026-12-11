# Copyright (c) 2026 Francisco Angulo de Lafuente
# ORCID 0009-0001-1634-7063 | Fran Quantum Lab | SPDX-License-Identifier: MIT
# Preserve the copyright and permission notice in copies or substantial portions.
# Collaboration and citation: https://orcid.org/0009-0001-1634-7063
"""Use the DoseCompass acquisition primitive to select reversible FeMoCo lookup layouts."""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from rom import analyze, batches
from twin_acquisition import choose, mutual_info_bits

TABLE_SHA = "42f2a3ed85cb3e4648b790fc5aa71f28570d31d54fd0ecb6c2310389bedaba25"
POLARITIES = (0, 3, 5, 15)
LAYOUTS = tuple((low, polarity) for low in itertools.combinations(range(2, 6), 2)
                for polarity in POLARITIES)


def load_words(path):
    if path.suffix == ".npz":
        with np.load(path, allow_pickle=False) as data:
            data = data["angle_words"]
    else:
        data = np.load(path, allow_pickle=False)
    if data.shape != (1219, 75) or data.dtype.kind not in "ui" or np.any(data < 0) or np.any(data > 127):
        raise ValueError("Expected 1,219 x 75 seven-bit integer words")
    words = np.ascontiguousarray(data, dtype="<u8")
    if hashlib.sha256(words.tobytes()).hexdigest() != TABLE_SHA:
        raise ValueError("This benchmark run is pinned to the published angle table listed in NOTICE.md")
    return words


def address_map(length, low):
    width = (length - 1).bit_length()
    front = [0, 1, *low]
    order = front + [b for b in range(width) if b not in front]
    physical = np.arange(length)
    virtual = sum(((physical >> p) & 1) << v for v, p in enumerate(order))
    if not np.array_equal(np.sort(virtual), physical):
        raise ValueError("Address layout must permute the valid address range")
    return order, np.argsort(virtual)


def evaluate_grid(words):
    deltas = list(batches(words, 5))
    costs = []
    for delta in deltas:
        values = []
        for low, polarity in LAYOUTS:
            _, permutation = address_map(len(delta), low)
            values.append(analyze(delta[permutation], 4, polarity)[2]["toffoli"])
        costs.append(values)
    return np.asarray(costs, dtype=int)


def propose(calibration, observed, seed):
    """Draw possible cost surfaces using calibration rows only, conditional on observed probes."""
    relative = calibration - calibration[:, :1]
    sigma = max(1.0, float(np.median(np.std(relative, axis=0))))
    measured = sorted(observed)
    actual = np.asarray([observed[j] - observed[0] for j in measured])
    log_weights = -np.square((relative[:, measured] - actual) / sigma).sum(axis=1) / 2
    weights = np.exp(log_weights - log_weights.max())
    rng = np.random.default_rng(seed)
    draw = relative[rng.choice(len(calibration), size=768, p=weights / weights.sum())].astype(float)
    draw += rng.normal(0, sigma / 2, draw.shape)
    draw[:, measured] = actual
    candidates = [i for i in range(len(LAYOUTS)) if i not in observed]
    # Each bin is a candidate-specific predictive quartile; both arrays come only from the draws.
    simulated = draw[:, candidates]
    boundaries = np.quantile(simulated, (0.25, 0.5, 0.75), axis=0)
    outcomes = sum(simulated > edge for edge in boundaries)
    information = mutual_info_bits(draw.argmin(axis=1), outcomes)
    ids = np.arange(len(LAYOUTS))
    support = SimpleNamespace(support=ids, meas_mask=np.isin(ids, measured))
    return int(choose(support, candidates, information))


def select_blind(calibration, measure, seed):
    observed = {0: int(measure(0))}
    for step in range(3):
        layout = propose(calibration, observed, seed + step)
        if layout in observed:
            raise RuntimeError("Acquisition requested a duplicate observation")
        observed[layout] = int(measure(layout))
    return min(observed, key=observed.get), observed


def study(grid):
    calibration = grid[:5].copy()
    fixed = [0]
    for _ in range(3):
        remaining = [j for j in range(len(LAYOUTS)) if j not in fixed]
        fixed.append(min(remaining, key=lambda j: int(calibration[:, [*fixed, j]].min(axis=1).sum())))
    rows = []
    heldout = []
    # Calibration loaders have already been fully observed. Report them separately.
    for i, row in enumerate(grid):
        if i < 5:
            selected = int(row.argmin())
            probed = list(range(len(LAYOUTS)))
        else:
            selected, observed = select_blind(calibration, row.__getitem__, 20261211 + 29 * i)
            probed = list(observed)
            heldout.append(int(row[selected]))
        rows.append(dict(loader=i, set="calibration" if i < 5 else "confirmation",
                         probes=probed, selected=selected, control=int(row[0]),
                         twin=int(row[selected]), exhaustive=int(row.min()), exhaustive_id=int(row.argmin())))
    rng = np.random.default_rng(815114)
    replicates = [sum(min(int(row[0]), int(row[rng.choice(np.arange(1, len(LAYOUTS)), 3, replace=False)].min()))
                      for row in grid[5:]) for _ in range(512)]
    return dict(control=int(grid[:, 0].sum()), mixed_twin=sum(r["twin"] for r in rows),
                exhaustive=int(grid.min(axis=1).sum()), confirmation_control=int(grid[5:, 0].sum()),
                confirmation_twin=sum(heldout), confirmation_fixed=int(grid[5:, fixed].min(axis=1).sum()),
                confirmation_exhaustive=int(grid[5:].min(axis=1).sum()), fixed_layouts=fixed,
                confirmation_random_mean=float(np.mean(replicates)),
                confirmation_random_quantiles=np.quantile(replicates, [0.025, 0.975]).tolist(),
                random_repetitions=512, rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("words", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    matrix = evaluate_grid(load_words(args.words))
    result = study(matrix)
    args.output.write_text(json.dumps(dict(table_sha256=TABLE_SHA, layouts=LAYOUTS,
        matrix=matrix.tolist(), **result), indent=2) + "\n", encoding="utf-8")
    print({k: v for k, v in result.items() if k != "rows"})
