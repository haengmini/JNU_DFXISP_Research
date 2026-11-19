"""Host-side sequence test of zcu_modes.Board against a toy PL model. Proves call ORDER/state handling only, not hardware."""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(__file__)); sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app"))
import zcu_modes as M
import zcu_runtime as R
from controller import Controller, GPIO, DFX, RM, CHECK, COMMIT, PERMIT, ENABLE, CANCEL

class PL:
    """Toy PL: RM ap_ctrl, checker with COR ap_done, guard status, DFXC status. rm_id flips on COMMIT when a request is pending."""
    def __init__(self, selected=1, dark=900):
        self.rm=0; self.ctrl=0; self.sel=selected; self.dark=dark; self.pending=None; self.chk_done=False
        self.rm_done=False; self.mem={}; self.reads=[]
    def read(self,a):
        if a==GPIO: return self.ctrl
        if a==GPIO+8:
            s=0x04
            if self.pending is not None: s|=0x10|(0x40 if self.pending else 0)
            return s
        if a==DFX: return 0x7|(self.rm<<8)
        if a==RM:
            if self.rm_done: self.rm_done=False; return AP_IDLE|2
            return 4
        if a==CHECK:
            if self.chk_done: self.chk_done=False; return 4|2
            return 4
        if a==CHECK+0x54: return self.sel
        if a==CHECK+0x64: return self.dark
        if a==RM+M.OUT_W: return 1368
        if a==RM+M.OUT_H: return 912
        return self.mem.get(a,0)
    def write(self,a,v):
        self.mem[a]=v
        if a==GPIO:
            self.ctrl=v
            if v&COMMIT and self.pending is not None: self.rm=self.pending; self.pending=None
            if v&CANCEL: self.pending=None
        if a==RM and v==1: self.rm_done=True
        if a==CHECK and v==1:
            self.chk_done=True
            mode=self.mem.get(CHECK+M.C_MODE)
            want = 1 if mode==1 else 0 if mode==0 else self.sel
            self.pending = want if want!=self.rm else None
    def barrier(self): pass
AP_IDLE=4

class FakeBuf:
    def __init__(self): self.mm=bytearray(R.BUF_SIZE)

class T(unittest.TestCase):
    def mk(self, **kw):
        b=M.Board.__new__(M.Board); b.root=""; b.io=PL(**kw); b.buf=FakeBuf()
        self.tmp=tempfile.TemporaryDirectory()
        b.ctrl=Controller(b.io, self.tmp.name+"/l", guard_shell_verified=True, timeout_s=1.0)
        b.ctrl.recover(0, external_recovery_verified=True); return b
    def tearDown(self):
        if hasattr(self, "tmp"): self.tmp.cleanup()
    RAW=bytes(1368*912*2)
    def test_frame_then_forced_lowlight_swap_then_frame(self):
        b=self.mk()
        self.assertEqual(b.current_rm(),0)
        r=b.ensure_rm(1,1368,912,self.RAW); self.assertEqual(r["swap_to"],1); self.assertEqual(b.current_rm(),1)
        rgb,ow,oh,ms=b.isp_frame(self.RAW,1368,912); self.assertEqual((ow,oh,len(rgb)),(1368,912,1368*912*4))
        self.assertIsNone(b.ensure_rm(1,1368,912,self.RAW))
    def test_auto_hold_and_swap_sequence_over_frames(self):
        b=self.mk(selected=1)
        o=b.scan_decide(self.RAW,1368,912,M.MODE_AUTO); self.assertEqual(o["swap_to"],1)
        b.isp_frame(self.RAW,1368,912)
        o=b.scan_decide(self.RAW,1368,912,M.MODE_AUTO); self.assertIsNone(o["swap_to"]); self.assertEqual(b.ctrl.state.name,"COMPLETE")
        b.isp_frame(self.RAW,1368,912)
        b.io.sel=0
        o=b.scan_decide(self.RAW,1368,912,M.MODE_AUTO); self.assertEqual(o["swap_to"],0); self.assertEqual(b.current_rm(),0)
    def test_checker_registers_programmed(self):
        b=self.mk(); b.scan_decide(self.RAW,1368,912,M.MODE_AUTO)
        m=b.io.mem; self.assertEqual((m[CHECK+M.C_W],m[CHECK+M.C_H],m[CHECK+M.C_MODE],m[CHECK+M.C_DARK],m[CHECK+M.C_VERD]),(1368,912,2,256,62))
        self.assertEqual(m[CHECK+M.C_RAW], 0x70000000)
    def test_buffer_layout_no_overlap(self):
        self.assertLess(R.RGB_OFF+1368*912*4, R.PARTIAL_OFF[0]); self.assertLess(R.PARTIAL_OFF[0]+1447292+16, R.PARTIAL_OFF[1])
        self.assertLess(R.PARTIAL_OFF[1]+1447292+16, R.BUF_SIZE)
if __name__=="__main__": unittest.main(verbosity=2)
