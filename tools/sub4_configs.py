#!/usr/bin/env python3
"""EXP-0046: the four verification configurations, taken from the previous experiments'
builders (nothing new is computed here): reachability on a random graph (EXP-0030),
sort-particle motion (EXP-0024 'up'), threshold stability on a random graph (EXP-0031),
4-bit adder with carry via dual possibilities + threshold stability (EXP-0032)."""
import sys, random
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tools"))
from substrate.sub4_model import C_grid
from s4_fpga import config_bytes, cfgsum, export_config
from sub3_generality import reach_tables
from sub4_exp0030_geometry import random_graph
from sub3_exp0024_sort_transfer import up as sort_up, field as sort_field
from sub4_exp0031_stability import tables as stab_tables, random_instance
from sub4_exp0032_possibilities import adder_build

def cfg_reach(seed):
    rng = random.Random(seed)
    P, T = reach_tables()
    C = random_graph(rng, paired=rng.random() < 0.5)
    obst = {i for i in range(64) if rng.random() < 0.3}
    free = [i for i in range(64) if i not in obst]
    a, b = rng.sample(free, 2)
    S = [0] * 64
    for i in obst: S[i] = 1
    S[a] = 2; S[b] = 4
    return P, T, C, S

def cfg_sort(p3=27, ones=(40, 9)):
    P, T = sort_up()
    return P, T, C_grid(), sort_field(p3, list(ones))

def cfg_stab(seed):
    rng = random.Random(seed)
    P, T = stab_tables()
    C, S, req, present = random_instance(rng)
    return P, T, C, S

def cfg_adder(a, b, cin):
    return adder_build(a, b, cin)[:4]

def pack(name, P, T, C, S, out_dir=None):
    cb = config_bytes(P, T, C, S)
    d = export_config(P, T, C, S, out_dir) if out_dir else None
    return dict(name=name, P=P, T=T, C=C, S=S, cb=cb, sum=cfgsum(cb), dir=d)

def build_all(out_root):
    out_root = Path(out_root)
    return {
        "sort": pack("sort", *cfg_sort(), out_root / "sort"),
        "reach": pack("reach", *cfg_reach(11), out_root / "reach"),
        "stab": pack("stab", *cfg_stab(31), out_root / "stab"),
        "adder": pack("adder", *cfg_adder(9, 6, 1), out_root / "adder_9_6_1"),
    }
