"""Create the placed (unrouted) KiCad board from design.py. Run with KiCad's python.
Usage: python gen_pcb.py <outdir> <schematic netlist .net>
"""
import sys, os, uuid
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
import design

OUT = sys.argv[1]
FPDIR = 'C:/Program Files/KiCad/10.0/share/kicad/footprints'
MM = pcbnew.FromMM
NS = uuid.UUID('6f1d2a52-8c1e-4d3a-9a51-0c4d6b1f7e21')

BX0, BY0, BW, BH = 100.0, 100.0, 140.0, 105.0   # board outline (mm)

# hand placement: ref -> (x, y, rot)  (DIP: pin 1 position, columns vertical)
FIXED = {
    # power corner (left)
    'J1': (103.4, 120.0, 270), 'SW1': (112.0, 136.0, 90), 'C1': (108.0, 145.0, 0),
    # ICs row 1
    'U1': (126.0, 108.0, 0), 'U2': (145.0, 108.0, 0), 'U3': (163.0, 108.0, 0),
    'U4': (182.0, 108.0, 0), 'U5': (201.0, 108.0, 0),
    # ICs row 2
    'U6': (122.0, 140.0, 0), 'U7': (142.0, 140.0, 0), 'U8': (162.0, 140.0, 0),
    'U9': (182.0, 138.0, 0), 'U10': (204.0, 140.0, 0), 'U11': (224.0, 140.0, 0),
    # buzzer top-right
    'BZ1': (226.0, 117.0, 0), 'Q1': (222.0, 127.0, 0), 'D7': (213.0, 128.0, 90),
    # front edge: LEDs row
    'D1': (118.0, 172.0, 0), 'D4': (134.0, 172.0, 0), 'D5': (150.0, 172.0, 0),
    'D2': (166.0, 172.0, 0), 'D3': (182.0, 172.0, 0), 'D6': (198.0, 172.0, 0),
    # front edge: controls
    'RV1': (108.0, 192.0, 90), 'SW2': (130.0, 190.0, 0), 'SW3': (152.0, 190.0, 0),
    'SW4': (174.0, 190.0, 0), 'RV2': (205.0, 192.0, 90),
    # lab demo aids: bench 5 V header (left), scope test-point column (right)
    'J2': (104.0, 153.0, 0),
}
for i, (ref, _n, _l) in enumerate(design.TPS):
    FIXED[ref] = (231.0, 164.0 + i * 4.3, 0)
HOLES = {'H1': (105.0, 105.0), 'H2': (235.0, 105.0), 'H3': (235.0, 200.0), 'H4': (105.0, 200.0)}  # M4, 5 mm from edges

# nets come from the schematic's exported netlist, so the board matches it exactly
from sexp import parse, find, first, unq
NETMAP = {}
_root = parse(open(sys.argv[2], encoding='utf-8').read())[0]
for n in find(first(_root, 'nets'), 'net'):
    name = unq(first(n, 'name')[1])
    for nd in find(n, 'node'):
        NETMAP[(unq(first(nd, 'ref')[1]), unq(first(nd, 'pin')[1]))] = name

board = pcbnew.NewBoard(os.path.join(OUT, 'child_safety.kicad_pcb'))
nets = {}
def net(name):
    if name not in nets:
        n = pcbnew.NETINFO_ITEM(board, name); board.Add(n); nets[name] = n
    return nets[name]

def load(fpid):
    lib, name = fpid.split(':')
    f = pcbnew.FootprintLoad(f'{FPDIR}/{lib}.pretty', name)
    f.SetFPID(pcbnew.LIB_ID(lib, name))
    return f

fps = {}
for p in design.PARTS:
    f = load(p['fp'])
    f.SetReference(p['ref']); f.SetValue(p['value'])
    f.Value().SetVisible(False)
    f.SetField('MPN', p.get('mpn', ''))
    f.GetField('MPN').SetVisible(False)
    f.SetField('Note', p.get('note', ''))
    f.GetField('Note').SetVisible(False)
    f.SetPath(pcbnew.KIID_PATH('/' + str(uuid.uuid5(NS, f"{p['ref']}/1"))))
    for pad in f.Pads():
        nm = NETMAP.get((p['ref'], pad.GetNumber()))
        if nm:
            pad.SetNet(net(nm))
        elif pad.GetNumber() not in ('', 'MP'):
            print('pad without net:', p['ref'], pad.GetNumber())
    board.Add(f); fps[p['ref']] = f
for h, (x, y) in HOLES.items():
    f = load(design.FP['HOLE']); f.SetReference(h); f.SetValue('MountingHole')
    f.Reference().SetVisible(False)
    f.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y))); board.Add(f)

# outline
def seg(a, b):
    s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(pcbnew.VECTOR2I(MM(a[0]), MM(a[1]))); s.SetEnd(pcbnew.VECTOR2I(MM(b[0]), MM(b[1])))
    s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.1)); board.Add(s)
c = [(BX0, BY0), (BX0 + BW, BY0), (BX0 + BW, BY0 + BH), (BX0, BY0 + BH)]
for i in range(4):
    seg(c[i], c[(i + 1) % 4])

def place(ref, x, y, rot):
    f = fps[ref]
    f.SetOrientationDegrees(rot)
    f.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))

for ref, (x, y, r) in FIXED.items():
    place(ref, x, y, r)

def box(f, margin=0.6):
    bb = f.GetBoundingBox(False)
    return (pcbnew.ToMM(bb.GetLeft()) - margin, pcbnew.ToMM(bb.GetTop()) - margin,
            pcbnew.ToMM(bb.GetRight()) + margin, pcbnew.ToMM(bb.GetBottom()) + margin)

occupied = [box(fps[r]) for r in FIXED] + [(x - 5, y - 5, x + 5, y + 5) for x, y in HOLES.values()]
def free(b):
    if b[0] < BX0 + 1 or b[1] < BY0 + 1 or b[2] > BX0 + BW - 1 or b[3] > BY0 + BH - 1:
        return False
    return all(b[2] <= o[0] or b[0] >= o[2] or b[3] <= o[1] or b[1] >= o[3] for o in occupied)

def anchor_of(p):
    """IC sharing the most signal nets with this part (decoupling caps: their IC)."""
    if p['note'].startswith('Decoupling'):
        return p['note'].split()[-1]
    sig = {n for n in p['pins'].values() if n and n not in ('+5V', 'GND')}
    best, score = None, 0
    for q in design.PARTS:
        if q['ref'] == p['ref'] or not q['ref'].startswith('U'):
            continue
        s = len(sig & set(q['pins'].values()))
        if s > score:
            best, score = q['ref'], s
    if best is None:  # e.g. LED resistors: follow the LED
        for q in design.PARTS:
            if q['ref'] != p['ref'] and sig & set(q['pins'].values()):
                return q['ref']
    return best

import math
order = [p for p in design.PARTS if p['ref'] not in FIXED]
order.sort(key=lambda p: 0 if p['note'].startswith('Decoupling') else 1)
for p in order:
    a = anchor_of(p)
    af = fps[a]
    ab = box(af, 0)
    cx, cy = (ab[0] + ab[2]) / 2, (ab[1] + ab[3]) / 2
    if p['note'].startswith('Decoupling'):
        cx, cy = ab[2] + 3, ab[1]          # right of the IC top (VCC pin side)
    f = fps[p['ref']]
    done = False
    for r in range(0, 60):
        rad = r * 1.27
        steps = max(1, int(2 * math.pi * rad / 1.27))
        for k in range(steps):
            ang = 2 * math.pi * k / steps
            for rot in (0, 90):
                x = round((cx + rad * math.cos(ang)) / 1.27) * 1.27
                y = round((cy + rad * math.sin(ang)) / 1.27) * 1.27
                place(p['ref'], x, y, rot)
                b = box(f)
                if free(b):
                    occupied.append(b); done = True; break
            if done: break
        if done: break
    if not done:
        print('could not place', p['ref'])

# front-panel silkscreen labels
def text(s, x, y, size=1.2, layer=pcbnew.F_SilkS, mirror=False, rot=0):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s); t.SetLayer(layer)
    t.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size))); t.SetTextThickness(MM(size * 0.15))
    if mirror: t.SetMirrored(True)
    if rot: t.SetTextAngleDegrees(rot)
    board.Add(t)
LBL = {'D1': 'POWER', 'D4': 'CHILD', 'D5': 'DOOR', 'D2': 'WARN 1', 'D3': 'ALARM', 'D6': 'HOT'}
for r, s_ in LBL.items():
    x, y, _ = FIXED[r]; text(s_, x + 1.27, y + 4.3)
for r, s_ in {'SW2': 'DOOR', 'SW3': 'RESET', 'SW4': 'ADC START'}.items():
    x, y, _ = FIXED[r]; text(s_, x + 3.25, y + 7.6)
for r, s_ in {'RV1': 'WEIGHT', 'RV2': 'TEMP'}.items():
    x, y, _ = FIXED[r]; text(s_, x + 2.5, y + 4.2)
text('USB-C 5V', 106.0, 127.6, 1.0)
# bench supply header + scope test points
text('+', 106.3, 153.0, 1.0); text('-', 106.3, 155.54, 1.0)
text('BENCH 5V', 101.6, 154.3, 0.9, rot=90)
def ltext(s_, x, y, size=1.0):
    t = pcbnew.PCB_TEXT(board); t.SetText(s_); t.SetLayer(pcbnew.F_SilkS)
    t.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size))); t.SetTextThickness(MM(size * 0.15))
    t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_RIGHT); board.Add(t)
for ref, _n, lbl in design.TPS:
    x, y, _ = FIXED[ref]; ltext(lbl, x - 2.2, y)
    fps[ref].Reference().SetVisible(False)
text('SCOPE', 229.5, 160.6, 1.0)
text('ON/OFF', 105.6, 134.0, 1.2, rot=90)
text('CHILD-IN-CAR SAFETY SYSTEM  -  Braude Electrical Lab 2  -  Rev 1.0', 170.0, 199.0, 1.6, pcbnew.B_SilkS, True)
text('Alarm: weight + driver left + 31 C (ADC code >= 16)', 170.0, 202.2, 1.2, pcbnew.B_SilkS, True)
text('Designed and built by Yair & Ido', 170.0, 183.0, 1.4, pcbnew.B_SilkS, True)
# chip type printed beside each IC (visible with the chip fitted): first free spot among candidates
def tbox(t, m=0.3):
    bb = t.GetBoundingBox()
    return (pcbnew.ToMM(bb.GetLeft()) - m, pcbnew.ToMM(bb.GetTop()) - m, pcbnew.ToMM(bb.GetRight()) + m, pcbnew.ToMM(bb.GetBottom()) + m)
obst = []
for f in fps.values():
    obst.append(box(f, 0.2))
    if f.Reference().IsVisible(): obst.append(tbox(f.Reference(), 0.2))
for d in board.GetDrawings():
    if isinstance(d, pcbnew.PCB_TEXT) and d.GetLayer() == pcbnew.F_SilkS: obst.append(tbox(d, 0.2))
obst += [(x - 4.5, y - 4.5, x + 4.5, y + 4.5) for x, y in HOLES.values()]
def clear(b):
    if b[0] < BX0 + 0.8 or b[1] < BY0 + 0.8 or b[2] > BX0 + BW - 0.8 or b[3] > BY0 + BH - 0.8: return False
    return all(b[2] <= o[0] or b[0] >= o[2] or b[3] <= o[1] or b[1] >= o[3] for o in obst)
for p in design.PARTS:
    if not p['ref'].startswith('U'): continue
    f = fps[p['ref']]; x0, y0, x1, y1 = box(f, 0)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    cands = []
    for d in (0, 0.6, 1.2, 1.8, 2.4):
        for sh in (0, -3, 3, -6, 6):
            cands += [(cx + sh, y1 + 1.0 + d, 0), (x0 - 1.0 - d, cy + sh, 90), (x1 + 1.0 + d, cy + sh, 90)]
    # fallback: nearest free spot on a 0.5 mm grid around the chip
    grid = []
    for gx in range(int((x0 - 8) * 2), int((x1 + 8) * 2)):
        for gy in range(int((y0 - 6) * 2), int((y1 + 8) * 2)):
            x, y = gx / 2, gy / 2
            dx = max(x0 - x, 0, x - x1); dy = max(y0 - y, 0, y - y1)
            if dx or dy:
                grid += [(dx + dy, x, y, 0), (dx + dy + 0.5, x, y, 90)]
    cands += [(x, y, r) for _, x, y, r in sorted(grid)]
    placed = False
    for size in (1.0, 0.85):
        for x, y, r in (cands if size == 1.0 else cands[:200] + cands[200:]):
            t = pcbnew.PCB_TEXT(board); t.SetText(p['value']); t.SetLayer(pcbnew.F_SilkS)
            t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size))); t.SetTextThickness(MM(size * 0.15))
            if r: t.SetTextAngleDegrees(r)
            t.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
            b = tbox(t, 0.15)
            mx, my = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
            def dist(q):
                return max(q[0] - mx, 0, mx - q[2]) + max(q[1] - my, 0, my - q[3])
            own = dist(box(f, 0))
            if any(dist(box(fps[o], 0)) < own + 1.0 for o in fps if o.startswith('U') and o != p['ref']):
                continue   # would read as belonging to a neighbouring chip
            if clear(b):
                board.Add(t); obst.append(b); placed = True; break
        if placed: break
    print('chip label', p['ref'], p['value'], 'placed' if placed else 'NO ROOM')

# design rules suited to JLCPCB 2-layer
ds = board.GetDesignSettings()
ds.m_TrackMinWidth = MM(0.2)
ds.m_MinClearance = MM(0.2)
ds.m_ViasMinSize = MM(0.6)
ds.m_MinThroughDrill = MM(0.3)
ds.m_HoleClearance = MM(0.25)
ds.m_CopperEdgeClearance = MM(0.5)

board.Save(os.path.join(OUT, 'child_safety.kicad_pcb'))
print('saved', len(fps), 'footprints,', len(nets), 'nets')
