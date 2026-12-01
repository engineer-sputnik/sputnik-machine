"""Directed semantics test program: every WM opcode, jumps, NOP, HALT.

The program writes its results into slots 0..24; the test compares the whole
slot file between the reference model and each HDL executor, so a mismatch in
any opcode shows up as a specific slot difference.
"""
from .. import wm_isa as I


def build(m):
    m.label("start")
    # SETI: positive, negative, boundary
    m.seti("r_pos", 1234)
    m.seti("r_neg", -1)
    m.seti("r_min", -524288)          # most negative 20-bit value
    m.seti("r_max", 524287)

    # MOV
    m.mov("r_mov", "r_pos")

    # ADD/SUB with immediates (signed)
    m.add("r_add", "r_pos", -34)      # 1200
    m.sub("r_sub", "r_pos", -34)      # 1268
    m.add("r_oval", "r_max", 1)       # wraps: -524288

    # ADDR / SUBR with slots
    m.addr("r_addr", "r_pos", "r_neg")   # 1233
    m.subr("r_subr", "r_pos", "r_neg")   # 1235

    # SRA arithmetic (negative operand)
    m.sra("r_sra_p", "r_pos", 3)      # 154
    m.seti("r_t4", -64)
    m.sra("r_sra_n", "r_t4", 2)       # -16

    # ANDR/ORR on a mixed pattern
    m.seti("r_t5", 524287)            # all ones (20-bit)
    m.seti("r_t6", 43690)             # 0xAAAAA
    m.andr("r_and", "r_t5", "r_t6")
    m.orr("r_or", "r_t5", "r_t6")

    # SLT signed comparisons
    m.slt("r_slt_a", "r_neg", "r_pos")   # -1 < 1234 -> 1
    m.slt("r_slt_b", "r_pos", "r_neg")   # 0
    m.slt("r_slt_c", "r_neg", "r_neg")   # 0

    # TSOL: solid ground (col 2,row 13), empty (col 2,row 0), out of range
    m.seti("r_t7", 2)
    m.seti("r_t8", 13)
    m.seti("r_t9", 0)
    m.tsol("r_tsol_1", "r_t7", "r_t8")   # col 2, row 13 -> solid
    m.tsol("r_tsol_0", "r_t7", "r_t9")   # row 0 -> empty
    m.seti("r_t10", 200)
    m.tsol("r_tsol_x", "r_t10", "r_t8")  # col out of range -> 0

    # jumps: taken / not taken, and NOP between them
    m.seti("r_zero", 0)
    m.jz("r_zero", "jz_taken")
    m.seti("r_bad1", 1)
    m.label("jz_taken")
    m.jnz("r_zero", "jnz_not_taken")
    m.seti("r_ok1", 7)
    m.label("jnz_not_taken")
    m.jnz("r_pos", "jnz_taken")
    m.seti("r_bad2", 1)
    m.label("jnz_taken")
    m.jmp("after_nop")
    m.seti("r_bad3", 1)
    m.label("after_nop")
    m.emit(I.NOP)
    m.seti("r_ok2", 9)

    m.seti("cold", 0)                 # program owns initialisation state

    # publish-friendly views (ABI slots) so the same program also works
    # when only the ABI outputs are visible
    m.mov("x", "r_add")
    m.mov("y", "r_sub")
    m.mov("vx", "r_sra_n")
    m.mov("vy", "r_slt_a")
    m.seti("ground", 1)
    m.seti("cam", 321)
    m.seti("dead", 0)
    m.seti("airj", 1)
    m.halt()
