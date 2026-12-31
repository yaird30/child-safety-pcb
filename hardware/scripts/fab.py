"""Export JLCPCB fabrication + assembly files. Usage: python fab.py <kicad project dir>"""
import sys, os, csv, subprocess, zipfile, shutil, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import design

P = sys.argv[1]
K = r'C:\Program Files\KiCad\10.0\bin\kicad-cli.exe'
PCB = os.path.join(P, 'child_safety.kicad_pcb')
OUT = os.path.join(P, 'jlcpcb')
G = os.path.join(OUT, 'gerbers')
shutil.rmtree(OUT, ignore_errors=True); os.makedirs(G)

def run(*a):
    r = subprocess.run([K, *a], capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode: print(r.stdout, r.stderr); raise SystemExit(r.returncode)

run('pcb', 'export', 'gerbers', '--layers', 'F.Cu,B.Cu,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts',
    '--subtract-soldermask', '--check-zones', '-o', G + os.sep, PCB)
run('pcb', 'export', 'drill', '--format', 'excellon', '--excellon-separate-th', '--generate-map',
    '--map-format', 'gerberx2', '-u', 'mm', '-o', G + os.sep, PCB)
zp = os.path.join(OUT, 'child_safety_gerbers_JLCPCB.zip')
with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED) as z:
    for f in sorted(os.listdir(G)):
        z.write(os.path.join(G, f), f)

# CPL (pick & place) in JLCPCB column format, all parts (THT included), mounting holes excluded
pos = os.path.join(OUT, 'pos_raw.csv')
run('pcb', 'export', 'pos', '--format', 'csv', '--units', 'mm', '--side', 'both', '-o', pos, PCB)
rows = list(csv.DictReader(open(pos, encoding='utf-8')))
with open(os.path.join(OUT, 'child_safety_CPL_JLCPCB.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); w.writerow(['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation'])
    for r in rows:
        if r['Ref'].startswith('H'):
            continue
        w.writerow([r['Ref'], r['PosX'] + 'mm', r['PosY'] + 'mm', 'Top' if r['Side'] == 'top' else 'Bottom', r['Rot']])
os.remove(pos)

# BOM in JLCPCB format (grouped). LCSC column left for matching in the JLCPCB BOM tool.
groups = collections.OrderedDict()
for p in design.PARTS:
    key = (p['value'], p['mpn'], p['fp'].split(':')[1])
    groups.setdefault(key, []).append(p['ref'])
def refkey(r):
    import re
    m = re.match(r'([A-Z]+)(\d+)', r); return (m.group(1), int(m.group(2)))
# LCSC stock numbers for JLC assembly (checked in the JLC parts library 2026-12-07)
LCSC_BY_VAL = {
    '1k': 'C2903245', '10k': 'C2903232', '1M': 'C2903250', '510k': 'C119382', '220': 'C127220',
    '68k': 'C714033', '680': 'C119320', '5.1k': 'C714010',
    '100n': 'C254085', '10n': 'C94713', '1u': 'C94708', '150p': 'C2832509', '100u': 'C51018314', '10u': 'C43799',
    'LED_Red': 'C2895492', 'LED_Yellow': 'C2895494', 'LED_Blue': 'C2895496', 'LED_Green': 'C2895548', 'LED_Amber': 'C6631145',
    '1N4148': 'C402212', '2N7000': 'C9114', 'LM339N': 'C725324', 'NE555P': 'C46749', '74HCT74': 'C1523182',
    '74HCT08': 'C273646', '74HCT04': 'C50939', 'Buzzer 5V': 'C96093', 'ON/OFF': 'C221663', 'BENCH 5V IN': 'C32713268',
}
LCSC_BY_MPN = {
    'GCT USB4125-GF-A (USB-C power-only, 6P)': 'C3151650', 'Tactile switch 6x6mm THT': 'C183624',
    'Alps RK09K1130A5R 10k linear': 'C209779', 'Keystone 5005 (red)': 'C2906763', 'Keystone 5006 (black)': 'C2906764',
}
SOCKET = {'U9': ('DIP-20 IC socket (ADC0804LCN inserted by hand)', 'DIP-20 socket 2.54mm', 'C2328'),
          'U10': ('DIP-16 IC socket (74HC85 inserted by hand)', 'DIP-16 socket 2.54mm', 'C5289487')}
with open(os.path.join(OUT, 'child_safety_BOM_JLCPCB.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); w.writerow(['Comment', 'Designator', 'Footprint', 'Quantity', 'Manufacturer Part', 'LCSC Part #'])
    for (val, mpn, fp), refs in sorted(groups.items(), key=lambda kv: refkey(sorted(kv[1], key=refkey)[0])):
        refs = sorted(refs, key=refkey)
        lc = LCSC_BY_MPN.get(mpn) or LCSC_BY_VAL.get(val, '')
        if refs[0] in SOCKET:     # chip bought separately; JLC solders a socket in its place
            val, mpn, lc = SOCKET[refs[0]]
        w.writerow([val, ','.join(refs), fp, len(refs), mpn, lc])
print('gerber files:', sorted(os.listdir(G)))
print('zip:', zp, os.path.getsize(zp), 'bytes')
print('BOM lines:', len(groups), ' CPL rows:', len([r for r in rows if not r['Ref'].startswith('H')]))
