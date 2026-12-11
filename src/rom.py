# Copyright (c) 2026 Francisco Angulo de Lafuente
# ORCID 0009-0001-1634-7063 | Fran Quantum Lab | SPDX-License-Identifier: MIT
# Preserve the copyright and permission notice in copies or substantial portions.
# Collaboration and citation: https://orcid.org/0009-0001-1634-7063

"""Exact XOR angle loaders and native verification."""
import numpy as np


def bits(x):
    while x:
        b=x & -x
        yield b.bit_length()-1
        x ^= b


def batches(words,j):
    padding=(-words.shape[1])%j
    rows=np.pad(words,((0,0),(0,padding))).reshape(len(words),-1,j)
    prev=np.zeros((len(words),j),np.uint64)
    for k in range(rows.shape[1]):
        nxt=rows[:,k,:]
        yield prev^nxt
        prev=nxt


def factor(coeffs):
    # A GF(2) matrix as sum of outer products (low monomial parities, output masks).
    basis={}
    for m,vector in enumerate(coeffs[1:],1):
        while vector:
            pivot=vector.bit_length()-1
            if pivot not in basis:
                basis[pivot]=[vector,1<<m]
                break
            v,tag=basis[pivot]
            basis[pivot][1]=tag^(1<<m)
            vector^=v
    return tuple((tag,v) for v,tag in basis.values())


def matrix(delta, k, polarity):
    """Coefficients of high and low monomials, in the chosen polarity."""
    size = 1 << k
    table = [sum(int(v) << (7 * i) for i, v in enumerate(row)) for row in delta.tolist()]
    groups = []
    for offset in range(0, len(table), size):
        row = table[offset:offset + size]
        count = len(row)
        row.extend(row[min(range(count), key=lambda a: ((i ^ a).bit_count(), a))]
                   for i in range(count, size))
        groups.append([row[i ^ polarity] for i in range(size)])
    for row in groups:
        for b in range(k):
            step = 1 << b
            for m in range(size):
                if m & step:
                    row[m] ^= row[m ^ step]
    # A downward-closed set contains every subset used in the Mobius transform.
    for b in range((len(groups) - 1).bit_length()):
        step = 1 << b
        for h in range(len(groups)):
            if h & step:
                groups[h] = [a ^ v for a, v in zip(groups[h], groups[h ^ step], strict=True)]
    return list(zip(*groups))


def analyze(delta, k, polarity):
    coeff = matrix(delta, k, polarity)
    high_count = len(coeff[0])
    high_bits = (high_count - 1).bit_length()
    high_products = high_count - 1 - high_bits
    low_products = (1 << k) - 1 - k
    ranks = [()] + [factor(x) for x in coeff[1:]]
    width = k + high_bits + 7 * delta.shape[1] + high_products + max(0, k - 1)
    return coeff, ranks, dict(toffoli=high_products + low_products + sum(map(len, ranks)), width=width)


def compile_one(delta, k, polarity, wire_order):
    import kickmix as km
    coeff, ranks, estimate = analyze(delta, k, polarity)
    high_count = len(coeff[0])
    high_bits = (high_count - 1).bit_length()
    b = km.CircuitBuilder()
    address = list(b.create_quantum_register(k + high_bits, "selection"))
    address = [address[physical] for physical in wire_order]
    out = [q for i in range(delta.shape[1]) for q in b.create_quantum_register(7, f"word_{i}")]
    high = {1 << i: address[k + i] for i in range(high_bits)}
    products = []
    for m in range(1, high_count):
        if m not in high:
            i = m & -m
            a, c = high[i], high[m ^ i]
            t = b.alloc_qubits(1)[0]
            b.init_and(a, c, t)
            high[m] = t
            products.append((a, c, t))
    for i in bits(polarity):
        b.x(address[i])
    work = list(b.alloc_qubits(max(0, k - 1)))

    def fan(q, mask):
        for i in bits(mask):
            b.cx(q, out[i])

    for j in bits(coeff[0][0]):
        b.x(out[j])
    for h, row in enumerate(coeff[0][1:], 1):
        fan(high[h], row)

    def apply(m, flag):
        fan(flag, coeff[m][0])
        for tag, mask in ranks[m]:
            wires = [high[i] for i in bits(tag)]
            for w in wires[1:]:
                b.cx(w, wires[0])
            pivot = next(bits(mask))
            targets = list(bits(mask ^ (1 << pivot)))
            for i in targets:
                b.cx(out[pivot], out[i])
            b.ccx(flag, wires[0], out[pivot])
            for i in targets:
                b.cx(out[pivot], out[i])
            for w in reversed(wires[1:]):
                b.cx(w, wires[0])

    def descend(m, flag, start, depth):
        apply(m, flag)
        for i in range(start, k):
            t = work[depth]
            b.init_and(flag, address[i], t)
            descend(m | (1 << i), t, i + 1, depth + 1)
            b.del_and(flag, address[i], t)

    for i in range(k):
        descend(1 << i, address[i], i + 1, 0)
    for i in bits(polarity):
        b.x(address[i])
    for a, c, t in reversed(products):
        b.del_and(a, c, t)
    circuit = b.finish_circuit()
    if circuit.operation_statistics().num_toffoli_like != estimate["toffoli"] or circuit.num_qubits > estimate["width"]:
        raise ValueError("Binary matrix synthesis exceeded its native resource estimate")
    return circuit


def packed(column, bit):
    return int.from_bytes(np.packbits((column >> bit) & 1, bitorder="little").tobytes(), "little")


def read_register(sim, register, count):
    column = np.zeros(count, dtype=np.uint64)
    for bit, q in enumerate(register):
        raw = sim.read_across_shots(q, out=int).to_bytes((count + 7) // 8, "little")
        bits = np.unpackbits(np.frombuffer(raw, np.uint8), bitorder="little")[:count]
        column |= bits.astype(np.uint64) << bit
    return column


def apply_table(circuit, incoming, seed):
    import kickmix as km
    n, j = incoming.shape
    selection = np.arange(n, dtype=np.uint64)
    sim = km.Simulator(batch_size=n, seed=seed, counting_operations=True)
    sim.use_same_registers_as(circuit)
    sim.clear_for_shot()
    regs = circuit.register_data
    word_regs = [regs[f"word_{i}"] for i in range(j)]
    for register, data in zip([regs["selection"], *word_regs], [selection, *incoming.T], strict=True):
        for bit, q in enumerate(register):
            sim.write_across_shots(q, packed(data, bit))
    sim.do(circuit)
    visible = set(regs["selection"]).union(*(set(r) for r in word_regs))
    if any(sim.read_across_shots(km.q(i), out=int) for i in range(circuit.num_qubits) if km.q(i) not in visible):
        raise ValueError("Dirty chemistry ancilla")
    if np.any(read_register(sim, regs["selection"], n) != selection) or any(sim.read_shot_phase(i) != 0 for i in range(n)):
        raise ValueError("Address or phase was not restored")
    return np.column_stack([read_register(sim, r, n) for r in word_regs])
