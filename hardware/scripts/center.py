"""Move the whole board to the centre of the drawing sheet. Usage: python center.py <kicad_pcb>"""
import sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
bb = b.GetBoardEdgesBoundingBox()
import re
paper = re.search(r'\(paper "([^"]+)"', open(sys.argv[1], encoding='utf-8').read())
SIZES = {'A4': (297.0, 210.0), 'A3': (420.0, 297.0), 'A5': (210.0, 148.0), 'USLetter': (279.4, 215.9)}
pw, ph = SIZES.get(paper.group(1) if paper else 'A4', SIZES['A4'])
dx = pcbnew.FromMM((pw - pcbnew.ToMM(bb.GetWidth())) / 2) - bb.GetLeft()
dy = pcbnew.FromMM((ph - pcbnew.ToMM(bb.GetHeight())) / 2) - bb.GetTop()
d = pcbnew.VECTOR2I(int(dx), int(dy))
items = list(b.GetFootprints()) + list(b.GetTracks()) + list(b.GetDrawings()) + list(b.Zones())
for it in items:
    it.Move(d)
b.Save(sys.argv[1])
print('page %.1fx%.1f mm, moved by %.2f, %.2f mm' % (pw, ph, pcbnew.ToMM(dx), pcbnew.ToMM(dy)))
