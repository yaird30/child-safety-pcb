"""Documentation schematic: same parts/nets as design.py, laid out in titled functional blocks.
Wires inside a block, one net label per net per block (labels connect blocks).
Usage: python gen_doc.py <outdir>
"""
import sys, os, math
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
src = open(os.path.join(HERE, 'gen_sch.py'), encoding='utf-8').read()
exec(src.split('# ---------------- layout')[0])          # symbols, helpers
emit = src.split('# ---------------- emit')[1]
exec(emit[emit.index('def inst'):emit.index('missing = []')])  # inst(), label(), wire()

OUT = sys.argv[1]
PARTS = {p['ref']: p for p in design.PARTS}

# ---------------- blocks: (title, column, row, notes) ----------------
BW, BH = 200.66, 175.26
COLX = [15.24, 220.98, 426.72, 632.46]
ROWY = [15.24, 195.58, 375.92]
BLOCKS = {
    'PWR':  ('1. POWER INPUT, ON/OFF, POWER LED', 0, 0,
             ['USB-C: R18/R19 5.1k on CC1/CC2 ask the charger for 5 V (plug works both ways).',
              'J2 = lab bench 5 V (check polarity!). Use USB-C OR J2, never both.',
              'SW1 = DPDT, both poles in parallel (2 x 0.3 A). D1 lit only when ON: I = (5-2)/1k = 3 mA.']),
    'WGT':  ('2. SEAT WEIGHT SENSOR (LM339 comparator)', 1, 0,
             ['RV1 simulates the weight sensor. WREF = 5 V x 1k/(1k+1k) = 2.5 V.',
              'WEIGHT = 1 when WEIGHT_IN > 2.5 V. Open-collector output: R4 pulls it up.',
              'Unused comparators: inputs to GND, outputs open.']),
    'DOOR': ('3. DRIVER DOOR ONE-SHOT (NE555 monostable)', 2, 0,
             ['Press DOOR -> TRIG low -> DOOR_PULSE high for T = 1.1 x R6 x C2 = 1.1 x 1M x 10u = 11 s.',
              'C3 10n on CONT filters noise. R7 keeps the output defined.']),
    'CNT':  ('4. RESET + DOOR EVENT COUNTER (74HCT74)', 3, 0,
             ['Power-on reset: R8 x C4 = 10 ms low on RST_N. SW3 = manual RESET.',
              '1st DOOR_PULSE: DOOR1 = 1 (driver got in). 2nd: DOOR2 = 1 (driver got out).']),
    'AND':  ('5. DECISION LOGIC (74HCT08 AND, 74HCT04)', 0, 1,
             ['N_WD = WEIGHT & DOOR2       N_FW = DOOR_PULSE & N_WD -> inverted -> FIRST_WARN_N',
              'ALARM = WEIGHT & LATCH     BUZ_G = ALARM & HIGH_TEMP']),
    'W1':   ('6. FIRST WARNING (NE555 one-shot, yellow LED)', 1, 1,
             ['T = 1.1 x 510k x 10u = 5.6 s, but OUT stays high while TRIG is held low by the 11 s door pulse.',
              'D2 current = (3.3 V - 2.1 V)/220 = 5 mA.']),
    'W2':   ('7. SECOND WARNING: LATCH + BLINKER', 2, 1,
             ['End of WARN1 (falling) -> CLK2 rising -> LATCH = 1 until RESET.',
              'U8 astable runs only while ALARM = 1: tH = 0.693(10k+68k)10u = 0.54 s, tL = 0.693x68kx10u = 0.47 s (~1 Hz).']),
    'TMP':  ('8. TEMPERATURE: ADC0804 + 2 x 74HCT85 (alarm >= 31 C)', 3, 1,
             ['RV2 = sensor, 10 mV/C. ADC: Vref = 5 V, 1 LSB = 19.5 mV, clock 1/(1.1 x 10k x 150p) = 600 kHz.',
              'Free-running: INTR tied to WR; SW4 gives the first start pulse.',
              'Compare A > 0000 1111: HIGH_TEMP = 1 for code >= 16 = 0.3125 V = 31 C.']),
    'LED':  ('9. SCENARIO LEDs (driven by 74HCT04 sinks)', 0, 2,
             ['LED on when the input signal is 1 (inverter output 0 sinks the current).',
              'I = (5 - Vf - 0.2)/680 = 2-4 mA.']),
    'BUZ':  ('10. BUZZER DRIVER', 1, 2,
             ['BUZ_G = 1 -> Q1 2N7000 on -> buzzer sounds (~30 mA).',
              'D7 1N4148 clamps the turn-off spike of the buzzer coil.']),
    'SUP':  ('11. IC POWER, DECOUPLING, TEST POINTS', 2, 2,
             ['100 nF next to every IC (C10 = U1 ... C20 = U11). C1 100u bulk.',
              'TP1-TP5 scope points, TP6/TP7 ground clips.']),
}

# ---------------- placement: ref, unit -> (block, x, y, rot) in block-local mm ----------------
PL = {
    # power
    ('J1', 1): ('PWR', 25.4, 63.5, 0), ('R18', 1): ('PWR', 55.88, 88.9, 0), ('R19', 1): ('PWR', 68.58, 88.9, 0),
    ('J2', 1): ('PWR', 60.96, 40.64, 180), ('SW1', 1): ('PWR', 96.52, 55.88, 0), ('SW1', 2): ('PWR', 96.52, 76.2, 0),
    ('C1', 1): ('PWR', 127.0, 76.2, 0), ('R1', 1): ('PWR', 152.4, 68.58, 0), ('D1', 1): ('PWR', 152.4, 91.44, 90),
    # weight
    ('RV1', 1): ('WGT', 27.94, 71.12, 0), ('R2', 1): ('WGT', 63.5, 60.96, 0), ('R3', 1): ('WGT', 63.5, 86.36, 0),
    ('U1', 1): ('WGT', 101.6, 71.12, 0), ('R4', 1): ('WGT', 127.0, 58.42, 0),
    ('U1', 2): ('WGT', 60.96, 129.54, 0), ('U1', 3): ('WGT', 101.6, 129.54, 0), ('U1', 4): ('WGT', 142.24, 129.54, 0),
    # door
    ('R5', 1): ('DOOR', 35.56, 58.42, 0), ('SW2', 1): ('DOOR', 35.56, 93.98, 270),
    ('R6', 1): ('DOOR', 71.12, 50.8, 0), ('C2', 1): ('DOOR', 71.12, 101.6, 0),
    ('U2', 1): ('DOOR', 106.68, 76.2, 0), ('C3', 1): ('DOOR', 129.54, 50.8, 0), ('R7', 1): ('DOOR', 147.32, 91.44, 0),
    # reset + counter
    ('R8', 1): ('CNT', 30.48, 55.88, 0), ('C4', 1): ('CNT', 30.48, 93.98, 0), ('SW3', 1): ('CNT', 50.8, 93.98, 270),
    ('U3', 1): ('CNT', 101.6, 63.5, 0), ('U3', 2): ('CNT', 152.4, 63.5, 0),
    # and / logic
    ('U4', 1): ('AND', 40.64, 50.8, 0), ('U4', 2): ('AND', 88.9, 55.88, 0), ('U5', 1): ('AND', 134.62, 58.42, 0),
    ('U4', 3): ('AND', 40.64, 114.3, 0), ('U4', 4): ('AND', 88.9, 119.38, 0),
    # first warning
    ('R9', 1): ('W1', 45.72, 50.8, 0), ('C5', 1): ('W1', 45.72, 106.68, 0), ('U6', 1): ('W1', 83.82, 78.74, 0),
    ('C6', 1): ('W1', 106.68, 50.8, 0), ('R10', 1): ('W1', 127.0, 78.74, 90), ('D2', 1): ('W1', 152.4, 96.52, 90),
    # second warning
    ('U5', 2): ('W2', 22.86, 58.42, 0), ('U7', 1): ('W2', 58.42, 60.96, 0), ('U7', 2): ('W2', 45.72, 132.08, 0),
    ('R11', 1): ('W2', 106.68, 45.72, 0), ('R12', 1): ('W2', 106.68, 71.12, 0), ('C7', 1): ('W2', 106.68, 104.14, 0),
    ('U8', 1): ('W2', 139.7, 78.74, 0), ('C8', 1): ('W2', 162.56, 50.8, 0),
    ('R13', 1): ('W2', 172.72, 78.74, 90), ('D3', 1): ('W2', 187.96, 96.52, 90),
    # temperature
    ('RV2', 1): ('TMP', 17.78, 60.96, 0), ('U9', 1): ('TMP', 60.96, 81.28, 0),
    ('R14', 1): ('TMP', 20.32, 104.14, 0), ('C9', 1): ('TMP', 33.02, 116.84, 0), ('SW4', 1): ('TMP', 30.48, 137.16, 270),
    ('U10', 1): ('TMP', 121.92, 63.5, 0), ('U11', 1): ('TMP', 167.64, 109.22, 0),
    # scenario leds
    ('U5', 3): ('LED', 40.64, 58.42, 0), ('R15', 1): ('LED', 88.9, 33.02, 0), ('D4', 1): ('LED', 88.9, 50.8, 90),
    ('U5', 4): ('LED', 40.64, 104.14, 0), ('R16', 1): ('LED', 129.54, 78.74, 0), ('D5', 1): ('LED', 129.54, 96.52, 90),
    ('U5', 5): ('LED', 40.64, 149.86, 0), ('R17', 1): ('LED', 170.18, 124.46, 0), ('D6', 1): ('LED', 170.18, 142.24, 90),
    # buzzer
    ('BZ1', 1): ('BUZ', 101.6, 66.04, 0), ('D7', 1): ('BUZ', 127.0, 68.58, 270), ('Q1', 1): ('BUZ', 96.52, 96.52, 0),
    # supply / decoupling / test points
    ('U1', 5): ('SUP', 17.78, 48.26, 0), ('U3', 3): ('SUP', 38.1, 48.26, 0), ('U4', 5): ('SUP', 58.42, 48.26, 0),
    ('U5', 7): ('SUP', 78.74, 48.26, 0), ('U7', 3): ('SUP', 99.06, 48.26, 0), ('U5', 6): ('SUP', 139.7, 48.26, 0),
}
for i in range(11):
    PL[(f'C{10 + i}', 1)] = ('SUP', 17.78 + i * 15.24, 91.44, 0)
DECO_TXT = [(f'for U{1 + i}', 17.78 + i * 15.24 - 3.81, 101.6) for i in range(11)]
for i in range(7):
    PL[(f'TP{1 + i}', 1)] = ('SUP', 17.78 + i * 20.32, 134.62, 0)

FORCE_LABEL = {f'DB{i}' for i in range(8)}

# ---------------- geometry ----------------
def rot(vx, vy, r):  # Y-down vector, r = KiCad rotation (CCW on screen)
    c, s = round(math.cos(math.radians(r))), round(math.sin(math.radians(r)))
    return vx * c + vy * s, -vx * s + vy * c

R2 = lambda v: round(v, 3)
items = []   # (part, unit, pins, X, Y, rot, block)
for p in design.PARTS:
    sym = libsyms[p['sym']]
    for u in units_of(sym):
        key = (p['ref'], u)
        assert key in PL, f'no placement for {key}'
        b, lx, ly, r = PL[key]
        _, cx, ry, _ = BLOCKS[b]
        items.append((p, u, unit_pins(sym, u), R2(COLX[cx] + lx), R2(ROWY[ry] + ly), r, b))

pins_all = []   # dict per pin
bodies = []
for p, u, pl, X, Y, r, b in items:
    pts = []
    for (uu, st, num, nm, typ, px, py, pa) in pl:
        vx, vy = rot(px, -py, r)
        ex, ey = R2(X + vx), R2(Y + vy)
        oa = (pa + 180) % 360
        dx, dy = rot(round(math.cos(math.radians(oa))), -round(math.sin(math.radians(oa))), r)
        net = p['pins'].get(num, 'MISSING')
        pins_all.append(dict(ref=p['ref'], num=num, net=net, block=b, end=(ex, ey), dir=(dx, dy),
                             stub=(R2(ex + dx * 2.54), R2(ey + dy * 2.54))))
        pts.append((ex, ey))
    xs = [q[0] for q in pts]; ys = [q[1] for q in pts]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    if x1 - x0 < 1: x0 -= 1.5; x1 += 1.5
    if y1 - y0 < 1: y0 -= 1.5; y1 += 1.5
    bodies.append((x0 + 0.3, y0 + 0.3, x1 - 0.3, y1 - 0.3))

# connection points and segments already present (pin ends, stubs)
POINTS = []   # (pt, net)
SEGS = []     # (a, b, net)
for q in pins_all:
    if q['net'] is None:
        continue
    POINTS.append((q['end'], q['net'])); POINTS.append((q['stub'], q['net']))
    SEGS.append((q['end'], q['stub'], q['net']))

def on_seg(p, a, b):
    (x, y), (ax, ay), (bx, by) = p, a, b
    if abs(ax - bx) < 1e-6:
        return abs(x - ax) < 1e-6 and min(ay, by) - 1e-6 <= y <= max(ay, by) + 1e-6
    if abs(ay - by) < 1e-6:
        return abs(y - ay) < 1e-6 and min(ax, bx) - 1e-6 <= x <= max(ax, bx) + 1e-6
    return False

def overlap(a, b, c, d):
    if abs(a[1] - b[1]) < 1e-6 and abs(c[1] - d[1]) < 1e-6 and abs(a[1] - c[1]) < 1e-6:
        return min(max(a[0], b[0]), max(c[0], d[0])) - max(min(a[0], b[0]), min(c[0], d[0])) > 1e-6
    if abs(a[0] - b[0]) < 1e-6 and abs(c[0] - d[0]) < 1e-6 and abs(a[0] - c[0]) < 1e-6:
        return min(max(a[1], b[1]), max(c[1], d[1])) - max(min(a[1], b[1]), min(c[1], d[1])) > 1e-6
    return False

def hits_body(a, b):
    for (x0, y0, x1, y1) in bodies:
        if abs(a[1] - b[1]) < 1e-6:   # horizontal
            if y0 < a[1] < y1 and min(a[0], b[0]) < x1 and max(a[0], b[0]) > x0:
                return True
        else:
            if x0 < a[0] < x1 and min(a[1], b[1]) < y1 and max(a[1], b[1]) > y0:
                return True
    return False

def seg_ok(a, b, net, segs):
    if a == b:
        return True
    for p, n in POINTS:
        if n != net and on_seg(p, a, b):
            return False
    for c, d, n in segs:
        if n == net:
            continue
        if on_seg(a, c, d) or on_seg(b, c, d) or overlap(a, b, c, d):
            return False
    return not hits_body(a, b)

def route(a, b, net, segs):
    opts = [[a, b]] if (a[0] == b[0] or a[1] == b[1]) else [[a, (b[0], a[1]), b], [a, (a[0], b[1]), b]]
    for path in opts:
        new = list(zip(path, path[1:]))
        if all(seg_ok(s, e, net, segs) for s, e in new):
            return [(s, e, net) for s, e in new if s != e]
    return None

# group pins by (net, block)
groups = {}
for q in pins_all:
    if q['net'] in (None, '+5V', 'GND', 'MISSING'):
        continue
    groups.setdefault((q['net'], q['block']), []).append(q)

WIRES = []
labelled = []   # stub points that get a label
for (net, blk), qs in sorted(groups.items(), key=lambda kv: (len(kv[1]), kv[0])):
    uniq = {}
    for q in qs:
        uniq.setdefault(q['stub'], q)
    qs2 = sorted(uniq.values(), key=lambda q: (q['stub'][0], q['stub'][1]))
    if len(qs2) >= 2 and net not in FORCE_LABEL:
        trial = []
        done = [qs2[0]['stub']]
        ok = True
        for q in qs2[1:]:
            best = None
            for d in sorted(done, key=lambda d: abs(d[0] - q['stub'][0]) + abs(d[1] - q['stub'][1])):
                r = route(d, q['stub'], net, SEGS + WIRES + trial)
                if r is not None:
                    best = r; break
            if best is None:
                ok = False; break
            trial += best; done.append(q['stub'])
            for s, e, n in best:
                POINTS.append((s, n)); POINTS.append((e, n))
        if ok:
            WIRES.extend(trial)
            labelled.append((qs2[0], net))
            continue
        # undo the points of the failed trial
        POINTS[:] = [(p, n) for p, n in POINTS if not (n == net and any(p in (s, e) for s, e, _ in trial))]
        for q in qs:
            POINTS.append((q['end'], net)); POINTS.append((q['stub'], net))
    for q in qs2:
        labelled.append((q, net))

# junctions: points where >= 3 wire ends meet, or a wire end lands inside another same-net wire
ends = {}
for s, e, n in SEGS + WIRES:
    for p in (s, e):
        ends.setdefault((p, n), 0)
        ends[(p, n)] += 1
JUNC = set()
for (p, n), k in ends.items():
    if k >= 3:
        JUNC.add(p)
    else:
        for s, e, n2 in SEGS + WIRES:
            if n2 == n and p not in (s, e) and on_seg(p, s, e):
                JUNC.add(p); break

# ---------------- emit ----------------
o = []
o.append(f'(kicad_sch (version 20250114) (generator "eeschema") (generator_version "9.0") (uuid "{ROOT}") (paper "A1")')
o.append('(title_block (title "Child-left-in-car safety system - documentation schematic") (date "2026-12-09") (rev "1.0") '
         '(company "Braude - Electrical Lab 2") (comment 1 "Same parts and nets as child_safety.kicad_sch (netlist-verified), drawn by functional block") '
         '(comment 2 "Logic: 74HCT. Alarm threshold: ADC code >= 16 = 0.3125 V = 31 C"))')
o.append('(lib_symbols')
for lid, s in libsyms.items():
    s2 = copy.deepcopy(s); s2[1] = f'"{lid}"'
    o.append(ser(s2, 2))
o.append(')')

def text(t, X, Y, size=1.8, bold=False):
    t = t.replace('"', "'")
    b = ' (bold yes)' if bold else ''
    return (f'(text "{t}" (exclude_from_sim no) (at {X} {Y} 0) (effects (font (size {size} {size}){b}) (justify left bottom)) '
            f'(uuid "{U()}"))')

for key, (title, cx, ry, notes) in BLOCKS.items():
    x0, y0 = COLX[cx], ROWY[ry]
    o.append(f'(rectangle (start {x0} {y0}) (end {R2(x0 + BW - 5.08)} {R2(y0 + BH - 5.08)}) (stroke (width 0.35) (type dash) (color 0 0 132 1)) '
             f'(fill (type none)) (uuid "{U()}"))')
    o.append(text(title, R2(x0 + 3.81), R2(y0 + 8.89), 3.0, True))
    for i, n in enumerate(notes):
        o.append(text(n, R2(x0 + 3.81), R2(y0 + BH - 12.7 - (len(notes) - 1 - i) * 3.81), 1.6))

for t, lx, ly in DECO_TXT:
    o.append(text(t, R2(COLX[2] + lx), R2(ROWY[2] + ly), 1.4))
npwr = [0]
for p, u, pl, X, Y, r, b in items:
    x0_, x1_, y0_, y1_ = bbox(pl)
    pinnums = [q[2] for q in pl]
    props = {'MPN': p.get('mpn', ''), 'Note': p.get('note', '')}
    if r in (90, 270) or x0_ == x1_:
        refat, valat, side = (R2(X + 2.54), R2(Y - 1.27)), (R2(X + 2.54), R2(Y + 1.27)), True
    else:
        refat, valat, side = (X, g(Y - y1_ - 5.08, 1.27)), (X, g(Y - y0_ + 5.08, 1.27)), False
    s = inst(p['sym'], p['ref'], u, X, Y, p['value'], p['fp'], props, pinnums, refat, valat, side=side)
    s = s.replace(f'(at {X} {Y} 0) (unit', f'(at {X} {Y} {r}) (unit', 1)
    o.append(s)

for q in pins_all:
    ex, ey = q['end']; sx, sy = q['stub']; net = q['net']
    if net is None:
        o.append(f'(no_connect (at {ex} {ey}) (uuid "{U()}"))'); continue
    o.append(wire((ex, ey), (sx, sy)))
    if net in ('+5V', 'GND'):
        npwr[0] += 1
        ang = {(1, 0): 0, (-1, 0): 180, (0, -1): 90, (0, 1): 270}[q['dir']]
        rr = {'+5V': {90: 0, 270: 180, 0: 270, 180: 90}, 'GND': {270: 0, 90: 180, 0: 90, 180: 270}}[net][ang]
        o.append(inst('power:' + net, '#PWR%03d' % npwr[0], 1, sx, sy, net, '', {}, ['1'], (sx, sy), (sx, sy),
                      hide_ref=True, hide_val=(net == 'GND'), in_bom='no', rot=rr))
for q, net in labelled:
    ang = {(1, 0): 0, (-1, 0): 180, (0, -1): 90, (0, 1): 270}[q['dir']]
    o.append(label(net, q['stub'][0], q['stub'][1], ang))
for s, e, n in WIRES:
    o.append(wire(s, e))
for p in JUNC:
    o.append(f'(junction (at {p[0]} {p[1]}) (diameter 0) (color 0 0 0 0) (uuid "{U()}"))')

# power flags + mounting holes in the power / supply blocks
for i, net in enumerate(['+5V', 'VBUS', 'GND']):
    X, Y = R2(COLX[0] + 50.8 + i * 25.4), R2(ROWY[0] + 22.86)
    o.append(inst('power:PWR_FLAG', f'#FLG0{i + 1}', 1, X, Y, 'PWR_FLAG', '', {}, ['1'],
                  (X, R2(Y - 3.81)), (X, R2(Y - 6.35)), hide_ref=True))
    o.append(wire((X, Y), (X, R2(Y + 2.54))))
    if net == 'VBUS':
        o.append(label(net, X, R2(Y + 2.54), 270))
    else:
        npwr[0] += 1
        rr = 180 if net == '+5V' else 0
        o.append(inst('power:' + net, '#PWR%03d' % npwr[0], 1, X, R2(Y + 2.54), net, '', {}, ['1'], (X, Y), (X, Y),
                      hide_ref=True, hide_val=True, in_bom='no', rot=rr))
for i, h in enumerate(design.HOLES):
    X, Y = R2(COLX[2] + 160.02 + (i % 2) * 15.24), R2(ROWY[2] + 40.64 + (i // 2) * 15.24)
    o.append(inst('Mechanical:MountingHole', h, 1, X, Y, 'M4 hole', design.FP['HOLE'], {}, [],
                  (X, R2(Y - 3.81)), (X, R2(Y + 3.81)), in_bom='no'))

o.append('(sheet_instances (path "/" (page "1")))')
o.append('(embedded_fonts no)')
o.append(')')
os.makedirs(OUT, exist_ok=True)
open(os.path.join(OUT, 'child_safety_doc.kicad_sch'), 'w', encoding='utf-8').write('\n'.join(o))
open(os.path.join(OUT, 'child_safety.kicad_sym'), 'w', encoding='utf-8').write(
    '(kicad_symbol_lib (version 20241209) (generator "kicad_symbol_editor") (generator_version "9.0")\n'
    + adc_symbol_text('ADC0804') + '\n)\n')
open(os.path.join(OUT, 'sym-lib-table'), 'w', encoding='utf-8').write(
    '(sym_lib_table (version 7)\n  (lib (name "child_safety")(type "KiCad")(uri "${KIPRJMOD}/child_safety.kicad_sym")(options "")(descr "Project parts"))\n)\n')
open(os.path.join(OUT, 'child_safety_doc.kicad_pro'), 'w', encoding='utf-8').write('{"meta": {"filename": "child_safety_doc.kicad_pro", "version": 3}}\n')
nl = sum(1 for _ in labelled)
print('units', len(items), 'wires', len(WIRES), 'labels', nl, 'junctions', len(JUNC),
      'missing', [f"{q['ref']}.{q['num']}" for q in pins_all if q['net'] == 'MISSING'])
