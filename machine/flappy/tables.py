"""EXP-0043: materialise the reviewer's game tables as DATA (formulas define content,
not HDL logic). E,V,M,W,A,K,I. Independent of any implementation."""
from pathlib import Path

OUT = Path("artifacts/flappy")
GAPS = [72, 104, 88]
KIND_GAP = {1: 72, 2: 104, 3: 88}


def E_table():
    return [0, 1, 0, 0]                      # addr 2*held+b


def V_table():
    t = []
    for v in range(32):
        t.append(min(16, v + 1))             # e=0
        t.append(2)                          # e=1
    return t                                 # addr 2*v+e


# EXP-0044: Sputnik's Gravity Flip — ONLY the content of V changes (addr 2*v+e).
# 64 words in address order, verbatim as given by the reviewer.
V_GRAVITY_FLIP = [
    0x02, 0x0c, 0x02, 0x0c, 0x02, 0x0c, 0x02, 0x0c,
    0x03, 0x0c, 0x04, 0x0c, 0x05, 0x0c, 0x06, 0x0c,
    0x09, 0x04, 0x0a, 0x04, 0x0b, 0x04, 0x0c, 0x04,
    0x0d, 0x04, 0x0e, 0x04, 0x0e, 0x04, 0x0e, 0x04,
    0x0e, 0x04, 0x0e, 0x04, 0x0e, 0x04, 0x0e, 0x04,
    0x0e, 0x04, 0x0e, 0x04, 0x0e, 0x04, 0x0e, 0x04,
    0x0e, 0x04, 0x0e, 0x04, 0x0e, 0x04, 0x0e, 0x04,
    0x0e, 0x04, 0x0e, 0x04, 0x0e, 0x04, 0x0e, 0x04,
]
assert len(V_GRAVITY_FLIP) == 64


# EXP-0045: Gravity Flip Inertia — reviewer's V table, verbatim (addr 2*v+e), data only.
V_GRAVITY_FLIP_INERTIA = [
    0x00, 0x09, 0x00, 0x09, 0x01, 0x09, 0x02, 0x02, 0x03, 0x03, 0x04, 0x04, 0x05, 0x05, 0x06, 0x06,
    0x09, 0x07, 0x0a, 0x0a, 0x0b, 0x0b, 0x0c, 0x0c, 0x0d, 0x0d, 0x0e, 0x0e, 0x0f, 0x07, 0x10, 0x07,
    0x10, 0x07, 0x10, 0x07, 0x10, 0x07, 0x10, 0x07, 0x10, 0x07, 0x10, 0x07, 0x10, 0x07, 0x10, 0x07,
    0x10, 0x07, 0x10, 0x07, 0x10, 0x07, 0x10, 0x07, 0x10, 0x07, 0x10, 0x07, 0x10, 0x07, 0x10, 0x07,
]
assert len(V_GRAVITY_FLIP_INERTIA) == 64


def write_variant(out_dir, V):
    """Variant = Flappy 20 Hz tables with ONLY V replaced (data, no HDL change)."""
    import shutil
    src = Path("artifacts/flappy20")
    dst = Path(out_dir); dst.mkdir(parents=True, exist_ok=True)
    for f in ("E.mem", "M.mem", "A.mem", "K.mem", "I.mem", "W.mem"):
        shutil.copy(src / f, dst / f)
    (dst / "V.mem").write_text("\n".join(f"{v:02x}" for v in V) + "\n")
    return dst


def M_table():
    t = []
    for y in range(256):
        for vn in range(32):
            z = y + vn - 8
            cl = max(0, min(228, z))
            bit8 = 1 if (z <= 0 or z >= 228 or vn > 16) else 0
            t.append((bit8 << 8) | cl)
    return t                                 # addr 32*y+vn, 9-bit


def obstacles_at(q):
    """visible obstacles (k>=1, appeared q>=96k, x<320, x+24>0); up to two."""
    vis = []
    for k in range(1, 5):
        if q < 96 * k:
            continue
        x = 320 - 2 * (q - 96 * k)
        if x < 320 and x + 24 > 0:
            x0, x1 = max(0, x), min(320, x + 24)
            gap = GAPS[(k - 1) % 3]
            vis.append((x0, x1, gap, k))
    return vis[:2]


def W_entry(q):
    nxt = 192 if q == 479 else q + 1
    vis = obstacles_at(q)
    kind = 0
    for (x0, x1, gap, k) in vis:
        if x0 < 92 and x1 > 80:              # intersects character [80,92]
            kind = {72: 1, 104: 2, 88: 3}[gap]
    event = 1 if q in (228, 324, 420) else 0
    o = [(0, 0, 0), (0, 0, 0)]
    for i, (x0, x1, gap, k) in enumerate(vis):
        o[i] = (x0, x1, gap)
    return nxt, kind, event, o


def W_table():
    return [W_entry(q) for q in range(480)]


def A_table():
    t = []
    for kind in range(4):
        for yn in range(256):
            ok = 0 < yn < 228
            if kind != 0:
                g = KIND_GAP[kind]
                ok = ok and yn >= g and yn + 12 <= g + 72
            t.append(1 if ok else 0)
    return t                                 # addr 256*kind+yn


def K_table():
    return [0, 8, 4, 4, 0, 8, 4, 4, 5, 5, 5, 5, 2, 2, 2, 2]   # addr 8*dead+4*e+2*coll+event


def I_table():
    return [b + c for b in range(256) for c in (0, 1)]        # addr 2*byte+carry, 9-bit


def pack_W(entry):
    nxt, kind, event, o = entry
    w = nxt & 0x1FF
    w |= (kind & 3) << 9
    w |= (event & 1) << 11
    w |= (o[0][0] & 0x1FF) << 12
    w |= (o[0][1] & 0x1FF) << 21
    w |= (o[0][2] & 0xFF) << 30
    w |= (o[1][0] & 0x1FF) << 38
    w |= (o[1][1] & 0x1FF) << 47
    w |= (o[1][2] & 0xFF) << 56
    return w


def write_all():
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "E.mem").write_text("\n".join(f"{v:x}" for v in E_table()) + "\n")
    (OUT / "V.mem").write_text("\n".join(f"{v:02x}" for v in V_table()) + "\n")
    (OUT / "M.mem").write_text("\n".join(f"{v:03x}" for v in M_table()) + "\n")
    W = W_table() + [W_entry(0)] * 32        # round ROM to 512
    (OUT / "W.mem").write_text("\n".join(f"{pack_W(e):016x}" for e in W) + "\n")
    (OUT / "A.mem").write_text("\n".join(f"{v:x}" for v in A_table()) + "\n")
    (OUT / "K.mem").write_text("\n".join(f"{v:x}" for v in K_table()) + "\n")
    (OUT / "I.mem").write_text("\n".join(f"{v:03x}" for v in I_table()) + "\n")
    return OUT


if __name__ == "__main__":
    p = write_all()
    print("tables written to", p)
