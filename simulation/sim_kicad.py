"""Datasheet-level mixed-signal simulation of the KiCad child-safety board.
Netlist comes from the exported KiCad netlist (so wiring errors show up); each chip is a subcircuit
whose ports are its physical pins 1..N with the pin functions typed from the datasheets.
Usage: python sim_kicad.py <scenario> [key=value ...]   -> prints JSON result
"""
import sys, os, json, re, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'kbuild', 'scripts'))
from sexp import parse, find, first, unq

NETFILE = os.path.join(os.environ['LOCALAPPDATA'], 'Temp', 'child_safety_build', 'net.net')
root = parse(open(NETFILE, encoding='utf-8').read())[0]
comps = {}
for c in find(first(root, 'components'), 'comp'):
    comps[unq(first(c, 'ref')[1])] = unq(first(c, 'value')[1])
pinnet = {}
for n in find(first(root, 'nets'), 'net'):
    name = unq(first(n, 'name')[1])
    for nd in find(n, 'node'):
        pinnet[(unq(first(nd, 'ref')[1]), unq(first(nd, 'pin')[1]))] = name

def node(ref, pin):
    n = pinnet.get((ref, pin))
    if P.get('fix') and (ref, pin) in (('U2', '4'), ('U6', '4')):
        n = '/RST_N'          # proposed fix: 555 RESET pins driven by the reset net
    if n is None:
        return f'nc_{ref}_{pin}'
    if n == 'GND':
        return '0'
    return 'n' + re.sub(r'[^A-Za-z0-9]', '_', n.lstrip('/')).replace('_5V', 'P5V')

# ---------------- scenario parameters ----------------
P = dict(fix=0, adcnostart=0, u6glitch=0, voh555=3.3, cscale=1.0, ffic=0, latic=0, ramp=1e-3, adcidle=0, tstop=70.0, adcstart=0.5)
scen = sys.argv[1]
for kv in sys.argv[2:]:
    k, v = kv.split('='); P[k] = float(v)

# events: buttons (list of (t_on, t_off)), knobs (list of (t, position 0..1)), power switch on intervals
SC = {
    # full story: ADC start, child seated, driver in, driver out, warnings, heat, reset, child removed
    'story': dict(door=[(3, 3.3), (20, 20.3)], reset=[(55, 55.3)], adc=[(P['adcstart'], P['adcstart'] + 0.1)],
                  weight=[(0, 0.1), (2, 0.1), (2.01, 0.8), (60, 0.8), (60.01, 0.1)],
                  temp=[(0, 0.05), (40, 0.05), (40.01, 0.060), (45, 0.060), (45.01, 0.070)],
                  power=[(0, 1)], tstop=66),
    # driver gets in and out within 11 s (second press while the door one-shot is still high)
    'quick_door': dict(door=[(3, 3.3), (8, 8.3)], reset=[], adc=[(0.5, 0.6)],
                       weight=[(0, 0.8)], temp=[(0, 0.05)], power=[(0, 1)], tstop=40),
    # child removed during first warning, seated again later without reset
    'child_removed': dict(door=[(3, 3.3), (20, 20.3)], reset=[], adc=[(0.5, 0.6)],
                          weight=[(0, 0.8), (24, 0.8), (24.01, 0.1), (40, 0.1), (40.01, 0.8)],
                          temp=[(0, 0.05)], power=[(0, 1)], tstop=50),
    # no child: door events must not warn
    'no_child': dict(door=[(3, 3.3), (20, 20.3)], reset=[], adc=[(0.5, 0.6)],
                     weight=[(0, 0.1)], temp=[(0, 0.07)], power=[(0, 1)], tstop=45),
    # power-up only, child seated, nothing else: no warning may appear
    'powerup': dict(door=[], reset=[(30, 30.3)], adc=[(0.5, 0.6)], weight=[(0, 0.1), (2, 0.1), (2.01, 0.8)],
                    temp=[(0, 0.05)], power=[(0, 1)], tstop=40),
    # ADC START never pressed
    'no_adc_start': dict(door=[(3, 3.3), (20, 20.3)], reset=[], adc=[], weight=[(0, 0.8)],
                         temp=[(0, 0.07)], power=[(0, 1)], tstop=45),
    # ON/OFF switch off at 10 s
    'power_off': dict(door=[], reset=[], adc=[(0.5, 0.6)], weight=[(0, 0.8)], temp=[(0, 0.07)],
                      power=[(0, 1), (10, 1), (10.001, 0)], tstop=15),
}[scen]
P['tstop'] = SC['tstop']

def pwl_buttons(ev):
    pts = [(0, 0)]
    for a, b in ev:
        pts += [(a, 0), (a + 1e-3, 1), (b, 1), (b + 1e-3, 0)]
    return 'PWL(' + ' '.join(f'{t:g} {v:g}' for t, v in pts) + ')'
def pwl_level(ev):
    return 'PWL(' + ' '.join(f'{t:g} {v:g}' for t, v in ev) + ')'

L = []
A = L.append
A('child safety board (KiCad netlist)')
# ---------- shared models (datasheet levels) ----------
A('.model hct_in adc_bridge(in_low=0.8 in_high=2.0)')        # 74HCT VIL max / VIH min
A('.model hct_out dac_bridge(out_low=0.0 out_high=5.0 out_undef=2.5 t_rise=10n t_fall=10n)')
A('.model hcand d_and(rise_delay=20n fall_delay=20n)')
A('.model hcinv d_inverter(rise_delay=10n fall_delay=10n)')
A(f'.model hcdff d_dff(clk_delay=20n set_delay=20n reset_delay=20n ic={int(P["ffic"])})')
A(f'.model srl d_srlatch(sr_delay=10n enable_delay=10n set_delay=10n reset_delay=10n ic={int(P["latic"])})')
A('.model srl0 d_srlatch(sr_delay=10n enable_delay=10n set_delay=10n reset_delay=10n ic=0)')
A('.model logic01 dac_bridge(out_low=0 out_high=1 out_undef=0.5)')
A('.model swm sw(vt=0.5 vh=0.1 ron=1 roff=1e9)')
A('.model swb sw(vt=0.5 vh=0.1 ron=0.1 roff=1e9)')
A('.model n7000 nmos(level=1 vto=2.1 kp=0.23 lambda=0.01)')   # 2N7000: Vth 0.8-3 V typ 2.1, Rds(on) ~1.8 ohm @4.5V
A('.model d4148 d(is=2.5n n=1.9 rs=0.6)')
def ledmodel(name, vf):
    # Vf at 5 mA with n=2, rs=5
    vt = 0.02585; n = 2.0; i = 5e-3
    isat = i / math.exp((vf - i * 5) / (n * vt))
    A(f'.model {name} d(is={isat:.3e} n={n} rs=5)')
for nm, vf in [('led_Red', 2.0), ('led_Yellow', 2.1), ('led_Green', 3.0), ('led_Blue', 3.1), ('led_Orange', 2.0)]:
    ledmodel(nm, vf)

# ---------- subcircuits, ports = physical pins ----------
# 74HCT08: 1A 1B 1Y 2A 2B 2Y GND 3Y 3A 3B 4Y 4A 4B VCC
A('.subckt HCT08 p1 p2 p3 p4 p5 p6 p7 p8 p9 p10 p11 p12 p13 p14')
A('ai [p1 p2 p4 p5 p9 p10 p12 p13] [a1 b1 a2 b2 a3 b3 a4 b4] hct_in')
A('ag1 [a1 b1] y1 hcand'); A('ag2 [a2 b2] y2 hcand'); A('ag3 [a3 b3] y3 hcand'); A('ag4 [a4 b4] y4 hcand')
A('ao [y1 y2 y3 y4] [o1 o2 o3 o4] hct_out')
A('R1 o1 p3 50'); A('R2 o2 p6 50'); A('R3 o3 p8 50'); A('R4 o4 p11 50')
A('.ends')
# 74HCT04: 1A 1Y 2A 2Y 3A 3Y GND 4Y 4A 5Y 5A 6Y 6A VCC
A('.subckt HCT04 p1 p2 p3 p4 p5 p6 p7 p8 p9 p10 p11 p12 p13 p14')
A('ai [p1 p3 p5 p9 p11 p13] [a1 a2 a3 a4 a5 a6] hct_in')
for k in range(1, 7):
    A(f'ag{k} a{k} y{k} hcinv')
A('ao [y1 y2 y3 y4 y5 y6] [o1 o2 o3 o4 o5 o6] hct_out')
for k, p in zip(range(1, 7), ['p2', 'p4', 'p6', 'p8', 'p10', 'p12']):
    A(f'R{k} o{k} {p} 50')
A('.ends')
# 74HCT74: 1CLR 1D 1CLK 1PRE 1Q 1Qn GND 2Qn 2Q 2PRE 2CLK 2D 2CLR VCC  (PRE/CLR active low)
A('.subckt HCT74 p1 p2 p3 p4 p5 p6 p7 p8 p9 p10 p11 p12 p13 p14')
A('ai [p1 p2 p3 p4 p10 p11 p12 p13] [clr1n d1 c1 pre1n pre2n c2 d2 clr2n] hct_in')
A('ai1 clr1n clr1 hcinv'); A('ai2 pre1n pre1 hcinv'); A('ai3 clr2n clr2 hcinv'); A('ai4 pre2n pre2 hcinv')
A('af1 d1 c1 pre1 clr1 q1 qn1 hcdff'); A('af2 d2 c2 pre2 clr2 q2 qn2 hcdff')
A('ao [q1 qn1 qn2 q2] [o5 o6 o8 o9] hct_out')
A('R5 o5 p5 50'); A('R6 o6 p6 50'); A('R8 o8 p8 50'); A('R9 o9 p9 50')
A('.ends')
# 74HCT85: B3 I< I= I> O> O= O< GND B0 A0 B1 A1 A2 B2 A3 VCC   (function table, TI CD74HCT85)
A('.subckt HCT85 p1 p2 p3 p4 p5 p6 p7 p8 p9 p10 p11 p12 p13 p14 p15 p16')
A('Ba a 0 V = 8*(V(p15)>1.4) + 4*(V(p13)>1.4) + 2*(V(p12)>1.4) + (V(p10)>1.4)')
A('Bb b 0 V = 8*(V(p1)>1.4) + 4*(V(p14)>1.4) + 2*(V(p11)>1.4) + (V(p9)>1.4)')
A('Bgt o5 0 V = ((V(a) > V(b)+0.5) || ((abs(V(a)-V(b))<0.5) && (V(p4)>1.4) && (V(p3)<1.4))) ? 5 : 0')
A('Beq o6 0 V = ((abs(V(a)-V(b))<0.5) && (V(p3)>1.4)) ? 5 : 0')
A('Blt o7 0 V = ((V(a) < V(b)-0.5) || ((abs(V(a)-V(b))<0.5) && (V(p2)>1.4) && (V(p3)<1.4))) ? 5 : 0')
A('R5 o5 p5 50'); A('R6 o6 p6 50'); A('R7 o7 p7 50')
A('.ends')
# LM339: OUT2 OUT1 VCC 1IN- 1IN+ 2IN- 2IN+ 3IN- 3IN+ 4IN- 4IN+ GND OUT4 OUT3  (open collector)
A('.subckt LM339 p1 p2 p3 p4 p5 p6 p7 p8 p9 p10 p11 p12 p13 p14')
for out, inp, inm in [('p2', 'p5', 'p4'), ('p1', 'p7', 'p6'), ('p14', 'p9', 'p8'), ('p13', 'p11', 'p10')]:
    A(f'Bc_{out} c_{out} 0 V = V({inp}) < V({inm}) ? 1 : 0')
    A(f'S_{out} {out} os_{out} c_{out} 0 swm'); A(f'V_{out} os_{out} p12 0.15')   # VOL ~0.15 V
A('.ends')
# NE555: GND TRIG OUT RESET CONT THRES DISCH VCC  (TI NE555 function table, internal 5k/5k/5k)
A('.subckt NE555 p1 p2 p3 p4 p5 p6 p7 p8')
A('Rrst p4 p1 40k'); A('Ra p8 p5 5k'); A('Rb p5 m1 5k'); A('Rc m1 p1 5k')
A('Bthr cthr 0 V = V(p6) > V(p5) ? 5 : 0')
A('Btri ctri 0 V = V(p2) < V(m1) ? 5 : 0')
A('Brst crst 0 V = V(p4) < 0.7 ? 5 : 0')
A('ab [cthr ctri crst] [dthr dtri drst] hct_in')
A('ant dtri ntri hcinv'); A('anr drst nrst hcinv')
A('as1 [dtri nrst] dset hcand'); A('ar1 [dthr ntri] dr1 hcand')
A('.model or1 d_or(rise_delay=15n fall_delay=15n)'); A('ar2 [drst dr1] dres or1')
A('.model pu d_pullup(load=1p)'); A('.model pd d_pulldown(load=1p)')
A('aen en pu'); A('ast stz pd'); A('arz rsz pd')
A('al dset dres en stz rsz q nq srl')
A('aq [q nq] [qa nqa] logic01')
A(f'Bo oo 0 V = V(qa) * min({P["voh555"]}, V(p8)-1.2)')                # NE555 VOH ~ VCC-1.7 V
A('Ro oo p3 10')
A('Sd p7 p1 nqa 0 swm')
A('.ends')
# ADC0804 behavioural: CS RD WR CLKIN INTR VIN+ VIN- AGND VREF/2 DGND DB7..DB0 CLKR VCC
A('.subckt ADC0804 p1 p2 p3 p4 p5 p6 p7 p8 p9 p10 p11 p12 p13 p14 p15 p16 p17 p18 p19 p20')
A('Rintr p20 p5 2k')                                              # INTR idles high (output), WR tied here
A('Bwr cwr 0 V = (V(p3) < 0.8) && (V(p1) < 0.8) && (%d == 0) ? 5 : 0' % int(P['adcnostart']))         # WR low with CS low = start
A('aw [cwr] [dwr] hct_in')
A('.model pd2 d_pulldown(load=1p)'); A('.model pu2 d_pullup(load=1p)')
A('aen en pu2'); A('ast stz pd2'); A('arz rsz pd2'); A('azr zr pd2')
A('al dwr zr en stz rsz run nrun srl0')
A('ar [run] [runa] logic01')
A('Bref vref 0 V = V(p9) > 0.2 ? 2*V(p9) : V(p20)')               # VREF/2 open -> ref = VCC
A('Bcode code 0 V = min(255, max(0, floor(256*(V(p6)-V(p7))/V(vref))))')
A(f'Bsel cs 0 V = V(runa) > 0.5 ? V(code) : {int(P["adcidle"])}')
for k, pin in zip(range(7, -1, -1), ['p11', 'p12', 'p13', 'p14', 'p15', 'p16', 'p17', 'p18']):
    A(f'Bd{k} o{k} 0 V = 5*(floor(V(cs)/{2**k}) - 2*floor(V(cs)/{2**(k+1)}))')
    A(f'Ro{k} o{k} {pin} 100')
A('.ends')

# ---------- instantiate the board from the KiCad netlist ----------
SUB = {'74HCT08': 'HCT08', '74HCT04': 'HCT04', '74HCT74': 'HCT74', '74HCT85': 'HCT85',
       'LM339N': 'LM339', 'NE555P': 'NE555', 'ADC0804LCN': 'ADC0804'}
NPINS = {'HCT08': 14, 'HCT04': 14, 'HCT74': 14, 'HCT85': 16, 'LM339': 14, 'NE555': 8, 'ADC0804': 20}
def val(v):
    v = v.split()[0]
    return v.replace('u', 'u').replace('M', 'Meg')
probes = {}
for ref, value in sorted(comps.items()):
    if ref.startswith('U'):
        s = SUB[value]
        A(f'X{ref} ' + ' '.join(node(ref, str(i)) for i in range(1, NPINS[s] + 1)) + f' {s}')
    elif ref.startswith('R') and not ref.startswith('RV'):
        v = '100k' if (P.get('fix') and ref == 'R6') else val(value)   # proposed fix: 1.1 s door pulse
        A(f'R{ref} {node(ref, "1")} {node(ref, "2")} {v}')
    elif ref.startswith('C'):
        v = val(value); scale = P['cscale'] if value in ('10u',) else 1.0
        num = float(re.sub(r'[a-zA-Z]+$', '', v)); unit = re.sub(r'^[0-9.]+', '', v)
        A(f'C{ref} {node(ref, "1")} {node(ref, "2")} {num*scale:g}{unit} IC=0')
    elif ref.startswith('D') and value.startswith('LED'):
        a, k = node(ref, '2'), node(ref, '1')
        A(f'V_{ref} {a} {a}_s 0'); A(f'D{ref} {a}_s {k} led_{value.split("_")[1]}'); probes[ref] = f'v_{ref.lower()}#branch'
    elif ref == 'D7':
        A(f'D{ref} {node(ref, "2")} {node(ref, "1")} d4148')
    elif ref == 'Q1':
        A(f'M{ref} {node(ref, "3")} {node(ref, "2")} {node(ref, "1")} {node(ref, "1")} n7000')
    elif ref == 'BZ1':
        A(f'V_BZ1 {node(ref, "1")} bz_s 0'); A(f'R_BZ1 bz_s {node(ref, "2")} 167'); probes['BZ1'] = 'v_bz1#branch'
    elif ref == 'SW1':
        A(f'S_SW1 {node(ref, "2")} {node(ref, "1")} pwr_ctl 0 swb'); A(f'Vpwr pwr_ctl 0 {pwl_level(SC["power"])}')
    elif ref in ('SW2', 'SW3', 'SW4'):
        ev = {'SW2': SC['door'], 'SW3': SC['reset'], 'SW4': SC['adc']}[ref]
        A(f'S_{ref} {node(ref, "1")} {node(ref, "2")} {ref}_ctl 0 swb'); A(f'V{ref}c {ref}_ctl 0 {pwl_buttons(ev)}')
    elif ref in ('RV1', 'RV2'):
        ev = SC['weight'] if ref == 'RV1' else SC['temp']
        # position = fraction of the way from pin 3 to pin 1
        A(f'V{ref}p {ref}_pos 0 {pwl_level(ev)}')
        A(f'R{ref}a {node(ref, "1")} {ref}_m 1k')   # loads the ends like a 1k pot
        A(f'R{ref}b {ref}_m {node(ref, "3")} 1Meg')
        A(f'B{ref} {ref}_w 0 V = V({node(ref, "3")}) + V({ref}_pos)*(V({node(ref, "1")})-V({node(ref, "3")}))')
        A(f'R{ref}w {ref}_w {node(ref, "2")} 250')
    elif ref == 'J1':
        # USB-C supply: 5 V source with 0.2 ohm, slow or fast ramp
        A(f'Vusb usb_s 0 PWL(0 0 {P["ramp"]:g} 5)'); A(f'Rusb usb_s {node("J1", "A9")} 0.2')
    # J2 (bench header), TPs, holes: no electrical model needed
if P['u6glitch']:
    # U6 555 powering up with its output high: a 0.2 ms trigger while the supply is coming up (0.5 ms)
    A(f'S_glitch {node("U6", "2")} 0 glctl 0 swb'); A('Vgl glctl 0 PWL(0 0 0.5m 0 0.51m 1 0.7m 1 0.71m 0)')
# 1 Gohm leak from every board net to ground (unconnected pins / floating inputs)
allnodes = sorted({node(r, pn) for (r, pn) in pinnet} - {'0'})
for i, nn in enumerate(allnodes):
    A(f'Rleak{i} {nn} 0 1G')
A('.options gmin=1e-10 reltol=2e-3 abstol=1e-10 method=gear itl4=50')
A(f'.tran 1m {P["tstop"]:g} 0 2m uic')
A('.end')

import ngs
ngs.run_netlist('\n'.join(L))
want = ['time', 'nDOOR_PULSE', 'nWARN1', 'nALARM', 'nHIGH_TEMP', 'nLATCH', 'nDOOR1', 'nDOOR2', 'nWEIGHT', 'nRST_N', 'nP5V']
data = {w: ngs.vec(w.lower()) for w in want}
for ref, pv in probes.items():
    data['I_' + ref] = ngs.vec(pv)
if data['time'] is None:
    print(json.dumps({'error': ''.join(ngs.OUT)[-2500:]})); sys.exit(1)
json.dump({'P': P, 'scen': scen, 'data': data}, open(f'simk_{scen}.json', 'w'))
print(json.dumps({'ok': len(data['time']), 'missing': [k for k, v in data.items() if v is None]}))
