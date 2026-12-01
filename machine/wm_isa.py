"""WM (wide-microcode machine) — instruction set, shared by compiler and model.

Design rule (D-0014): optimise the *agent's* cost, not the silicon's.
  * one micro-op per 36-bit word in BRAM, no bit-packing gymnastics, no decoder;
  * every value is a named slot in a 64 x 20-bit slot file (no register
    allocation, no accumulator juggling, no SSA reasoning);
  * the map is data (TSOL reads a map ROM), so geometry changes are data;
  * the executor is frozen: game changes never touch HDL, timing or CDC.

Word layout (36 bits): op[35:32] dst[31:26] a[25:20] imm[19:0]
"""

NOP = 0    # -
SETI = 1   # dst <- sext(imm[19:0])
MOV = 2    # dst <- slot[a]
ADD = 3    # dst <- slot[a] + sext(imm)
ADDR = 4   # dst <- slot[a] + slot[b]        (b taken from imm[5:0])
SUB = 5    # dst <- slot[a] - sext(imm)
SUBR = 6   # dst <- slot[a] - slot[b]
SRA = 7    # dst <- slot[a] >> imm[4:0]      (arithmetic)
TSOL = 8   # dst <- map_solid(col=slot[a], row=slot[b])
JMP = 9    # pc <- imm[10:0]
JZR = 10   # if slot[a] == 0: pc <- imm[10:0]
JNZR = 11  # if slot[a] != 0: pc <- imm[10:0]
ANDR = 12  # dst <- slot[a] & slot[b]
ORR = 13   # dst <- slot[a] | slot[b]
SLT = 14   # dst <- (slot[a] < slot[b]) ? 1 : 0   (signed)
HALT = 15  # stop this frame

NAMES = {NOP: "NOP", SETI: "SETI", MOV: "MOV", ADD: "ADD", ADDR: "ADDR",
         SUB: "SUB", SUBR: "SUBR", SRA: "SRA", TSOL: "TSOL", JMP: "JMP",
         JZR: "JZR", JNZR: "JNZR", ANDR: "ANDR", ORR: "ORR", SLT: "SLT",
         HALT: "HALT"}

IMM20 = 1 << 19     # sign bit of the 20-bit immediate / word range
MASK20 = (1 << 20) - 1


def sext20(v):
    v &= MASK20
    return v - (1 << 20) if v & IMM20 else v


def encode(op, dst=0, a=0, imm=0):
    return (((op & 0xF) << 32) | ((dst & 0x3F) << 26)
            | ((a & 0x3F) << 20) | (imm & MASK20))


def decode(w):
    return ((w >> 32) & 0xF, (w >> 26) & 0x3F, (w >> 20) & 0x3F, w & MASK20)


# ---------------------------------------------------------------- ABI
# Fixed slot addresses: the executor hardcodes these numbers, so the hardware
# never depends on the order in which a program first mentions a name.
# Programs may only use indices >= ABI_SIZE for temporaries.
ABI = {
    "x": 0, "y": 1, "x_pw": 2, "y_ph": 3,
    "vx": 4, "vy": 5, "ground": 6, "cam": 7, "dead": 8, "airj": 9,
    "in_left": 10, "in_right": 11, "in_jump": 12, "cold": 13,
    "score": 14, "coins": 15,
}
ABI_SIZE = 16
