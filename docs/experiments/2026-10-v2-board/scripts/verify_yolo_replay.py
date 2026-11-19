#!/usr/bin/env python3
"""Verify a collected YOLOv8n DFX replay against the input bundle."""

import argparse
import json
from pathlib import Path


SPLITS = ("night", "day", "mixed", "mixed_blocks")
MODELS = ("old", "s0", "s1", "s2")


def read_jsonl(path):
    with path.open() as stream:
        return [json.loads(line) for line in stream]


def reference_key(frame_id):
    prefix = "night_" if frame_id.startswith("LOD/") else "day_"
    return prefix + frame_id.split("/")[-1]


def verify(bundle, results, prior):
    experiment = bundle / "exp"
    dataset = json.loads((experiment / "dataset.json").read_text())
    reference_rows = json.loads((experiment / "v2live/live_ref.json").read_text())
    references = {(row["arm"], row["key"]): row["board_rgb_sha256"] for row in reference_rows}
    status = json.loads((results / "status.json").read_text())
    if status.get("state") != "COMPLETE" or status.get("completed") != list(SPLITS):
        raise ValueError(f"board run did not complete: {status}")

    frame_count = 0
    detection_count = 0
    previous_rm = 0  # The checked cold boot starts in Normal.
    summary = {}
    for split in SPLITS:
        metadata = read_jsonl(results / f"dfx_meta_{split}.jsonl")
        expected_ids = [reference_key(frame_id) for frame_id in dataset[split]]
        if [row["id"] for row in metadata] != expected_ids:
            raise ValueError(f"frame sequence mismatch in {split}")
        switches = 0
        lowlight = 0
        for index, row in enumerate(metadata):
            rm = row["rm"]
            if rm not in (0, 1):
                raise ValueError(f"invalid RM in {split}:{index}")
            arm, width, height = ("lowlight", 684, 456) if rm else ("normal", 1368, 912)
            if (row["arm"], row["w"], row["h"], row["idx"], row["subset"]) != (arm, width, height, index, split):
                raise ValueError(f"metadata mismatch in {split}:{index}")
            if row["rgb_sha256"] != references[(arm, row["id"])]:
                raise ValueError(f"ISP output checksum mismatch in {split}:{index}")
            lowlight += rm
            switches += rm != previous_rm
            previous_rm = rm
        frame_count += len(metadata)
        summary[split] = {"frames": len(metadata), "lowlight": lowlight, "switches": switches}

        for model in MODELS:
            filename = f"dfx_{model}_{split}.jsonl"
            predictions = read_jsonl(results / filename)
            if len(predictions) != len(metadata):
                raise ValueError(f"prediction count mismatch in {filename}")
            for prediction, row in zip(predictions, metadata):
                if (prediction["id"], prediction["rm"], prediction["width"], prediction["height"]) != (
                    row["id"], row["rm"], row["w"], row["h"]
                ) or not isinstance(prediction["detections"], list):
                    raise ValueError(f"prediction record mismatch in {filename}: {row['id']}")
            detection_count += len(predictions)
            if prior is not None:
                previous = read_jsonl(prior / filename)
                fields = ("id", "rm", "width", "height", "detections")
                if len(previous) != len(predictions) or any(
                    any(old[field] != new[field] for field in fields)
                    for old, new in zip(previous, predictions)
                ):
                    raise ValueError(f"predictions differ from prior run in {filename}")
    return {
        "state": status["state"],
        "isp_checksums_verified": frame_count,
        "prediction_records_verified": detection_count,
        "matches_prior_detections": True if prior is not None else None,
        "switches": sum(row["switches"] for row in summary.values()),
        "splits": summary,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--prior", type=Path)
    args = parser.parse_args()
    try:
        result = verify(args.bundle, args.results, args.prior)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"Replay verification failed: {error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
