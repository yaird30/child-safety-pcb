"""Minimal ctypes driver for KiCad's ngspice.dll (shared ngspice)."""
import ctypes, os, sys

BIN = r"C:\Program Files\KiCad\10.0\bin"
CM = r"C:\Program Files\KiCad\10.0\lib\ngspice"
os.add_dll_directory(BIN)
os.environ["PATH"] = BIN + os.pathsep + os.environ["PATH"]
lib = ctypes.CDLL(os.path.join(BIN, "ngspice.dll"))

OUT = []
SendChar = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_void_p)
SendStat = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_void_p)
ControlledExit = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_int, ctypes.c_bool, ctypes.c_bool, ctypes.c_int, ctypes.c_void_p)
SendData = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_void_p)
SendInitData = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p)
BGRunning = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_bool, ctypes.c_int, ctypes.c_void_p)

@SendChar
def _sc(s, i, p):
    OUT.append(s.decode(errors="replace")); return 0
@SendStat
def _ss(s, i, p): return 0
@ControlledExit
def _ce(a, b, c, d, p): return 0
@SendData
def _sd(a, b, c, p): return 0
@SendInitData
def _si(a, b, p): return 0
@BGRunning
def _bg(a, b, p): return 0

lib.ngSpice_Init(_sc, _ss, _ce, _sd, _si, _bg, None)
lib.ngSpice_Command.argtypes = [ctypes.c_char_p]

def cmd(c):
    lib.ngSpice_Command(c.encode())

for m in ("analog.cm", "digital.cm", "xtradev.cm", "xtraevt.cm"):
    buf = ctypes.create_unicode_buffer(512)
    ctypes.windll.kernel32.GetShortPathNameW(os.path.join(CM, m), buf, 512)
    cmd("codemodel " + buf.value.replace("\\", "/"))

def run_netlist(text):
    """Load circuit text (lines) via ngSpice_Circ and run."""
    lines = text.strip().splitlines()
    arr = (ctypes.c_char_p * (len(lines) + 1))()
    for i, l in enumerate(lines):
        arr[i] = l.encode()
    arr[len(lines)] = None
    lib.ngSpice_Circ(arr)
    cmd("run")

def vec(name):
    class VI(ctypes.Structure):
        _fields_ = [("v_name", ctypes.c_char_p), ("v_type", ctypes.c_int), ("v_flags", ctypes.c_short),
                    ("v_realdata", ctypes.POINTER(ctypes.c_double)), ("v_compdata", ctypes.c_void_p),
                    ("v_length", ctypes.c_int)]
    lib.ngGet_Vec_Info.restype = ctypes.POINTER(VI)
    lib.ngGet_Vec_Info.argtypes = [ctypes.c_char_p]
    p = lib.ngGet_Vec_Info(name.encode())
    if not p: return None
    v = p.contents
    return [v.v_realdata[i] for i in range(v.v_length)]

if __name__ == "__main__":
    run_netlist("""test
V1 a 0 PULSE(0 5 0 1u 1u 1m 2m)
abr [a] [d] adc1
.model adc1 adc_bridge(in_low=1 in_high=2)
ainv d dn inv1
.model inv1 d_inverter
abr2 [dn] [y] dac1
.model dac1 dac_bridge(out_low=0 out_high=5)
R1 y 0 1k
.tran 10u 4m
.end""")
    t = vec("time"); y = vec("y")
    print("".join(OUT)[-1500:])
    print(len(t) if t else None, y[:3] if y else None, max(y) if y else None)
