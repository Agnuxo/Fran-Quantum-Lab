# Copyright (c) 2026 Francisco Angulo de Lafuente
# ORCID 0009-0001-1634-7063 | Fran Quantum Lab | SPDX-License-Identifier: MIT
# Preserve the copyright and permission notice in copies or substantial portions.
# Collaboration and citation: https://orcid.org/0009-0001-1634-7063
"""Reconstruct selected coefficient tensors by dense GF(2) algebra, independently of Kickmix."""
import json
from pathlib import Path
import sys

import numpy as np

from rom import batches, matrix
from shared_basis import design
from twin_search import address_map, LAYOUTS, load_words


def check(words, record):
    count = 0
    for delta, row in zip(batches(words, 5), record["rows"], strict=True):
        low, polarity = LAYOUTS[row["selected"]]
        _, ordering = address_map(len(delta), low)
        desired = delta[ordering]
        masks, gates = design(desired, polarity)
        if gates != row["twin"]:
            raise AssertionError("Gate count changed")
        # Solve A.T x = phi anew on Boolean vectors, independently of the compiler's inverse.
        a = np.array([[(v >> j) & 1 for j in range(15)] for v in masks], dtype=np.uint8)
        coeff = np.asarray(matrix(desired, 4, polarity), dtype=np.uint64)
        mix = np.stack([np.bitwise_xor.reduce(coeff[1:][subset.astype(bool)], axis=0) for subset in a])
        points = np.arange(len(desired))
        low_point = (points & 15) ^ polarity
        high_point = points >> 4
        monomials = np.arange(1, 16)
        phi = ((low_point[:, None] & monomials) == monomials).astype(np.uint8)
        left, right = a.T.copy(), phi.T.copy()
        for i in range(15):
            pivot = i + np.flatnonzero(left[i:, i])[0]
            left[[i, pivot]], right[[i, pivot]] = left[[pivot, i]], right[[pivot, i]]
            other = np.flatnonzero(left[:, i])
            other = other[other != i]
            left[other] ^= left[i]
            right[other] ^= right[i]
        if not np.array_equal(left, np.eye(15, dtype=np.uint8)):
            raise AssertionError("Singular control basis")
        h_values = np.arange(coeff.shape[1])
        h_phi = (high_point[:, None] & h_values) == h_values
        def evaluate(s):
            return np.bitwise_xor.reduce(np.where(h_phi, s, np.uint64(0)), axis=1)
        got = evaluate(coeff[0])
        for selected, coeffs in zip(right, mix, strict=True):
            got ^= np.where(selected, evaluate(coeffs), np.uint64(0))
        reference = np.bitwise_or.reduce(desired << (np.arange(5, dtype=np.uint64) * 7), axis=1)
        if not np.array_equal(got, reference):
            raise AssertionError("Dense truth-table mismatch")
        count += len(desired)
    return count


if __name__ == "__main__":
    verified = check(load_words(Path(sys.argv[1])), json.loads(Path(sys.argv[2]).read_text()))
    print(f"{verified:,} address-loader pairs exactly reconstructed")
