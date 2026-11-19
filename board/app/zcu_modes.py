#!/usr/bin/env python3
"""Seven-mode experiment runner for the unified ZCU104 shell (board-side).

  isp-normal   RM_0 only, ISP alone           isp-lowlight  RM_1 only, ISP alone (needs one verified DFX swap first)
  dpu-jpg      DPU alone on JPG inputs         normal-dpu / lowlight-dpu   ISP -> DPU detector
  dfx-isp      checker-driven RM selection     dfx-dpu       checker-driven RM selection -> DPU detector

All ISP/checker/DFX access goes through controller.Controller (single owner, permit read-back, fault latch).
RM_1 modes reach the Lowlight RM through the checker's forced mode (mode register 1), i.e. through the same guarded DFX path.
In this shell a "single" ISP result is therefore NOT the standalone-design resource/power baseline.

Usage: zcu_modes.py MODE --root /home/root/exp --out RESULTS.jsonl [--subset day|night|mixed|mixed_blocks] [--limit N]
Stops on the first SafetyError (fault latched, PL left in HOLD); never auto-retries.
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import zcu_runtime as R                      # noqa: E402
from controller import Controller, SafetyError, RM, CHECK, DFX   # noqa: E402

AP_START, AP_DONE, AP_IDLE = 1, 2, 4
RAW_LO, RAW_HI, RGB_LO, RGB_HI, W_REG, H_REG = 0x10, 0x14, 0x1C, 0x20, 0x28, 0x30
OUT_W, OUT_W_CTRL, OUT_H, OUT_H_CTRL = 0x38, 0x3C, 0x48, 0x4C
# checker (offsets from the XSA header comment): raw ptr 0x10/0x14, width 0x1c, height 0x24, mode 0x2c,
# dark_pixel_threshold 0x34, verdict 0x3c, enter 0x44, exit 0x4c
C_RAW, C_W, C_H, C_MODE, C_DARK, C_VERD, C_ENTER, C_EXIT = 0x10, 0x1C, 0x24, 0x2C, 0x34, 0x3C, 0x44, 0x4C
MODE_NORMAL, MODE_LOW, MODE_AUTO = 0, 1, 2
DARK_THR, VERDICT, ENTER, EXIT = 256, 62, 64, 60    # raw12 16<<4; deployed C1 / Schmitt band (checker.hpp)

MODES = ["isp-normal", "isp-lowlight", "dpu-jpg", "normal-dpu", "lowlight-dpu", "dfx-isp", "dfx-dpu"]


def pad16(b):
    return b + b"\0" * ((-len(b)) % 16)


def load_dataset(root):
    d = json.load(open(os.path.join(root, "dataset.json")))
    by_id = {f["id"]: f for f in d["frames"]}
    sets = {"day": d["day"], "night": d["night"], "mixed": d["mixed"], "mixed_blocks": d["mixed_blocks"]}
    for k, ids in sets.items():
        missing = [i for i in ids if i not in by_id]
        if missing:
            raise SystemExit(f"dataset.json subset {k}: unknown ids {missing[:3]}")
    return d, by_id, sets


class Board:
    def __init__(self, root, timeout_s=5.0, lock="/var/lock/zcu_pl.lock", cold_boot_verified=False):
        self.root = root
        self.io = R.UioBackend()
        self.buf = R.DdrBuffer()
        self.ctrl = Controller(self.io, lock, guard_shell_verified=True, timeout_s=timeout_s)
        # Only legitimate right after a cold power-up of THIS shell (POR RM_0, guard in reset state). The CLI refuses without the flag.
        if cold_boot_verified:
            self.ctrl.recover(0, external_recovery_verified=True)

    # ---- RM management (guard-checked); partials are staged once and read back
    def stage_partials(self, p0, p1):
        return {0: self.buf.stage_partial(0, p0), 1: self.buf.stage_partial(1, p1)}

    def current_rm(self):
        return (self.io.read(DFX) >> 8) & 0xFFFF

    def _cfg_checker(self, width, height, mode):
        def f(io):
            io.write(CHECK + C_RAW, (R.BUF_PHYS + R.RAW_OFF) & 0xFFFFFFFF); io.write(CHECK + C_RAW + 4, 0)
            io.write(CHECK + C_W, width); io.write(CHECK + C_H, height); io.write(CHECK + C_MODE, mode)
            io.write(CHECK + C_DARK, DARK_THR); io.write(CHECK + C_VERD, VERDICT)
            io.write(CHECK + C_ENTER, ENTER); io.write(CHECK + C_EXIT, EXIT)
        return f

    def scan_decide(self, raw, width, height, mode):
        """Stage RAW, run the static checker, return dict with selected mode, dark count and any swap time (s)."""
        self.buf.mm[R.RAW_OFF:R.RAW_OFF + len(pad16(raw))] = pad16(raw)
        c = self.ctrl
        t0 = time.perf_counter()
        c.scan(self._cfg_checker(width, height, mode))
        sel, dark, pending = c.scan_outcome()
        t_scan = time.perf_counter() - t0
        swap_s = None
        if pending is None:
            c.cancel_scan()
        else:
            t1 = time.perf_counter(); c.swap(pending); swap_s = time.perf_counter() - t1
        return {"selected_mode": sel, "dark_count": dark, "swap_to": pending, "swap_s": swap_s, "scan_s": t_scan}

    def ensure_rm(self, target, width, height, raw):
        """Reach RM `target` through the guarded path: forced checker mode, one verified swap."""
        if self.current_rm() == target:
            return None
        return self.scan_decide(raw, width, height, MODE_LOW if target == 1 else MODE_NORMAL)

    # ---- one ISP frame
    def isp_frame(self, raw, width, height):
        buf, io, c = self.buf, self.io, self.ctrl
        buf.mm[R.RAW_OFF:R.RAW_OFF + len(pad16(raw))] = pad16(raw)

        def cfg(io_):
            io_.write(RM + RAW_LO, (R.BUF_PHYS + R.RAW_OFF) & 0xFFFFFFFF); io_.write(RM + RAW_HI, 0)
            io_.write(RM + RGB_LO, (R.BUF_PHYS + R.RGB_OFF) & 0xFFFFFFFF); io_.write(RM + RGB_HI, 0)
            io_.write(RM + W_REG, width); io_.write(RM + H_REG, height)
        t0 = time.perf_counter()
        c.start_frame(cfg); c.complete_frame()
        isp_ms = (time.perf_counter() - t0) * 1e3
        ow, oh = io.read(RM + OUT_W), io.read(RM + OUT_H)
        n = ow * oh * 4
        if R.RGB_OFF + n + 16 > R.BUF_SIZE:
            raise R.HwError(f"RGB {ow}x{oh} overruns buffer")
        rgb = bytes(buf.mm[R.RGB_OFF:R.RGB_OFF + n + ((-n) % 16)])[:n]
        return rgb, ow, oh, isp_ms


def rgb_to_array(rgb, w, h):
    import numpy as np
    wd = np.frombuffer(rgb, dtype="<u4")
    if wd.size != w * h:
        raise ValueError(f"RGB size {wd.size} != {w}x{h}")
    return np.stack([(wd >> 16) & 255, (wd >> 8) & 255, wd & 255], axis=-1).astype("uint8").reshape(h, w, 3)


def detector(args):
    import run_detector as rd
    dpu = rd.DpuSubgraphRunner(args.xmodel)
    import numpy as np
    anchors = np.load(args.anchors) if args.model == "ssdlite" else None
    iou = args.iou if args.iou is not None else (0.45 if args.model == "yolov8n" else 0.55)

    def run(rgb_arr, size=dpu.input_size):
        t0 = time.perf_counter(); x = rd.preprocess(rgb_arr, size, args.norm); t1 = time.perf_counter()
        outs = dpu.run(x); t2 = time.perf_counter()
        dets = (rd.yolov8_postprocess(outs, size, len(rd.CLASSES), args.conf, iou) if args.model == "yolov8n"
                else rd.ssdlite_postprocess(outs, anchors, size, args.conf, iou))
        t3 = time.perf_counter()
        return dets, {"pre_ms": (t1 - t0) * 1e3, "dpu_ms": (t2 - t1) * 1e3, "post_ms": (t3 - t2) * 1e3}, size
    return run, rd


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=MODES)
    ap.add_argument("--root", required=True, help="experiment root with dataset.json, bayer/, jpg/, models/, partials/")
    ap.add_argument("--out", required=True)
    ap.add_argument("--subset", default="mixed", choices=["day", "night", "mixed", "mixed_blocks"])
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--model", choices=["yolov8n", "ssdlite"], default="yolov8n")
    ap.add_argument("--xmodel", default=None)
    ap.add_argument("--anchors", default=None)
    ap.add_argument("--norm", choices=["unit", "pm1"], default="unit")
    ap.add_argument("--conf", type=float, default=0.001)
    ap.add_argument("--iou", type=float, default=None)
    ap.add_argument("--power-period", type=float, default=0.1)
    ap.add_argument("--cold-boot-verified", action="store_true",
                    help="assert the board was power-cycled with this shell right before this run (required for ISP modes)")
    args = ap.parse_args()

    d, by_id, sets = load_dataset(args.root)
    ids = sets[args.subset][: args.limit or None]
    use_isp = args.mode != "dpu-jpg"
    use_dpu = args.mode in ("dpu-jpg", "normal-dpu", "lowlight-dpu", "dfx-dpu")
    det = rd = None
    if use_dpu:
        args.xmodel = args.xmodel or os.path.join(args.root, "models",
                                                  "yolov8n_dpu.xmodel" if args.model == "yolov8n" else "ssdlite_mbv3_dpu.xmodel")
        args.anchors = args.anchors or os.path.join(args.root, "app", "ssdlite_anchors.npy")
        det, rd = detector(args)

    sampler = R.PowerSampler(args.power_period); sampler.start()
    board = None
    out = open(args.out, "w")
    out.write(json.dumps({"meta": {"mode": args.mode, "subset": args.subset, "n": len(ids), "model": args.model,
                                    "host": os.uname().nodename, "t0": time.time()}}) + "\n")
    rc = 0
    try:
        if use_isp:
            if not args.cold_boot_verified:
                raise SystemExit("ISP/DFX modes need --cold-boot-verified (fresh power-up): guard recovery is only valid then")
            board = Board(args.root, cold_boot_verified=True)
            hashes = board.stage_partials(os.path.join(args.root, "partials", "partial_normal.icap.bin"),
                                          os.path.join(args.root, "partials", "partial_lowlight.icap.bin"))
            out.write(json.dumps({"partials_sha256": hashes}) + "\n")
        for k, fid in enumerate(ids):
            f = by_id[fid]; rec = {"id": fid, "i": k}
            sampler.phase = "frame"
            if args.mode == "dpu-jpg":
                from PIL import Image
                import numpy as np
                stem = fid.split("/")[1]
                img = np.asarray(Image.open(os.path.join(args.root, "jpg", fid.split("/")[0], stem + ".jpg")).convert("RGB"))
                dets, tm, size = det(img)
                rec.update(tm, width=img.shape[1], height=img.shape[0], detections=dets)
            else:
                raw = open(os.path.join(args.root, f["raw"]), "rb").read()
                W, H = d["input"]
                if len(raw) != W * H * 2:
                    raise R.HwError(f"{f['raw']}: {len(raw)} B != {W*H*2}")
                if args.mode in ("isp-normal", "normal-dpu"):
                    rec["rm_switch"] = board.ensure_rm(0, W, H, raw)
                elif args.mode in ("isp-lowlight", "lowlight-dpu"):
                    rec["rm_switch"] = board.ensure_rm(1, W, H, raw)
                else:
                    sampler.phase = "scan_swap"
                    rec["checker"] = board.scan_decide(raw, W, H, MODE_AUTO)
                    sampler.phase = "frame"
                rec["rm"] = board.current_rm()
                rgb, ow, oh, isp_ms = board.isp_frame(raw, W, H)
                rec.update(isp_ms=isp_ms, width=ow, height=oh)
                if use_dpu:
                    arr = rgb_to_array(rgb, ow, oh)
                    dets, tm, size = det(arr)
                    sx, sy = ow / size, oh / size
                    rec.update(tm, detections=[[b[0]*sx, b[1]*sy, b[2]*sx, b[3]*sy, b[4], b[5]] for b in dets])
            out.write(json.dumps(rec) + "\n"); out.flush()
    except SafetyError as e:
        rc = 3
        out.write(json.dumps({"FAULT": str(e)}) + "\n")
        print("SAFETY FAULT -- PL held, no retry:", e, file=sys.stderr)
    finally:
        rows = sampler.finish()
        out.write(json.dumps({"power_samples": len(rows)}) + "\n")
        json.dump(rows, open(args.out + ".power.json", "w"))
        out.close()
        if board:
            board.ctrl.close()
    sys.exit(rc)


if __name__ == "__main__":
    main()
