# Copyright (c) 2026 Francisco Angulo de Lafuente
# ORCID 0009-0001-1634-7063 | Fran Quantum Lab | SPDX-License-Identifier: MIT
# Preserve the copyright and permission notice in copies or substantial portions.
# Collaboration and citation: https://orcid.org/0009-0001-1634-7063
"""Reversible synthesis with a minimum-weight basis of measured GF(2) tensor slices."""
from itertools import combinations

from rom import bits, matrix


def row_rank(rows):
    basis = {}
    for row in rows:
        while row:
            p = row.bit_length() - 1
            if p not in basis:
                basis[p] = row
                break
            row ^= basis[p]
    return len(basis)


def mix(coefficients, mask):
    indices = list(bits(mask))
    result = list(coefficients[indices[0] + 1])
    for index in indices[1:]:
        for i, value in enumerate(coefficients[index + 1]):
            result[i] ^= value
    return result


def inverse(rows):
    size = len(rows)
    aug = [v | (1 << (size + i)) for i, v in enumerate(rows)]
    for i in range(size):
        j = next(j for j in range(i, size) if aug[j] >> i & 1)
        aug[i], aug[j] = aug[j], aug[i]
        for j in range(size):
            if j != i and aug[j] >> i & 1:
                aug[j] ^= aug[i]
    return [v >> size for v in aug]


def design(delta, polarity, degree=2):
    coefficients = matrix(delta, 4, polarity)
    n = len(coefficients) - 1
    pool = []
    for count in range(1, degree + 1):
        for group in combinations(range(n), count):
            mask = sum(1 << i for i in group)
            pool.append((row_rank(mix(coefficients, mask)[1:]), count, mask))
    chosen, pivots, total = [], {}, 0
    for rank, _, mask in sorted(pool):
        residual = mask
        while residual:
            i = residual.bit_length() - 1
            if i not in pivots:
                pivots[i] = residual
                chosen.append(mask)
                total += rank
                break
            residual ^= pivots[i]
        if len(chosen) == n:
            break
    if len(chosen) != n:
        raise AssertionError("Incomplete low basis")
    high_count = len(coefficients[0])
    fixed = high_count - 1 - (high_count - 1).bit_length() + 11
    return chosen, fixed + total


def compile_shared(delta, polarity, wire_order, chosen):
    import kickmix as km
    from rom import factor
    coeff = matrix(delta, 4, polarity)
    high_count = len(coeff[0])
    high_bits = (high_count - 1).bit_length()
    b = km.CircuitBuilder()
    original = list(b.create_quantum_register(high_bits + 4, "selection"))
    address = [original[p] for p in wire_order]
    output = [q for i in range(delta.shape[1]) for q in b.create_quantum_register(7, f"word_{i}")]
    products = []

    def monomials(wires, limit):
        flags = {1 << i: wire for i, wire in enumerate(wires)}
        for m in range(1, limit):
            if m not in flags:
                first = m & -m
                a, c = flags[first], flags[m ^ first]
                t = b.alloc_qubits(1)[0]
                b.init_and(a, c, t)
                products.append((a, c, t))
                flags[m] = t
        return flags

    for i in bits(polarity):
        b.x(address[i])
    high = monomials(address[4:], high_count)
    low = monomials(address[:4], 16)

    def toggle(targets, control=None):
        for j in bits(targets):
            if control is None:
                b.x(output[j])
            else:
                b.cx(control, output[j])

    toggle(coeff[0][0])
    for m, v in enumerate(coeff[0][1:], start=1):
        toggle(v, high[m])
    inv = inverse(chosen)
    for j, mask in enumerate(chosen):
        # If B' = A B, the matching low parities are columns of A^-1.
        wires = [low[i + 1] for i, row in enumerate(inv) if row >> j & 1]
        flag = wires[0]
        for wire in wires[1:]:
            b.cx(wire, flag)
        coeffs = mix(coeff, mask)
        toggle(coeffs[0], flag)
        for tag, targets in factor(coeffs):
            active = [high[m] for m in bits(tag)]
            dest = list(bits(targets))
            for h in active[1:]:
                b.cx(h, active[0])
            for a in dest[1:]:
                b.cx(output[dest[0]], output[a])
            b.ccx(flag, active[0], output[dest[0]])
            for a in reversed(dest[1:]):
                b.cx(output[dest[0]], output[a])
            for h in reversed(active[1:]):
                b.cx(h, active[0])
        for wire in reversed(wires[1:]):
            b.cx(wire, flag)
    for a, c, t in reversed(products):
        b.del_and(a, c, t)
    for i in bits(polarity):
        b.x(address[i])
    return b.finish_circuit()
