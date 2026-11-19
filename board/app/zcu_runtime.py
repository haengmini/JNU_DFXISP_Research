"""ZCU104 unified-shell runtime: UIO MMIO backend, hwmon power sampler, DFX/guard session.

Scope: this file is board-side code. It has been unit-tested against fakes on the host only.
It does NOT prove MMIO behaviour, ICAP success, or power readings -- those are board-session facts.

Address map (hardware/unified_final_v2/*.xsa, DTB linux,uio-name):
  isp-control      0xA0000000 64K   (RP: Normal or Lowlight HLS ISP, identical register map)
  dpu              0xA1000000 16M   (kernel driver, not touched here)
  dfx-controller   0xA2000000 64K
  checker          0xA3000000 64K ctrl, 0xA3010000 64K status  (one UIO, two maps)
  frame-idle-gpio  0xA3020000 64K   (AXI GPIO dual: ch1 out[7:0] guard control, ch2 in[31:0] guard status)
  normalisp-buffer 0x70000000 16M   (reserved no-map DDR)
"""
import hashlib
import mmap
import os
import struct
import threading
import time

BUF_PHYS = 0x70000000
BUF_SIZE = 0x1000000
RAW_OFF = 0x000000
RGB_OFF = 0x300000
# Partial bitstreams live inside the reserved region, above the largest ISP RGB end (0x7C2600):
PARTIAL_OFF = {0: 0x800000, 1: 0xA00000}          # RM_0 Normal, RM_1 Lowlight; matches DFXC BS_ADDRESS in the XSA
PARTIAL_PHYS = {k: BUF_PHYS + v for k, v in PARTIAL_OFF.items()}
PARTIAL_SIZE = 1447292                             # exact size of format_bin_for_icap output
assert PARTIAL_PHYS == {0: 0x70800000, 1: 0x70A00000}

REGIONS = [  # (uio name, phys base, size, map index)
    ("isp-control", 0xA0000000, 0x10000, 0),
    ("dfx-controller", 0xA2000000, 0x10000, 0),
    ("checker", 0xA3000000, 0x10000, 0),
    ("checker", 0xA3010000, 0x10000, 1),
    ("frame-idle-gpio", 0xA3020000, 0x10000, 0),
]


class HwError(RuntimeError):
    pass


def find_uio(name, sysfs="/sys/class/uio"):
    hits = []
    for e in sorted(os.listdir(sysfs)):
        with open(f"{sysfs}/{e}/name") as f:
            if f.read().strip() == name:
                hits.append(e)
    if len(hits) != 1:
        raise HwError(f"UIO {name!r}: expected exactly one device, found {hits}")
    return hits[0]


def uio_map_addr(entry, idx, sysfs="/sys/class/uio"):
    with open(f"{sysfs}/{entry}/maps/map{idx}/addr") as f:
        a = int(f.read().strip(), 16)
    with open(f"{sysfs}/{entry}/maps/map{idx}/size") as f:
        s = int(f.read().strip(), 16)
    return a, s


class UioBackend:
    """Absolute-address MMIO over /dev/uioN. Verifies the kernel-reported physical base for every
    region BEFORE the first register access, so a mis-ordered or mis-named UIO cannot be touched."""

    def __init__(self, regions=REGIONS, sysfs="/sys/class/uio", dev="/dev"):
        self.maps = []
        self._fds = []
        for name, base, size, idx in regions:
            entry = find_uio(name, sysfs)
            addr, sz = uio_map_addr(entry, idx, sysfs)
            if addr != base or sz < size:
                raise HwError(f"{name} map{idx}: kernel says {addr:#x}/{sz:#x}, expected {base:#x}/{size:#x}")
            fd = os.open(f"{dev}/{entry}", os.O_RDWR | os.O_SYNC)
            self._fds.append(fd)
            mm = mmap.mmap(fd, size, mmap.MAP_SHARED, mmap.PROT_READ | mmap.PROT_WRITE, offset=idx * mmap.PAGESIZE)
            self.maps.append((base, size, mm))

    def _loc(self, addr):
        if addr & 3:
            raise HwError(f"unaligned MMIO {addr:#x}")
        for base, size, mm in self.maps:
            if base <= addr < base + size:
                return mm, addr - base
        raise HwError(f"MMIO address {addr:#x} is not in any mapped region")

    def read(self, addr):
        mm, off = self._loc(addr)
        return struct.unpack_from("<I", mm, off)[0]

    def write(self, addr, val):
        mm, off = self._loc(addr)
        struct.pack_into("<I", mm, off, val & 0xFFFFFFFF)

    def barrier(self):
        # O_SYNC UIO mappings are device memory (ordered per region); callers add read-back where it matters.
        pass

    def close(self):
        for _, _, mm in self.maps:
            mm.close()
        for fd in self._fds:
            os.close(fd)
        self.maps, self._fds = [], []


class DdrBuffer:
    """The 16 MiB reserved buffer (normalisp-buffer UIO)."""

    def __init__(self, sysfs="/sys/class/uio", dev="/dev"):
        entry = find_uio("normalisp-buffer", sysfs)
        addr, sz = uio_map_addr(entry, 0, sysfs)
        if addr != BUF_PHYS or sz != BUF_SIZE:
            raise HwError(f"buffer UIO is {addr:#x}/{sz:#x}, expected {BUF_PHYS:#x}/{BUF_SIZE:#x}")
        self.fd = os.open(f"{dev}/{entry}", os.O_RDWR | os.O_SYNC)
        self.mm = mmap.mmap(self.fd, BUF_SIZE, mmap.MAP_SHARED, mmap.PROT_READ | mmap.PROT_WRITE, offset=0)

    def stage_partial(self, rm, path):
        data = open(path, "rb").read()
        if len(data) != PARTIAL_SIZE:
            raise HwError(f"{path}: {len(data)} B, expected {PARTIAL_SIZE} B (format_bin_for_icap -bs 0 output)")
        off = PARTIAL_OFF[rm]
        # Reserved region is no-map device memory: a memcpy whose length is not a multiple of 16 can SIGBUS (measured on
        # this board, see lowlightisp_uio_test.py). PARTIAL_SIZE % 16 == 12, so transfer a zero-padded copy; DFXC reads SIZE bytes only.
        pad = (-len(data)) % 16
        self.mm[off:off + len(data) + pad] = data + b"\x00" * pad
        back = bytes(self.mm[off:off + len(data) + pad])[:len(data)]
        if back != data:
            raise HwError(f"RM_{rm} partial read-back mismatch")
        return hashlib.sha256(data).hexdigest()

    def close(self):
        self.mm.close()
        os.close(self.fd)


# ---------------------------------------------------------------- power / hwmon
def hwmon_snapshot(root="/sys/class/hwmon"):
    """Raw readings from every hwmon chip: {chip_name: {attr: int}}. Units are the kernel's (mV, mA, uW...)."""
    out = {}
    if not os.path.isdir(root):
        return out
    for d in sorted(os.listdir(root)):
        try:
            name = open(f"{root}/{d}/name").read().strip()
        except OSError:
            continue
        vals = {}
        for a in sorted(os.listdir(f"{root}/{d}")):
            if a.startswith(("in", "curr", "power", "temp")) and a.endswith("_input"):
                try:
                    vals[a] = int(open(f"{root}/{d}/{a}").read().strip())
                except (OSError, ValueError):
                    pass
        out[f"{d}:{name}"] = vals
    return out


class PowerSampler(threading.Thread):
    """Samples hwmon at a fixed period into memory. Phases (idle/isp/dpu/swap) are marked by the caller."""

    def __init__(self, period_s=0.1, root="/sys/class/hwmon"):
        super().__init__(daemon=True)
        self.period, self.root, self.rows, self.phase = period_s, root, [], "idle"
        self._stop = threading.Event()

    def run(self):
        while not self._stop.is_set():
            self.rows.append({"t": time.time(), "phase": self.phase, "hw": hwmon_snapshot(self.root)})
            self._stop.wait(self.period)

    def finish(self):
        self._stop.set()
        self.join(timeout=2)
        return self.rows
