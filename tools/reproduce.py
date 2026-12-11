# Copyright (c) 2026 Francisco Angulo de Lafuente
# ORCID 0009-0001-1634-7063 | Fran Quantum Lab | SPDX-License-Identifier: MIT
"""Recompute the portable experiments and fail if the published results change."""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8-sig"))


def run(name, *args):
    subprocess.run([sys.executable, "-B", str(ROOT / "src" / name), *args], cwd=ROOT, check=True)


if __name__ == "__main__":
    (ROOT / "runs").mkdir(exist_ok=True)
    run("benchmark.py", "data/angle_words.npz", "runs/shared.json")
    shared = read("runs/shared.json")
    if shared != read("evidence/shared.json"):
        raise ValueError("The complete shared-basis layout study changed")
    run("replay.py", "data/angle_words.npz", "runs/shared.json")
    run("physics.py", "--out", "runs/physics")
    run("hemisphere.py", "data/angle_words.npz", "data/tree-edges.json", "runs/hemisphere.json")
    new, recorded = read("runs/hemisphere.json"), read("evidence/hemisphere.json")
    for key in ("mixed_twin", "matrix", "negative_row_signs", "canonical_uint8_sha256"):
        if new[key] != recorded[key]:
            raise ValueError(f"Givens-tree experiment changed at {key}")
    run("leaf_search.py", "--budgets", "2", "3", "4", "--out", "runs/leaf-search.json")
    if [r["status"] for r in read("runs/leaf-search.json")] != ["unsat", "unsat", "sat"]:
        raise ValueError("Unexpected selected-inverse search result")
    print("Reproduced the chemistry layout grid, XOR replay, orbital projectors, quantum walk and DQI search.")
