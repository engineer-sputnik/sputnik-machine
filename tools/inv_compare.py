#!/usr/bin/env python3
"""Compare two placed builds: cell->BEL placement maps and fmax."""
import json

def belmap(path):
    d = json.load(open(path))
    out = {}
    for mod in d['modules'].values():
        for name, cell in mod.get('cells', {}).items():
            out[name] = cell.get('attributes', {}).get('NEXTPNR_BEL', '')
    return out

def fmax(path):
    d = json.load(open(path))
    return {k: round(v['achieved'], 2) for k, v in d.get('fmax', {}).items()}

a, b = belmap('/tmp/rominv/a.pnr.json'), belmap('/tmp/rominv/b.pnr.json')
same = a == b
print(f"cells: {len(a)} vs {len(b)}; placement maps identical: {same}")
if not same:
    diff = [(k, a.get(k), b.get(k)) for k in a if a.get(k) != b.get(k)][:5]
    print("first placement differences:", diff)
print("fmax A:", fmax('/tmp/rominv/a.report.json'))
print("fmax B:", fmax('/tmp/rominv/b.report.json'))
raise SystemExit(0 if same else 1)
