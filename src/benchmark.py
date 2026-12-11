# Copyright (c) 2026 Francisco Angulo de Lafuente
# ORCID 0009-0001-1634-7063 | Fran Quantum Lab | SPDX-License-Identifier: MIT
# Preserve the copyright and permission notice in copies or substantial portions.
# Collaboration and citation: https://orcid.org/0009-0001-1634-7063
"""Reproduce the adaptive shared-basis compiler study and certify serialized native circuits."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

import numpy as np

from rom import analyze, apply_table, batches, compile_one
from shared_basis import compile_shared, design
from twin_search import LAYOUTS, TABLE_SHA, address_map, load_words, study


def write(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def grid_run(words):
    grid, natural = [], []
    for delta in batches(words, 5):
        natural.append(analyze(delta, 4, 0)[2]["toffoli"])
        row = []
        for low, polarity in LAYOUTS:
            _, idx = address_map(len(delta), low)
            _, count = design(delta[idx], polarity)
            row.append(count)
        grid.append(row)
    result = study(np.asarray(grid))
    return dict(words_sha256=TABLE_SHA, matrix=grid, original=natural, original_total=sum(natural),
                original_confirmation=sum(natural[5:]), **result)


def native_run(words, stats, npz, root):
    import kickmix as km
    seeds = (743901, 811811)
    paths = {label: root / label / "dfthcsos" for label in ("control", "twin", "exhaustive")}
    for path in paths.values():
        path.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(npz, path / "submission.npz")
    records = []
    for i, delta in enumerate(batches(words, 5)):
        row = stats["rows"][i]
        labels = (("control", 0), ("twin", row["selected"]), ("exhaustive", row["exhaustive_id"]))
        for label, layout in labels:
            low, polarity = LAYOUTS[layout]
            order, idx = address_map(len(delta), low)
            if label == "control":
                circ = compile_one(delta, 4, 0, order)
                expected = stats["original"][i]
            else:
                basis, expected = design(delta[idx], polarity)
                circ = compile_shared(delta[idx], polarity, order, basis)
            filename = paths[label] / f"angle_k_{i}.kmb"
            circ.to_file(str(filename), format="kmb")
            native = km.Circuit.from_file(str(filename), format="kmb")
            count = native.operation_statistics().num_toffoli_like
            if count != expected or native.num_qubits > 128:
                raise AssertionError((label, i, count, expected, native.num_qubits))
            trials = 0
            for seed in seeds:
                rng = np.random.default_rng(seed + i)
                for incoming in (np.zeros_like(delta), np.full_like(delta, 127),
                                 rng.integers(0, 128, size=delta.shape, dtype=np.uint64)):
                    observed = apply_table(native, incoming, seed + i)
                    if not np.array_equal(observed, np.bitwise_xor(incoming, delta)):
                        raise AssertionError((label, i, seed, "wrong target word"))
                    trials += len(delta)
            records.append(dict(algorithm=label, loader=i, layout=layout, toffoli=count,
                                qubits=native.num_qubits, native_cases=trials,
                                sha256=hashlib.sha256(filename.read_bytes()).hexdigest()))
    return dict(seeds=seeds, records=records, status="PASS", native_cases=sum(r["native_cases"] for r in records))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("words", type=Path)
    parser.add_argument("results", type=Path)
    parser.add_argument("--native-out", type=Path)
    parser.add_argument("--npz", type=Path)
    args = parser.parse_args()
    words = load_words(args.words)
    if args.native_out:
        upstream_sha = "29874860b2c1f10fdc15852c5be38464c5ee863e0f0c884b8b7929bfa7cc95f1"
        if args.npz is None or hashlib.sha256(args.npz.read_bytes()).hexdigest() != upstream_sha:
            parser.error("--native-out requires the unmodified public V12 submission.npz from NOTICE.md")
        if not np.array_equal(words, load_words(args.npz)):
            parser.error("Input word array and complete parameter file disagree")
        proof = native_run(words, json.loads(args.results.read_text()), args.npz, args.native_out)
        write(args.native_out / "verified.json", proof)
        print(proof["status"], proof["native_cases"])
    else:
        result = grid_run(words)
        write(args.results, result)
        print({k: v for k, v in result.items() if isinstance(v, (int, float))})
