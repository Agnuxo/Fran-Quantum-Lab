# Copyright (c) 2026 Francisco Angulo de Lafuente
# ORCID 0009-0001-1634-7063 | Fran Quantum Lab | SPDX-License-Identifier: MIT
# Preserve the copyright and permission notice in copies or substantial portions.
# Collaboration and citation: https://orcid.org/0009-0001-1634-7063

"""Unmodified DoseCompass acquisition functions from NeuroChip Twin V2. See NOTICE.md."""
from __future__ import annotations
import numpy as np


def mutual_info_bits(x, Y) -> np.ndarray:
    """Plug-in mutual information (bits) between integer codes x (S,) and each column of Y (S, C)."""
    x = np.asarray(x)
    Y = np.asarray(Y)
    if Y.ndim == 1:
        Y = Y[:, None]
    S = len(x)
    _, xi = np.unique(x, return_inverse=True)
    out = np.zeros(Y.shape[1])
    for c in range(Y.shape[1]):
        _, yi = np.unique(Y[:, c], return_inverse=True)
        J = np.zeros((xi.max() + 1, yi.max() + 1))
        np.add.at(J, (xi.ravel(), yi.ravel()), 1.0)
        P = J / S
        pxy = P.sum(1, keepdims=True) * P.sum(0, keepdims=True)
        nz = P > 0
        out[c] = float((P[nz] * np.log2(P[nz] / pxy[nz])).sum())
    return np.maximum(out, 0.0)


def choose(post: Posterior, cand_idx, eig) -> float | None:
    if len(cand_idx) == 0:
        return None
    meas = post.support[post.meas_mask]
    x = post.support[np.asarray(cand_idx, int)]
    dist = np.abs(x[:, None] - meas[None]).min(1) if len(meas) else np.zeros(len(x))
    order = np.lexsort((x, -dist, -np.round(eig, 9)))
    return float(x[order[0]])
