# Copyright (c) 2026 Francisco Angulo de Lafuente
# ORCID 0009-0001-1634-7063 | Fran Quantum Lab | SPDX-License-Identifier: MIT
"""Use sign freedom in a Givens tree to clear one bit per seven-bit angle."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from benchmark import grid_run


def canonicalize(words, edges):
    """Return angles in [0, 63] and the global sign of each prepared orbital."""
    w = np.asarray(words, dtype=np.int64)
    tree = np.asarray(edges, dtype=np.int64)
    if w.ndim != 2 or tree.shape != (w.shape[1], 2) or np.any((w < 0) | (w >= 128)):
        raise ValueError("Expected seven-bit words and one ordered edge per angle")
    seen = {0}
    for parent, child in tree:
        if parent not in seen or child in seen or not 0 <= child <= len(tree):
            raise ValueError("Tree must introduce one child at a time from root zero")
        seen.add(child)
    negative = np.zeros((len(w), len(tree) + 1), dtype=bool)
    result = np.empty_like(w)
    for column in reversed(range(len(tree))):
        parent, child = tree[column]
        angle = w[:, column]
        axis = (angle % 64) == 0
        parent_out = negative[:, parent]
        child_out = negative[:, child]
        # A virgin child has zero amplitude. Its pre-rotation sign is immaterial.
        parent_in = np.where(axis, parent_out ^ (angle == 64), child_out ^ (angle > 64))
        flip_cos, flip_sin = parent_in ^ parent_out, parent_in ^ child_out
        transformed = np.where(flip_cos ^ flip_sin, -angle, angle) + 64 * flip_cos
        result[:, column] = transformed % 128
        negative[:, parent] = parent_in
    if np.any(result >= 64):
        raise AssertionError("A sign bit survived the backward pass")
    return result.astype(np.uint64), np.where(negative[:, 0], -1, 1)


def orbitals(words, edges):
    vectors = np.zeros((len(words), len(edges) + 1))
    vectors[:, 0] = 1
    for k, (p, c) in enumerate(edges):
        before = vectors[:, p].copy()
        angle = np.asarray(words[:, k], dtype=float) * (2 * np.pi / 128)
        vectors[:, p] = before * np.cos(angle)
        vectors[:, c] = before * np.sin(angle)
    return vectors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("words", type=Path)
    parser.add_argument("tree", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with np.load(args.words, allow_pickle=False) as data:
        original = data["angle_words"].astype(np.uint64)
    edges = json.loads(args.tree.read_text(encoding="utf-8"))
    folded, signs = canonicalize(original, edges)
    vector_error = float(np.max(np.abs(orbitals(folded, edges) - signs[:, None] * orbitals(original, edges))))
    if vector_error > 2e-13:
        raise AssertionError("Orbital projectors changed")
    result = grid_run(folded)
    # grid_run's standard data digest labels the original public input.
    result.pop("words_sha256")
    result["canonical_uint8_sha256"] = hashlib.sha256(folded.astype("u1").tobytes()).hexdigest()
    result.update(rows=len(signs), angles_per_row=len(edges), active_bits=6, precision_bits=7,
                  max_vector_error_up_to_sign=vector_error, negative_row_signs=int(np.sum(signs < 0)))
    args.output.parent.mkdir(exist_ok=True, parents=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
