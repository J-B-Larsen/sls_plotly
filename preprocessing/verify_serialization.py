#!/usr/bin/env python3

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np


HEADER = "# sts-card-aggregate-sha256-v1"

EXPECTED_ARRAYS = {
    "colored_pair_counts": (
        "colored_pair_counts.npy",
        ["context", "version", "picked_upgraded", "rejected_upgraded", "picked_card", "rejected_card"],
        (2, 2, 72, 72),
    ),
    "colorless_pair_counts": (
        "colorless_pair_counts.npy",
        ["context", "version", "picked_upgraded", "rejected_upgraded", "picked_card", "rejected_card"],
        (2, 2, 35, 35),
    ),
    "colored_offered": ("colored_offered.npy", ["context", "version", "upgraded", "card"], (2, 72)),
    "colored_picked": ("colored_picked.npy", ["context", "version", "upgraded", "card"], (2, 72)),
    "colored_picked_win": ("colored_picked_win.npy", ["context", "version", "upgraded", "card"], (2, 72)),
    "colored_picked_heart_win": ("colored_picked_heart_win.npy", ["context", "version", "upgraded", "card"], (2, 72)),
    "colorless_offered": ("colorless_offered.npy", ["context", "version", "upgraded", "card"], (2, 35)),
    "colorless_picked": ("colorless_picked.npy", ["context", "version", "upgraded", "card"], (2, 35)),
    "colorless_picked_win": ("colorless_picked_win.npy", ["context", "version", "upgraded", "card"], (2, 35)),
    "colorless_picked_heart_win": ("colorless_picked_heart_win.npy", ["context", "version", "upgraded", "card"], (2, 35)),
}

EXPECTED_CONTEXT = {
    "axis_order": ["character", "ascension", "act_segment", "hp_bucket"],
    "characters": ["IRONCLAD", "THE_SILENT", "DEFECT", "WATCHER"],
    "ascensions": [0, 20],
    "act_segments": [[1, 8], [9, 17], [18, 25], [26, 34], [35, 42], [43, 51], [52, None]],
    "hp_bucket_size": 5,
    "hp_bucket_count": 50,
}

EXPECTED_CONTEXT_COUNT = 4 * 2 * 7 * 50


def read_expected(path: Path):
    expected = {}

    with path.open(encoding="utf-8") as file:
        if file.readline().rstrip("\n") != HEADER:
            raise ValueError("Unknown verification file format")
        if file.readline().rstrip("\n") != "tensor\tversion\tcounter_count\tsha256":
            raise ValueError("Invalid verification file header")

        for line_number, line in enumerate(file, start=3):
            tensor, version, count, digest = line.rstrip("\n").split("\t")
            key = (tensor, version)
            if key in expected:
                raise ValueError(f"Duplicate verification entry on line {line_number}: {key}")
            expected[key] = (int(count), digest)

    return expected


def verify(store: Path):
    with (store / "metadata.json").open(encoding="utf-8") as file:
        metadata = json.load(file)

    if metadata.get("format") != "sts-card-aggregate-npy" or metadata.get("format_version") != 1:
        raise ValueError("Unexpected aggregate format")
    if metadata.get("dtype") != "<u4":
        raise ValueError("Unexpected aggregate dtype")
    if metadata.get("context") != EXPECTED_CONTEXT:
        raise ValueError("Context metadata does not match format version 1")

    arrays = metadata["arrays"]
    if set(arrays) != set(EXPECTED_ARRAYS):
        raise ValueError("Array set does not match format version 1")
    for tensor, (filename, axes, _) in EXPECTED_ARRAYS.items():
        if arrays[tensor] != {"file": filename, "axes": axes}:
            raise ValueError(f"Metadata for {tensor} does not match format version 1")

    versions = metadata["versions"]
    expected = read_expected(store / "verification.sha256.tsv")

    required = {(tensor, version) for tensor in arrays for version in versions}
    missing = required - expected.keys()
    extra = expected.keys() - required
    if missing or extra:
        if missing:
            print(f"Missing verification entries: {len(missing)}")
        if extra:
            print(f"Unexpected verification entries: {len(extra)}")
        return False

    ok = True

    for tensor, info in arrays.items():
        array = np.load(store / info["file"], mmap_mode="r", allow_pickle=False)
        expected_shape = (EXPECTED_CONTEXT_COUNT, len(versions), *EXPECTED_ARRAYS[tensor][2])
        if array.shape != expected_shape:
            print(f"FAIL {tensor}: expected shape {expected_shape}, got {array.shape}")
            ok = False
            continue
        if array.dtype != np.dtype("<u4"):
            print(f"FAIL {tensor}: expected dtype <u4, got {array.dtype}")
            ok = False
            continue
        if array.ndim < 2 or array.shape[1] != len(versions):
            print(f"FAIL {tensor}: version axis does not match metadata")
            ok = False
            continue

        hashers = [hashlib.sha256() for _ in versions]
        counts = [0] * len(versions)

        # The files are physically [context][version][...]. Walk them in that
        # order so verification stays sequential and low-memory. Each hasher
        # therefore receives one version's contexts in the same logical order
        # as the original flat C++ counter vector.
        for context in range(array.shape[0]):
            for version_index in range(len(versions)):
                block = array[context, version_index]
                if not block.flags.c_contiguous:
                    raise ValueError(f"Unexpected non-contiguous block in {tensor}")
                hashers[version_index].update(block)
                counts[version_index] += block.size

        tensor_ok = True
        for version_index, version in enumerate(versions):
            actual = (counts[version_index], hashers[version_index].hexdigest())
            wanted = expected[(tensor, version)]
            if actual != wanted:
                print(f"FAIL {tensor} / {version}")
                if actual[0] != wanted[0]:
                    print(f"  count: expected {wanted[0]}, got {actual[0]}")
                if actual[1] != wanted[1]:
                    print(f"  sha256: expected {wanted[1]}")
                    print(f"          got {actual[1]}")
                tensor_ok = False
                ok = False

        if tensor_ok:
            print(f"OK   {tensor}")

    return ok


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("store", type=Path)
    args = parser.parse_args()

    try:
        ok = verify(args.store)
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as error:
        print(f"Verification error: {error}")
        raise SystemExit(2)

    if not ok:
        raise SystemExit(1)

    print("Serialization verified: every counter matches.")


if __name__ == "__main__":
    main()
