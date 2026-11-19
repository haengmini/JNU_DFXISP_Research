import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app"))
import unittest, tempfile, pathlib
from controller import *
import controller as C
class MMIO:
    def __init__(self):
        self.reg={GPIO:0,GPIO+8:4,DFX:7,RM:4,CHECK:4}; self.log=[]; self.bad=False; self.reads={}
    def read(self,a):
        self.log.append(('r',a)); q=self.reads.get(a,[])
        if q: return q.pop(0)
        if self.bad and a==GPIO: return 2
        return self.reg.get(a,0)
    def write(self,a,v):
        self.log.append(('w',a,v))
        if a==DFX: return # CONTROL not STATUS storage
        self.reg[a]=v
        if a in (RM,CHECK): self.reg[a]=4 if v==0 else 0
        if a==GPIO and v&COMMIT: self.reg[GPIO+8]=4 # model consumed+completed; not IP simulation
        if a==GPIO and v&CANCEL: self.reg[GPIO+8]=4
    def barrier(self): self.log.append(('barrier',))
class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.p=str(pathlib.Path(self.tmp.name)/'pl.lock'); self.io=MMIO()
        self.c=Controller(self.io,self.p,guard_shell_verified=True,poll_limit=4)
        self.c.recover(0,external_recovery_verified=True)
    def tearDown(self): self.c.close(); self.tmp.cleanup()
    def frame(self):
        self.c.start_frame(lambda io: io.write(RM+0x10,123))
        self.io.reads[RM]=[0,2,4]; self.c.complete_frame()
    def test_single_owner(self):
        with self.assertRaises(SafetyError): Controller(MMIO(),self.p,guard_shell_verified=True)
    def test_legacy_shell_rejected(self):
        with self.assertRaises(SafetyError): Controller(MMIO(),self.p+'2')
    def test_start_order(self):
        self.io.log=[]; self.c.start_frame(lambda io:io.write(RM+0x10,123))
        self.assertEqual(self.io.log[:3],[('w',GPIO,ENABLE),('barrier',),('r',GPIO)])
        self.assertLess(self.io.log.index(('r',GPIO)),self.io.log.index(('w',RM,1)))
        self.assertFalse(any(x==('w',RM,0x81) for x in self.io.log))
    def test_no_scan_during_frame(self):
        self.c.start_frame(lambda io:None)
        with self.assertRaises(SafetyError): self.c.scan(lambda io:None)
    def test_cor_done_retained_until_idle(self):
        self.frame(); self.assertTrue(self.c.done_seen); self.assertEqual(self.c.state,State.COMPLETE)
    def test_idle_without_done_faults(self):
        self.c.start_frame(lambda io:None); self.io.reg[RM]=4
        with self.assertRaises(SafetyError):self.c.complete_frame()
        self.assertEqual(self.c.state,State.FAULT)
        self.assertEqual(self.io.reg[GPIO]&3,0)
    def test_permit_readback_faults_before_start(self):
        self.io.bad=True; self.io.log=[]
        with self.assertRaises(SafetyError):self.c.start_frame(lambda io:None)
        self.assertNotIn(('w',RM,1),self.io.log); self.assertEqual(self.c.state,State.FAULT)
    def test_fault_latched_blocks_restart(self):
        with self.assertRaises(SafetyError):self.c.fault('ICAP error')
        for fn in [lambda:self.c.start_frame(lambda io:None),lambda:self.c.scan(lambda io:None),lambda:self.c.recover(0)]:
            with self.assertRaises(SafetyError):fn()
        self.assertFalse(any(x[0]=='w' and x[1]==DFX and x[2] in (1,2) for x in self.io.log))
    def test_auto_restart_fault(self):
        self.c.start_frame(lambda io:None); self.io.reg[RM]=0x84
        with self.assertRaises(SafetyError):self.c.complete_frame()
    def test_scan_and_swap_success(self):
        self.frame(); self.c.scan(lambda io:None)
        self.io.reg[CHECK]=2; self.io.reg[GPIO+8]=0x54; self.io.reg[DFX]=0x107
        self.c.swap(1); self.assertEqual(self.c.state,State.READY); self.assertEqual(self.io.reg[GPIO]&PERMIT,0)
    def test_wrong_target_fault(self):
        self.frame(); self.c.scan(lambda io:None); self.io.reg[CHECK]=2; self.io.reg[GPIO+8]=0x14
        with self.assertRaises(SafetyError):self.c.swap(1)
        self.assertEqual(self.c.state,State.FAULT)
    def test_dfx_error_fault(self):
        self.frame(); self.c.scan(lambda io:None); self.io.reg[CHECK]=2; self.io.reg[GPIO+8]=0x54; self.io.reg[DFX]=0x88
        with self.assertRaises(SafetyError):self.c.swap(1)
        self.assertEqual(self.c.state,State.FAULT); self.assertTrue(self.c.accepted)
    def test_mmio_bus_exception(self):
        def fail(a):raise OSError('SLVERR')
        self.io.read=fail
        with self.assertRaises(SafetyError):self.c.start_frame(lambda io:None)
        self.assertEqual(self.c.state,State.FAULT)
    def test_cancel_no_dfx_restart(self):
        self.frame(); self.c.scan(lambda io:None); self.c.cancel_scan()
        self.assertEqual(self.c.state,State.COMPLETE); self.assertEqual(self.io.reg[GPIO],ENABLE)
    def test_shutdown_is_not_abort(self):
        with self.assertRaises(SafetyError):self.c.fault('accepted trigger unknown')
        self.assertIn(('w',DFX,0),self.io.log)
        self.assertFalse(any(x[0]=='w' and x[1]==DFX+4 for x in self.io.log))


class MoreTests(Tests):
    def test_prescan_from_ready(self):
        self.assertEqual(self.c.state,State.READY)
        self.c.scan(lambda io:None); self.assertEqual(self.c.state,State.SCAN)
    def test_prescan_rejects_busy_rm(self):
        self.io.reg[RM]=1
        with self.assertRaises(SafetyError): self.c.scan(lambda io:None)
        self.assertEqual(self.c.state,State.FAULT)
    def test_scan_outcome_hold_and_pending(self):
        self.c.scan(lambda io:None); self.io.reg[CHECK]=2; self.io.reg[CHECK+0x54]=1; self.io.reg[CHECK+0x64]=777
        self.io.reg[GPIO+8]=0x04
        self.assertEqual(self.c.scan_outcome(),(1,777,None))
        self.io.reg[GPIO+8]=0x54
        self.assertEqual(self.c.scan_outcome(),(1,777,1))
        self.io.reg[GPIO+8]=0x14
        self.assertEqual(self.c.scan_outcome(),(1,777,0))
    def test_scan_outcome_fault_latched(self):
        self.c.scan(lambda io:None); self.io.reg[CHECK]=2; self.io.reg[GPIO+8]=0x0c
        with self.assertRaises(SafetyError): self.c.scan_outcome()
        self.assertEqual(self.c.state,State.FAULT)
    def test_wallclock_timeout(self):
        t=[0.0]
        def clk(): t[0]+=0.5; return t[0]
        c2=Controller(MMIO(),self.p+'x',guard_shell_verified=True,timeout_s=2.0,clock=clk)
        with self.assertRaises(SafetyError): c2._poll(lambda: False)
        c2.close()
    def test_prescan_then_hold_then_frame(self):
        self.c.scan(lambda io:None); self.io.reg[CHECK]=2; self.io.reg[GPIO+8]=0x04
        self.c.scan_outcome(); self.c.cancel_scan(); self.assertEqual(self.c.state,State.COMPLETE)
        self.c.start_frame(lambda io:None); self.assertEqual(self.c.state,State.FRAME)
class CorTests(MoreTests):
    # ap_done on the checker is clear-on-read (header: bit1 Read/COR); a mock that always returns it hides a double-poll hang.
    def test_swap_after_scan_outcome_does_not_repoll_cor_done(self):
        self.c.scan(lambda io:None)
        q=[2]
        orig=self.io.read
        def rd(a):
            if a==CHECK:
                return q.pop(0) if q else 4
            return orig(a)
        self.io.read=rd; self.io.reg[CHECK+0x54]=1; self.io.reg[GPIO+8]=0x54; self.io.reg[DFX]=0x107
        self.assertEqual(self.c.scan_outcome()[2],1)
        self.c.swap(1); self.assertEqual(self.c.state,State.READY)
if __name__=='__main__':unittest.main(verbosity=2)
