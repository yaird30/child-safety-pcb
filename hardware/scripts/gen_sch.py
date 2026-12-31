"""Generate the KiCad schematic for the child-safety board from design.py.
Usage: python gen_sch.py <outdir>
Every pin gets a short wire stub and a net label (or a no-connect flag), so connectivity is explicit.
"""
import sys, os, uuid, math, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexp import parse, flat_symbol, pins as sym_pins, unq, find, first
import design

OUT = sys.argv[1]
PROJ = 'child_safety'
NS = uuid.UUID('6f1d2a52-8c1e-4d3a-9a51-0c4d6b1f7e21')
ROOT = str(uuid.uuid5(NS, 'root'))
SYMID = lambda ref, unit: str(uuid.uuid5(NS, f'{ref}/{unit}'))
U = lambda: str(uuid.uuid4())

# ---------------- custom ADC0804 symbol ----------------
ADC_PINS = [  # num, name, type, x, y, angle
    ('6', 'VIN(+)', 'input', -15.24, 15.24, 0), ('7', 'VIN(-)', 'input', -15.24, 12.7, 0),
    ('9', 'VREF/2', 'input', -15.24, 7.62, 0), ('19', 'CLK_R', 'output', -15.24, 2.54, 0),
    ('4', 'CLK_IN', 'input', -15.24, 0, 0), ('1', '~{CS}', 'input', -15.24, -5.08, 0),
    ('2', '~{RD}', 'input', -15.24, -7.62, 0), ('3', '~{WR}', 'input', -15.24, -10.16, 0),
    ('11', 'DB7', 'tri_state', 15.24, 15.24, 180), ('12', 'DB6', 'tri_state', 15.24, 12.7, 180),
    ('13', 'DB5', 'tri_state', 15.24, 10.16, 180), ('14', 'DB4', 'tri_state', 15.24, 7.62, 180),
    ('15', 'DB3', 'tri_state', 15.24, 5.08, 180), ('16', 'DB2', 'tri_state', 15.24, 2.54, 180),
    ('17', 'DB1', 'tri_state', 15.24, 0, 180), ('18', 'DB0', 'tri_state', 15.24, -2.54, 180),
    ('5', '~{INTR}', 'output', 15.24, -10.16, 180),
    ('20', 'VCC', 'power_in', 0, 22.86, 270), ('8', 'AGND', 'power_in', -2.54, -22.86, 90),
    ('10', 'DGND', 'power_in', 2.54, -22.86, 90),
]

def eff(hide=False, justify=None):
    s = '(effects (font (size 1.27 1.27))'
    if justify: s += f' (justify {justify})'
    if hide: s += ' (hide yes)'
    return s + ')'

def adc_symbol_text(name):
    pins = '\n'.join(
        f'(pin {t} line (at {x} {y} {a}) (length 3.81) (name "{n}" {eff()}) (number "{num}" {eff()}))'
        for num, n, t, x, y, a in ADC_PINS)
    return f'''(symbol "{name}" (pin_names (offset 1.016)) (exclude_from_sim no) (in_bom yes) (on_board yes)
 (property "Reference" "U" (at -11.43 20.32 0) {eff(justify='left')})
 (property "Value" "ADC0804LCN" (at 2.54 20.32 0) {eff(justify='left')})
 (property "Footprint" "Package_DIP:DIP-20_W7.62mm" (at 0 0 0) {eff(hide=True)})
 (property "Datasheet" "https://www.ti.com/lit/ds/symlink/adc0804-n.pdf" (at 0 0 0) {eff(hide=True)})
 (property "Description" "8-bit successive-approximation ADC, DIP-20" (at 0 0 0) {eff(hide=True)})
 (symbol "ADC0804_0_1" (rectangle (start -11.43 19.05) (end 11.43 -19.05) (stroke (width 0.254) (type default)) (fill (type background))))
 (symbol "ADC0804_1_1"
{pins}
 ))'''

ADC_SYM = parse(adc_symbol_text('ADC0804'))[0]

def get_symbol(lib_id):
    l, s = lib_id.split(':')
    if l == 'child_safety':
        return copy.deepcopy(ADC_SYM)
    return flat_symbol(l, s)

def ser(x, ind=1):
    if not isinstance(x, list):
        return x
    atoms_only = all(not isinstance(e, list) for e in x)
    if atoms_only:
        return '(' + ' '.join(x) + ')'
    out = '('
    first_ = True
    for e in x:
        if isinstance(e, list):
            out += '\n' + '\t' * ind + ser(e, ind + 1)
        else:
            out += ('' if first_ else ' ') + e
        first_ = False
    return out + '\n' + '\t' * (ind - 1) + ')'

# ---------------- collect symbols / units ----------------
libsyms = {}
for p in design.PARTS:
    if p['sym'] not in libsyms:
        libsyms[p['sym']] = get_symbol(p['sym'])
for extra in ('power:PWR_FLAG', 'Mechanical:MountingHole', 'power:+5V', 'power:GND'):
    libsyms[extra] = get_symbol(extra)

def unit_pins(sym, unit):
    return [q for q in sym_pins(sym) if q[0] in (0, unit) and q[1] in (0, 1)]

def units_of(sym):
    us = sorted({q[0] for q in sym_pins(sym)} - {0})
    return us or [1]

def bbox(pl):
    xs = [q[5] for q in pl] or [0]; ys = [q[6] for q in pl] or [0]
    return min(xs), max(xs), min(ys), max(ys)

def g(v, step=2.54):
    return round(round(v / step) * step, 2)

# ---------------- layout: pack units in rows ----------------
items = []   # (part, unit, pins)
for p in design.PARTS:
    sym = libsyms[p['sym']]
    for u in units_of(sym):
        items.append((p, u, unit_pins(sym, u)))

PAPER_W, PAPER_H = 841, 594  # A1
x, y, rowh = 30.48, 40.64, 0
place = []
for p, u, pl in items:
    x0, x1, y0, y1 = bbox(pl)
    w = (x1 - x0) + 2 * 22.86
    h = (y1 - y0) + 2 * 12.7 + 7.62
    if x + w > PAPER_W - 30:
        x = 30.48; y += rowh; rowh = 0
    cx = g(x + 22.86 - x0)
    cy = g(y + 12.7 + y1 + 2.54)
    place.append((p, u, pl, cx, cy))
    x += w; rowh = max(rowh, h)
flag_y = y + rowh + 10
assert flag_y < PAPER_H - 20, f'sheet too small ({flag_y})'

# ---------------- emit ----------------
o = []
o.append(f'(kicad_sch (version 20250114) (generator "eeschema") (generator_version "9.0") (uuid "{ROOT}") (paper "A1")')
o.append('(title_block (title "Child-left-in-car safety system") (date "2026-12-06") (rev "1.0") '
         '(company "Braude - Electrical Lab 2") (comment 1 "From Multisim child safety sestem for vehicles.ms14 (ido) + additions") '
         '(comment 2 "Logic: 74HCT (TTL-level inputs: 555 and ADC0804 outputs). Alarm threshold: ADC code >= 16 = 0.3125 V = 31 C"))')
o.append('(lib_symbols')
for lid, s in libsyms.items():
    s2 = copy.deepcopy(s); s2[1] = f'"{lid}"'
    o.append(ser(s2, 2))
o.append(')')

def inst(lib_id, ref, unit, X, Y, value, fp, extra_props, pinnums, ref_at, val_at, hide_ref=False, hide_val=False, in_bom='yes', rot=0, side=False):
    j = 'left' if side else None
    pr = [f'(property "Reference" "{ref}" (at {ref_at[0]} {ref_at[1]} 0) {eff(hide=hide_ref, justify=j)})',
          f'(property "Value" "{value}" (at {val_at[0]} {val_at[1]} 0) {eff(hide=hide_val, justify=j)})',
          f'(property "Footprint" "{fp}" (at {X} {Y} 0) {eff(hide=True)})',
          f'(property "Datasheet" "" (at {X} {Y} 0) {eff(hide=True)})']
    for k, v in extra_props.items():
        pr.append(f'(property "{k}" "{v}" (at {X} {Y} 0) {eff(hide=True)})')
    pins_s = ' '.join(f'(pin "{n}" (uuid "{U()}"))' for n in pinnums)
    return (f'(symbol (lib_id "{lib_id}") (at {X} {Y} {rot}) (unit {unit}) (exclude_from_sim no) (in_bom {in_bom}) (on_board yes) (dnp no) '
            f'(uuid "{SYMID(ref, unit)}") {" ".join(pr)} {pins_s} '
            f'(instances (project "{PROJ}" (path "/{ROOT}" (reference "{ref}") (unit {unit})))))')

def label(net, X, Y, ang):
    just = {0: 'left bottom', 90: 'left bottom', 180: 'right bottom', 270: 'right bottom'}[ang]
    return f'(label "{net}" (at {X} {Y} {ang}) (fields_autoplaced yes) {eff(justify=just)} (uuid "{U()}"))'

def wire(a, b):
    return f'(wire (pts (xy {a[0]} {a[1]}) (xy {b[0]} {b[1]})) (stroke (width 0) (type default)) (uuid "{U()}"))'

missing = []
npwr = [0]
for p, u, pl, X, Y in place:
    x0, x1, y0, y1 = bbox(pl)
    pinnums = [q[2] for q in pl]
    props = {'MPN': p.get('mpn', ''), 'Note': p.get('note', '')}
    if x0 == x1:   # two-pin vertical part (R, C): reference and value beside the body
        o.append(inst(p['sym'], p['ref'], u, X, Y, p['value'], p['fp'], props, pinnums,
                      (round(X + 2.54, 2), round(Y - 1.27, 2)), (round(X + 2.54, 2), round(Y + 1.27, 2)), side=True))
    else:
        o.append(inst(p['sym'], p['ref'], u, X, Y, p['value'], p['fp'], props, pinnums,
                      (X, g(Y - y1 - 7.62, 1.27)), (X, g(Y - y0 + 7.62, 1.27))))
    for (uu, st, num, nm, typ, px, py, pa) in pl:
        if num not in p['pins']:
            missing.append(f"{p['ref']}.{num}"); continue
        net = p['pins'][num]
        ex, ey = round(X + px, 2), round(Y - py, 2)
        if net is None:
            o.append(f'(no_connect (at {ex} {ey}) (uuid "{U()}"))'); continue
        out_ang = (pa + 180) % 360
        dx, dy = round(math.cos(math.radians(out_ang))), -round(math.sin(math.radians(out_ang)))
        sx, sy = round(ex + dx * 2.54, 2), round(ey + dy * 2.54, 2)
        o.append(wire((ex, ey), (sx, sy)))
        ang = {(1, 0): 0, (-1, 0): 180, (0, -1): 90, (0, 1): 270}[(dx, dy)]
        if net in ('+5V', 'GND'):
            npwr[0] += 1
            r = '#PWR%03d' % npwr[0]
            # +5V arrow points up, GND bar points down: rotate so the symbol sits away from the pin
            rot = {'+5V': {90: 0, 270: 180, 0: 270, 180: 90}, 'GND': {270: 0, 90: 180, 0: 90, 180: 270}}[net][ang]
            o.append(inst('power:' + net, r, 1, sx, sy, net, '', {}, ['1'], (sx, sy), (sx, sy), hide_ref=True, hide_val=(net == 'GND'), in_bom='no', rot=rot))
        else:
            o.append(label(net, sx, sy, ang))

# check every design pin exists in the symbol
for p in design.PARTS:
    sym = libsyms[p['sym']]
    have = {q[2] for q in sym_pins(sym) if q[1] in (0, 1)}
    extra = set(p['pins']) - have
    if extra:
        missing.append(f"{p['ref']} unknown pins {sorted(extra)}")

# PWR_FLAG on the supply nets (the USB-C power-only connector pins are passive)
fx = 40.64
for i, net in enumerate(['+5V', 'VBUS', 'GND']):
    X, Y = g(fx + i * 30.48), g(flag_y)
    o.append(inst('power:PWR_FLAG', f'#FLG0{i + 1}', 1, X, Y, 'PWR_FLAG', '', {}, ['1'],
                  (X, g(Y - 3.81, 1.27)), (X, g(Y - 6.35, 1.27)), hide_ref=True))
    o.append(wire((X, Y), (X, round(Y + 2.54, 2))))
    o.append(label(net, X, round(Y + 2.54, 2), 270))
# mounting holes
for i, h in enumerate(design.HOLES):
    X, Y = g(fx + 120 + i * 20.32), g(flag_y)
    o.append(inst('Mechanical:MountingHole', h, 1, X, Y, 'MountingHole', design.FP['HOLE'], {}, [],
                  (X, g(Y - 3.81, 1.27)), (X, g(Y + 3.81, 1.27)), in_bom='no'))

o.append(f'(sheet_instances (path "/" (page "1")))')
o.append('(embedded_fonts no)')
o.append(')')

os.makedirs(OUT, exist_ok=True)
open(os.path.join(OUT, f'{PROJ}.kicad_sch'), 'w', encoding='utf-8').write('\n'.join(o))
# project-local symbol library with the ADC0804
open(os.path.join(OUT, f'{PROJ}.kicad_sym'), 'w', encoding='utf-8').write(
    '(kicad_symbol_lib (version 20241209) (generator "kicad_symbol_editor") (generator_version "9.0")\n'
    + adc_symbol_text('ADC0804') + '\n)\n')
open(os.path.join(OUT, 'sym-lib-table'), 'w', encoding='utf-8').write(
    '(sym_lib_table (version 7)\n  (lib (name "child_safety")(type "KiCad")(uri "${KIPRJMOD}/child_safety.kicad_sym")(options "")(descr "Project parts"))\n)\n')
pro = os.path.join(OUT, f'{PROJ}.kicad_pro')
if not os.path.exists(pro):
    open(pro, 'w', encoding='utf-8').write('{"meta": {"filename": "child_safety.kicad_pro", "version": 3}}\n')
print('placed', len(place), 'units; bottom y', round(flag_y), 'missing:', missing)
