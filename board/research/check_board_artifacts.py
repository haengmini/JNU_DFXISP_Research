#!/usr/bin/env python3
"""Check October YOLO replay inputs on the host without accessing the board."""

import argparse
import hashlib
import json
import shutil
from pathlib import Path


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def bundle_path(bundle, root, filename):
    if root == "boot":
        return bundle / "boot" / filename.name
    if root == "normal":
        return bundle / "exp" / "partials" / filename.name
    if root == "eval":
        folder = "partials_blc16" if filename.name.startswith("partial_") else "v2live"
        return bundle / "exp" / folder / filename.name
    return bundle / "exp" / filename


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("boot", "normal", "eval", "deployment"):
        parser.add_argument(f"--{name}", type=Path)
    parser.add_argument("--bundle", type=Path, help="Verify an existing staging directory")
    parser.add_argument("--stage", type=Path, help="Create a new host directory with the verified board files")
    parser.add_argument("--smoke", action="store_true", help="Check or stage one RAW frame and the baseline YOLOv8n model")
    roots = vars(parser.parse_args())
    stage = roots.pop("stage")
    bundle = roots.pop("bundle")
    smoke = roots.pop("smoke")
    if bundle and (stage or any(roots.values())):
        parser.error("--bundle is used on its own")
    if not bundle and not all(roots.values()):
        parser.error("provide --bundle or all four source directories")
    if stage is not None and stage.exists():
        parser.error(f"staging destination already exists: {stage}")
    manifest = Path(__file__).resolve().with_name("artifacts.sha256")
    failed = 0
    artifacts = []
    for line in manifest.read_text().splitlines():
        if not line or line.startswith("#"):
            continue
        expected, root, filename = line.split(maxsplit=2)
        filename = Path(filename)
        if smoke and root == "eval" and filename.suffix == ".xmodel":
            continue
        path = bundle_path(bundle, root, filename) if bundle else roots[root] / filename
        artifacts.append((root, filename, path))
        actual = sha256(path) if path.is_file() else ""
        status = "OK" if actual == expected else "MISSING" if not actual else "HASH MISMATCH"
        print(f"{status:13} {path}")
        failed += status != "OK"

    deployment = bundle / "exp" if bundle else roots["deployment"]
    try:
        dataset = json.loads((deployment / "dataset.json").read_text())
        checksums = json.loads((deployment / "manifest.json").read_text())["files"]
        frames = dataset["frames"]
        ids = {frame["id"] for frame in frames}
        if dataset["input"] != [1368, 912] or len(frames) != 200 or len(ids) != 200:
            raise ValueError("expected 200 distinct 1368×912 RAW12 frames")
        reference_name = Path("v2_quant/live_ref.json")
        reference_path = bundle_path(bundle, "eval", reference_name) if bundle else roots["eval"] / reference_name
        references = json.loads(reference_path.read_text())
        frame_keys = {
            ("night_" if frame_id.startswith("LOD/") else "day_") + frame_id.split("/")[-1]
            for frame_id in ids
        }
        expected_keys = {(arm, key) for arm in ("normal", "lowlight") for key in frame_keys}
        if len(references) != 400 or {(ref["arm"], ref["key"]) for ref in references} != expected_keys:
            raise ValueError("expected 400 ISP references covering both modes and all frames")
        for split, size in (("day", 100), ("night", 100), ("mixed", 200), ("mixed_blocks", 200)):
            if len(dataset[split]) != size or len(set(dataset[split])) != size or not set(dataset[split]) <= ids:
                raise ValueError(f"unexpected frame set for {split}")
        selected_frames = [frame for frame in frames if frame["id"] == dataset["night"][0]] if smoke else frames
        for frame in selected_frames:
            raw = deployment / frame["raw"]
            label = deployment / frame["label"]
            if (not raw.is_file() or raw.stat().st_size != 1368 * 912 * 2
                    or not label.is_file() or sha256(raw) != checksums[frame["raw"]]
                    or sha256(label) != checksums[frame["label"]]):
                print(f"INVALID FRAME {frame['id']}: {raw} / {label}")
                failed += 1
        for name in ("controller.py", "zcu_modes.py", "zcu_runtime.py"):
            relative = f"app/{name}"
            path = deployment / relative
            if not path.is_file() or sha256(path) != checksums[relative]:
                print(f"INVALID APP {name}")
                failed += 1
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"INVALID DATASET {error}")
        failed += 1
    print(f"Host artifact check: {failed} failure(s)")
    if not failed and stage is not None:
        stage.mkdir()
        for frame in selected_frames:
            for key in ("raw", "label"):
                relative = frame[key]
                target = stage / "exp" / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(deployment / relative, target)
        app = stage / "exp" / "app"
        app.mkdir()
        for name in ("controller.py", "zcu_modes.py", "zcu_runtime.py"):
            shutil.copy2(deployment / "app" / name, app / name)
        for root, filename, source in artifacts:
            target = bundle_path(stage, root, filename)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
        script = "board_v2_dfx_live.py"
        shutil.copy2(manifest.with_name(script),
                     stage / "exp" / "v2live" / script)
        print(f"Board files staged at {stage}")
    return int(failed != 0)


if __name__ == "__main__":
    raise SystemExit(main())
