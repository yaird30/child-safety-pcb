#!/bin/bash
# Full rebuild of the KiCad project from design.py (run from Git Bash):
#   schematic -> ERC -> netlist -> placed board -> Freerouting -> fixups -> DRC -> JLCPCB files
# WARNING: this regenerates child_safety.kicad_sch / .kicad_pcb and overwrites manual edits made in KiCad.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
P="$(cygpath -m "$HERE/..")"
# Freerouting cannot open paths with Hebrew characters, so temporary files go to an ASCII temp folder
W="$(cygpath -m "$LOCALAPPDATA/Temp/child_safety_build")"; mkdir -p "$W/route"
K="/c/Program Files/KiCad/10.0/bin"
cd "$HERE"
python -I gen_sch.py "$P"
"$K/kicad-cli.exe" sch erc --severity-all -o "$P/erc.rpt" "$P/child_safety.kicad_sch" | tail -1
"$K/kicad-cli.exe" sch export netlist --format kicadsexpr -o "$W/net.net" "$P/child_safety.kicad_sch" >/dev/null
"$K/python.exe" gen_pcb.py "$P" "$W/net.net"
"$K/python.exe" route.py "$P/child_safety.kicad_pcb" "$W/route" ${1:-30} | grep -E "final score|tracks"
"$K/kicad-cli.exe" pcb drc --severity-all --schematic-parity -o "$P/drc.rpt" "$P/child_safety.kicad_pcb" >/dev/null || true
"$K/python.exe" fixups.py "$P/child_safety.kicad_pcb" "$P/drc.rpt"
"$K/python.exe" center.py "$P/child_safety.kicad_pcb"
"$K/kicad-cli.exe" pcb drc --severity-all --schematic-parity -o "$P/drc.rpt" "$P/child_safety.kicad_pcb" | tail -3
"$K/kicad-cli.exe" sch export pdf -o "$P/child_safety_schematic.pdf" "$P/child_safety.kicad_sch" >/dev/null
python -I fab.py "$P"
