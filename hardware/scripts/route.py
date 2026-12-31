"""Autoroute the board with Freerouting, then add GND pours. Run with KiCad's python.
Usage: python route.py <kicad_pcb> <workdir> [passes]
"""
import sys, os, re, subprocess
import pcbnew

PCB, WORK = sys.argv[1], sys.argv[2]
PASSES = sys.argv[3] if len(sys.argv) > 3 else '100'
import os
FR = os.environ.get('FREEROUTING_CLI', 'freerouting-cli.exe')  # path to the Freerouting CLI
MM = pcbnew.FromMM

board = pcbnew.LoadBoard(PCB)
# start clean
for t in list(board.GetTracks()):
    board.Remove(t)
for z in list(board.Zones()):
    board.Remove(z)

dsn = os.path.join(WORK, 'board.dsn')
ses = os.path.join(WORK, 'board.ses')
if os.path.exists(ses):
    os.remove(ses)
assert pcbnew.ExportSpecctraDSN(board, dsn)

# rules: signals 0.3 mm, power 0.6 mm, clearance 0.25 mm (all well inside JLCPCB limits)
t = open(dsn, encoding='utf-8').read()
NL = chr(10)
t = re.sub(r'\(width 200\)(\s+)\(clearance 200\)', r'(width 300)\1(clearance 250)', t, count=1)
i = t.index('    (class kicad_default')
j = t.index('  (wiring')
j = t.rindex('  )', i, j)          # closing paren of (network ...)
nets = t[i:j].split('(circuit')[0].replace('(class kicad_default', '').split()
power = [n for n in nets if n in ('+5V', 'GND', '/VBUS')]
sig = [n for n in nets if n not in power]
def cls(name, members, w):
    return NL.join([f'    (class {name} ' + ' '.join(members),
                    '      (circuit', '        (use_via "Via[0-1]_600:300_um")', '      )',
                    '      (rule', f'        (width {w})', '        (clearance 250)', '      )', '    )', ''])
t = t[:i] + cls('kicad_default', sig, 300) + cls('power', power, 600) + t[j:]
open(dsn, 'w', encoding='utf-8').write(t)
print('power nets:', power)

r = subprocess.run([FR, '-de', dsn, '-do', ses, '-mp', PASSES, '-l', 'en'], capture_output=True, text=True,
                   encoding='utf-8', errors='replace')
log = (r.stdout + r.stderr).splitlines()
print('\n'.join([l for l in log if 'INFO' in l][-12:]))
assert os.path.exists(ses), 'no SES produced'

assert pcbnew.ImportSpecctraSES(board, ses)

# GND pours on both layers
def outline_poly():
    bb = board.GetBoardEdgesBoundingBox()
    return bb
bb = outline_poly()
gnd = board.FindNet('GND')
for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer); z.SetNet(gnd)
    z.SetLocalClearance(MM(0.3))
    z.SetMinThickness(MM(0.25))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(MM(0.4)); z.SetThermalReliefSpokeWidth(MM(0.4))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    o = z.Outline(); o.NewOutline()
    for x, y in ((bb.GetLeft(), bb.GetTop()), (bb.GetRight(), bb.GetTop()),
                 (bb.GetRight(), bb.GetBottom()), (bb.GetLeft(), bb.GetBottom())):
        o.Append(x, y)
    board.Add(z)
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
board.Save(PCB)
print('tracks', len(board.GetTracks()))
