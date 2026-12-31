"""Render the board to PNG for review. Usage: python render.py <kicad_pcb> <out.png> [layers]"""
import sys, subprocess, fitz, os
pcb, out = sys.argv[1], sys.argv[2]
layers = sys.argv[3] if len(sys.argv) > 3 else 'F.Cu,B.Cu,F.SilkS,Edge.Cuts'
pdf = out[:-4] + '.pdf'
subprocess.run([r'C:\Program Files\KiCad\10.0\bin\kicad-cli.exe', 'pcb', 'export', 'pdf', '--layers', layers,
                '--mode-single', '-o', pdf, pcb], check=True, capture_output=True)
p = fitz.open(pdf)[0]
r = None
for d in p.get_drawings():
    r = d['rect'] if r is None else r | d['rect']
p.get_pixmap(dpi=int(sys.argv[4]) if len(sys.argv) > 4 else 110, clip=r).save(out)
print(out, r)
