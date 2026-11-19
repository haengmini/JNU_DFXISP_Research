"""Single-owner controller for NEW guard shell, NOT compatible with legacy 1-bit GPIO.
Backend read/write must surface bus errors, barrier must order posted MMIO writes.
No devmem/Python mmap ordering claim; production backend remains a reviewed driver.
DFXC PG374 Table 9/10: STATUS read/CONTROL write same offset 0, SW_TRIGGER +4.
Hardware trigger pending is NOT exposed/cancelable by SW_TRIGGER.
"""
import os
import time
from enum import Enum, auto

RM=0xA0000000; DFX=0xA2000000; CHECK=0xA3000000; GPIO=0xA3020000
ENABLE=1; PERMIT=2; COMMIT=4; CANCEL=8; FAULT=16; RECOVER=32; VERIFIED=64
class State(Enum):
    HOLD=auto(); READY=auto(); FRAME=auto(); COMPLETE=auto(); SCAN=auto(); SWAP=auto(); FAULT=auto()
class SafetyError(RuntimeError): pass
class Controller:
    def __init__(self, io, lock_path, *, guard_shell_verified=False, poll_limit=1024, timeout_s=None, clock=time.monotonic):
        self.timeout_s=timeout_s; self.clock=clock
        self.io=io; self.state=State.HOLD; self.ctrl=0; self.target=None
        self.limit=poll_limit; self.done_seen=False; self.accepted=False; self.scan_done=False
        # Single-owner lock without fcntl (the board rootfs has no python3 fcntl module): O_EXCL create + PID.
        # A stale file from a dead owner is taken over only if its PID is gone (checked via /proc).
        self.lock_path=lock_path; self.lock=None
        self._acquire_lock()
        # Refuse old shell before writing registers with different semantics.
        if not guard_shell_verified:
            self.close(); raise SafetyError('new guard/idle shell not verified')
        try: self._ctrl(0)
        except Exception:
            self.state=State.FAULT; raise
    def _acquire_lock(self):
        for _ in range(2):
            try:
                fd=os.open(self.lock_path, os.O_CREAT|os.O_EXCL|os.O_WRONLY, 0o600)
                os.write(fd, str(os.getpid()).encode()); self.lock=fd; return
            except FileExistsError:
                try: pid=int(open(self.lock_path).read().strip() or 0)
                except (OSError, ValueError): pid=0
                if pid and os.path.exists(f'/proc/{pid}'):
                    raise SafetyError('another controller owns PL')
                try: os.unlink(self.lock_path)      # owner is gone: take over the stale lock
                except FileNotFoundError: pass
        raise SafetyError('another controller owns PL')
    def close(self):
        if self.lock is not None:
            os.close(self.lock); self.lock=None
            try: os.unlink(self.lock_path)
            except FileNotFoundError: pass
    def _ctrl(self,value):
        self.io.write(GPIO,value); self.io.barrier()
        if self.io.read(GPIO)!=value: raise SafetyError('permit/control readback mismatch')
        self.ctrl=value
    def _full(self,rmid=None):
        s=self.io.read(DFX)
        if s&0x78 or s&0x80: raise SafetyError('DFXC error/shutdown')
        return (s&7)==7 and (rmid is None or ((s>>8)&0xffff)==rmid)
    def _poll(self,predicate,timeout_s=None):
        # Bounded by wall-clock when timeout_s is configured (board use); by iteration count otherwise (host tests).
        tmo = timeout_s if timeout_s is not None else self.timeout_s
        if tmo is None:
            for _ in range(self.limit):
                if predicate(): return
        else:
            end = self.clock() + tmo
            while True:
                if predicate(): return
                if self.clock() >= end: break
        raise SafetyError('bounded timeout')
    def fault(self,reason):
        self.state=State.FAULT
        # Never release ownership on fault. All new operations are blocked.
        errors=[]
        try: self._ctrl(FAULT|CANCEL) # permit and enable both zero
        except Exception as e: errors.append(str(e))
        # Shutdown is NOT abort: it completes at earliest SAFE opportunity.
        # Do not wait for it to pretend that an accepted trigger was canceled.
        try:
            self.io.write(DFX,0); self.io.barrier()
        except Exception as e: errors.append(str(e))
        raise SafetyError(str(reason)+('; containment uncertain: '+repr(errors) if errors else ''))
    def _require(self,*states):
        if self.state not in states: raise SafetyError('operation prohibited in '+self.state.name)
    def recover(self,expected_rm,*,external_recovery_verified=False):
        self._require(State.HOLD,State.FAULT)
        # If trigger edge may have occurred, only external full-shell recovery
        # can discard DFXC hidden pending triggers. Never send restart commands.
        if not external_recovery_verified: raise SafetyError('explicit recovery evidence required')
        try:
            self._ctrl(0)
            if not self._full(expected_rm): raise SafetyError('loaded RM not full')
            if self.io.read(GPIO+8)&0x30: raise SafetyError('guard pending/inflight')
            self.io.write(RM,0); self.io.barrier()
            if self.io.read(RM)&0x81: raise SafetyError('RM auto_restart/start still set')
            self.io.write(CHECK,0); self.io.barrier()
            if self.io.read(CHECK)&0x81: raise SafetyError('checker auto_restart/start still set')
            self._ctrl(RECOVER|VERIFIED); self._ctrl(0); self._ctrl(ENABLE)
            self._poll(lambda: bool(self.io.read(GPIO+8)&4) and not (self.io.read(GPIO+8)&8))
            self.state=State.READY; self.accepted=False; self.done_seen=False
        except Exception as e: self.fault(e)
    def start_frame(self,configure):
        self._require(State.READY,State.COMPLETE)
        try:
            self._ctrl(ENABLE) # permit clear and readback before any RP writes
            if not self._full(): raise SafetyError('DFXC not ready')
            if self.io.read(GPIO+8)&0x38: raise SafetyError('guard fault/pending/inflight')
            self.io.write(RM,0); self.io.barrier()
            s=self.io.read(RM) # clear stale COR done before start
            if s&0x81 or not s&4: raise SafetyError('RM not idle or auto_restart')
            configure(self.io)
            self.done_seen=False; self.io.write(RM,1); self.io.barrier()
            self.state=State.FRAME
        except Exception as e: self.fault(e)
    def complete_frame(self):
        self._require(State.FRAME)
        try:
            def finished():
                if not self._full(): raise SafetyError('DFXC changed during frame')
                s=self.io.read(RM)
                if s&0x80: raise SafetyError('RM auto_restart enabled')
                self.done_seen |= bool(s&2) # done is clear-on-read; retain it
                return self.done_seen and bool(s&4) and not bool(s&1)
            self._poll(finished); self.state=State.COMPLETE
        except Exception as e: self.fault(e)
    def scan(self,configure):
        self._require(State.COMPLETE,State.READY)
        try:
            if self.state==State.COMPLETE:
                if not self.done_seen: raise SafetyError('no frame completion')
            else:
                # READY: no frame has run since the last swap/recover. Require real RM idle evidence instead.
                s=self.io.read(RM)
                if s&0x81 or not s&4: raise SafetyError('RM not idle or auto_restart (pre-scan)')
            self.scan_done=False
            self._ctrl(ENABLE|PERMIT)
            self.io.write(CHECK,0); self.io.barrier()
            if self.io.read(CHECK)&0x81: raise SafetyError('checker auto_restart/start')
            configure(self.io); self.io.write(CHECK,1); self.io.barrier()
            self.state=State.SCAN
        except Exception as e: self.fault(e)
    def swap(self,target_rm):
        self._require(State.SCAN)
        if target_rm not in (0,1): raise SafetyError('invalid RM')
        try:
            if not self.scan_done: self._poll(lambda: bool(self.io.read(CHECK)&2))
            gs=self.io.read(GPIO+8)
            if gs&8 or not gs&0x10 or bool(gs&0x40)!=bool(target_rm):
                raise SafetyError('guard target/pending mismatch')
            self.target=target_rm; self.accepted=True # uncertainty begins before commit write
            self._ctrl(ENABLE|PERMIT|COMMIT); self._ctrl(ENABLE|PERMIT)
            self.state=State.SWAP
            def loaded():
                ok=self._full(target_rm); g=self.io.read(GPIO+8)
                if g&8: raise SafetyError('guard latched fault')
                # Must observe guard consumed request; pending/inflight prevent
                # mistaking pre-trigger FULL for successful completion.
                return ok and not (g&0x30)
            self._poll(loaded)
            self._ctrl(ENABLE); self.done_seen=False; self.state=State.READY
        except Exception as e: self.fault(e)
    def cancel_scan(self):
        self._require(State.SCAN)
        try:
            self.io.write(CHECK,0); self.io.barrier()
            self._ctrl(ENABLE|CANCEL)
            self._poll(lambda: not (self.io.read(GPIO+8)&0x30))
            self._ctrl(ENABLE); self.state=State.COMPLETE
        except Exception as e: self.fault(e)

    def scan_outcome(self):
        """After the checker scan finished: returns (selected_mode, dark_count, pending_target) where
        pending_target is None (hold: hysteresis/dwell kept the current RM) or 0/1 (guard has a request)."""
        self._require(State.SCAN)
        try:
            self._poll(lambda: bool(self.io.read(CHECK)&2))
            self.scan_done=True   # ap_done is clear-on-read: swap() must not wait for it again
            gs=self.io.read(GPIO+8)
            if gs&8: raise SafetyError('guard latched fault')
            sel=self.io.read(CHECK+0x54); dark=self.io.read(CHECK+0x64)
            if gs&0x20: raise SafetyError('guard inflight during scan')
            return sel,dark,((1 if gs&0x40 else 0) if gs&0x10 else None)
        except Exception as e: self.fault(e)
