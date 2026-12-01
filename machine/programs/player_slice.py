"""Player-slice behaviour as WM microcode.

This file is the whole game program for the existing slice (player physics +
tile collision + camera), written against game/oracle.py semantics. Change the
behaviour here; nothing else (no HDL, no timing, no CDC) moves.

Everything is macro-expanded: ROM space is free, agent attention is not.
"""

# --- oracle constants (game/oracle.py) ---
AIR_JUMPS = 1              # game/oracle.py AIR_JUMPS
RUN = 3 * 256              # E-C/1
JUMP = -8 * 256            # E-C/2
GRAV = 256 // 4
MAXF = 6 * 256             # unchanged
PW = 12 * 256
PH = 14 * 256
WORLD_W = 48 * 16 * 256
WORLD_H = 15 * 16 * 256
VIEW_W = 320
X_INIT = 2 * 16 * 256
Y_INIT = 13 * 16 * 256 - 14 * 256

CONSTS = {
    "zero": 0, "c256": 256, "c3071": PW - 1, "c3583": PH - 1,
    "c14": 14, "c196608": WORLD_W, "c61440": WORLD_H, "c448": WORLD_W // 256 - VIEW_W,
    "c1536": MAXF, "c160": VIEW_W // 2,
}


def collides(m, px, px2, py, py2, tag):
    """c <- _collides(px,py) of the oracle for box [px, px2] x [py, py2]."""
    m.seti("oob", 0)
    m.slt("t0", px, "zero")
    m.jz("t0", f"{tag}_o2")
    m.seti("oob", 1)
    m.label(f"{tag}_o2")
    m.slt("t1", px2, "c196608")
    m.jnz("t1", f"{tag}_o3")
    m.seti("oob", 1)
    m.label(f"{tag}_o3")
    m.slt("t2", py, "zero")
    m.jz("t2", f"{tag}_tc")
    m.seti("oob", 1)
    m.label(f"{tag}_tc")
    m.sra("cl", px, 12)
    m.sra("cr", px2, 12)
    m.sra("ct", py, 12)
    m.sra("cb", py2, 12)
    m.slt("t3", "c14", "cb")
    m.jz("t3", f"{tag}_cbk")
    m.mov("cb", "c14")
    m.label(f"{tag}_cbk")
    m.slt("t4", "c14", "ct")          # below the map: no tile tests
    m.jnz("t4", f"{tag}_below")
    m.tsol("s0", "cl", "ct")
    m.tsol("s1", "cr", "ct")
    m.tsol("s2", "cl", "cb")
    m.tsol("s3", "cr", "cb")
    m.orr("s0", "s0", "s1")
    m.orr("s2", "s2", "s3")
    m.orr("s0", "s0", "s2")
    m.orr("c", "s0", "oob")
    m.jmp(f"{tag}_end")
    m.label(f"{tag}_below")
    m.mov("c", "oob")
    m.label(f"{tag}_end")


def move(m, coord, coord2, delta, axis, tag):
    """_move() of the oracle along one axis (1-pixel steps, <=6 px/frame)."""
    hit = "hitx" if axis == "x" else "hity"
    m.seti(hit, 0)
    m.slt("neg", delta, "zero")
    m.jz("neg", f"{tag}_pos")
    m.subr("rem", "zero", delta)
    m.jmp(f"{tag}_loop")
    m.label(f"{tag}_pos")
    m.mov("rem", delta)
    m.label(f"{tag}_loop")
    m.jz("rem", f"{tag}_done")
    m.mov("step", "rem")
    m.slt("t7", "rem", "c256")
    m.jnz("t7", f"{tag}_stepok")
    m.seti("step", 256)
    m.label(f"{tag}_stepok")
    m.jz("neg", f"{tag}_fwd")
    m.subr("cand", coord, "step")
    m.jmp(f"{tag}_have")
    m.label(f"{tag}_fwd")
    m.addr("cand", coord, "step")
    m.label(f"{tag}_have")
    if axis == "x":
        m.addr("cand2", "cand", "c3071")
        collides(m, "cand", "cand2", "y", "y_ph", f"{tag}_col")
    else:
        m.addr("cand2", "cand", "c3583")
        collides(m, "x", "x_pw", "cand", "cand2", f"{tag}_col")
    m.jz("c", f"{tag}_free")
    m.seti(hit, 1)
    m.jmp(f"{tag}_done")
    m.label(f"{tag}_free")
    m.mov(coord, "cand")
    m.mov(coord2, "cand2")
    m.subr("rem", "rem", "step")
    m.jmp(f"{tag}_loop")
    m.label(f"{tag}_done")


def build(m):
    """Full per-frame program: constants + one oracle step; state init once."""
    for name, v in CONSTS.items():
        m.seti(name, v)
    # `cold` is written by the machine (1 during the first frame, then 0):
    # initialisation is a program property, not a hardware reset property.
    m.jnz("cold", "init")
    m.jmp("main")
    m.label("init")
    m.seti("x", X_INIT)
    m.seti("y", Y_INIT)
    m.seti("x_pw", X_INIT + PW - 1)
    m.seti("y_ph", Y_INIT + PH - 1)
    m.seti("vx", 0)
    m.seti("vy", 0)
    m.seti("ground", 1)
    m.seti("airj", AIR_JUMPS)
    m.seti("cam", 0)
    m.seti("cold", 0)          # initialisation is owned by the program
    m.label("main")
    # vx_n = (right ? RUN : 0) - (left ? RUN : 0)
    m.seti("vx_n", 0)
    m.jz("in_right", "m_skipr")
    m.seti("vx_n", RUN)
    m.label("m_skipr")
    m.jz("in_left", "m_skipl")
    m.sub("vx_n", "vx_n", RUN)
    m.label("m_skipl")

    # vy_n = clamp(jump-time velocity + GRAV, MAXF)
    # change E-C/3: double jump — one extra jump while airborne (AIR_JUMPS=1)
    m.mov("vyb", "vy")
    m.jz("in_jump", "m_noj")
    m.jnz("ground", "m_gjump")
    m.jz("airj", "m_noj")
    m.seti("vyb", JUMP)          # air jump
    m.seti("airj", 0)
    m.jmp("m_noj")
    m.label("m_gjump")
    m.seti("vyb", JUMP)          # ground jump, air jump restored
    m.seti("airj", 1)
    m.label("m_noj")
    m.add("vy_n", "vyb", GRAV)
    m.slt("t5", "c1536", "vy_n")
    m.jz("t5", "m_noclamp")
    m.seti("vy_n", MAXF)
    m.label("m_noclamp")

    move(m, "x", "x_pw", "vx_n", "x", "mvh")
    move(m, "y", "y_ph", "vy_n", "y", "mvv")

    # vx = hit_x ? 0 : vx_n ; vy = hit_y ? 0 : vy_n
    m.mov("vx", "vx_n")
    m.jz("hitx", "m_vxo")
    m.seti("vx", 0)
    m.label("m_vxo")
    m.mov("vy", "vy_n")
    m.jz("hity", "m_vyo")
    m.seti("vy", 0)
    m.label("m_vyo")

    # on_ground = hit_y && vy_n > 0
    m.seti("ground", 0)
    m.jz("hity", "m_gok")
    m.slt("t6", "zero", "vy_n")
    m.jz("t6", "m_gok")
    m.seti("ground", 1)
    m.label("m_gok")

    # camera = clamp(x>>8 - 160, 0, 448)
    m.sra("t2", "x", 8)
    m.sub("t3", "t2", VIEW_W // 2)
    m.slt("t4", "t3", "zero")
    m.jz("t4", "m_cpos")
    m.seti("t3", 0)
    m.label("m_cpos")
    m.slt("t5", "c448", "t3")
    m.jz("t5", "m_cok")
    m.mov("t3", "c448")
    m.label("m_cok")
    m.mov("cam", "t3")

    # landing restores the air jump (change E-C/3)
    m.jz("hity", "m_airk")
    m.slt("t8", "zero", "vy_n")
    m.jz("t8", "m_airk")
    m.seti("airj", 1)
    m.label("m_airk")

    # dead = y > WORLD_H
    m.slt("t6", "c61440", "y")
    m.mov("dead", "t6")

    m.halt()
