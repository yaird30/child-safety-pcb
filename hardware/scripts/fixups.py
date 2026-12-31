"""Post-route fixes driven by the DRC report: solid zone connection for pads with a starved thermal,
and move reference texts that sit on copper. Run with KiCad's python.
Usage: python fixups.py <kicad_pcb> <drc.rpt>
"""
import sys, re
import pcbnew
pcb, rpt = sys.argv[1], sys.argv[2]
b = pcbnew.LoadBoard(pcb)
txt = open(rpt, encoding='utf-8').read()
blocks = re.split(r'\n(?=\[)', txt)
fixed = []
for blk in blocks:
    if blk.startswith('[starved_thermal]'):
        m = re.search(r'PTH pad (\S+) \[[^\]]*\] of (\S+)', blk)
        if m:
            fp = b.FindFootprintByReference(m.group(2))
            for pad in fp.Pads():
                if pad.GetNumber() == m.group(1):
                    pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
                    fixed.append(f'solid {m.group(2)}.{m.group(1)}')
    if blk.startswith('[silk_over_copper]') or blk.startswith('[silk_overlap]'):
        m = re.search(r'Reference field of (\S+)', blk)
        if m:
            fp = b.FindFootprintByReference(m.group(1))
            ref = fp.Reference()
            bb = fp.GetBoundingBox(False)
            # try positions around the footprint until the text box no longer overlaps any pad
            pads = [p.GetBoundingBox() for f in b.GetFootprints() for p in f.Pads()]
            cands = [(bb.GetCenter().x, bb.GetTop() - pcbnew.FromMM(1.2)),
                     (bb.GetCenter().x, bb.GetBottom() + pcbnew.FromMM(1.2)),
                     (bb.GetLeft() - pcbnew.FromMM(2.5), bb.GetCenter().y),
                     (bb.GetRight() + pcbnew.FromMM(2.5), bb.GetCenter().y)]
            for x, y in cands:
                ref.SetPosition(pcbnew.VECTOR2I(int(x), int(y)))
                tb = ref.GetBoundingBox()
                if not any(tb.Intersects(p) for p in pads):
                    break
            fixed.append(f'moved ref {m.group(1)}')
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save(pcb)
print(fixed)
