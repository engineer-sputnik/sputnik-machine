"""Reference semantics of the WM executor (bit-exact with hardware).

This module is the definition of the machine: the HDL must agree with it.
Slots are 20-bit two's complement; the map is 15 rows x 48 columns of solid
bits, loaded from the same .mem file the hardware uses.
"""
from . import wm_isa as I

NSLOT = 64
W = 20
MASK = (1 << W) - 1


def sext(v):
    v &= MASK
    return v - (1 << W) if v & (1 << (W - 1)) else v


class Machine:
    def __init__(self, rom, map_rows, nrows=15):
        self.rom = rom
        self.map = map_rows
        self.nrows = nrows
        self.slots = [0] * NSLOT

    def reset(self):
        """Cold start: the machine zeroes the slot file and raises `cold`
        for the first frame (initialisation lives in the program)."""
        self.slots = [0] * NSLOT
        self.slots[I.ABI["cold"]] = 1

    def tscol(self, cy, cx):
        if not (0 <= cy < self.nrows):
            return 0
        row = self.map[cy]
        if not (0 <= cx < 48):
            return 0
        return (row >> cx) & 1

    def run_frame(self, max_cycles=200000):
        pc = 0
        cycles = 0
        while cycles < max_cycles:
            cycles += 1
            w = self.rom[pc] if pc < len(self.rom) else I.encode(I.HALT)
            op, dst, a, imm = I.decode(w)
            pc = (pc + 1) & 0x7FF
            if op == I.NOP:
                pass
            elif op == I.SETI:
                self.slots[dst] = sext(imm)
            elif op == I.MOV:
                self.slots[dst] = self.slots[a]
            elif op == I.ADD:
                self.slots[dst] = sext(self.slots[a] + I.sext20(imm))
            elif op == I.ADDR:
                self.slots[dst] = sext(self.slots[a] + self.slots[imm & 0x3F])
            elif op == I.SUB:
                self.slots[dst] = sext(self.slots[a] - I.sext20(imm))
            elif op == I.SUBR:
                self.slots[dst] = sext(self.slots[a] - self.slots[imm & 0x3F])
            elif op == I.SRA:
                self.slots[dst] = sext(self.slots[a] >> (imm & 0x1F))
            elif op == I.TSOL:
                cx = self.slots[a]          # a = column index
                cy = self.slots[imm & 0x3F]  # b = row index
                self.slots[dst] = sext(self.tscol(cy, cx))
            elif op == I.JMP:
                pc = imm & 0x7FF
            elif op == I.JZR:
                if self.slots[a] == 0:
                    pc = imm & 0x7FF
            elif op == I.JNZR:
                if self.slots[a] != 0:
                    pc = imm & 0x7FF
            elif op == I.ANDR:
                self.slots[dst] = sext(self.slots[a] & self.slots[imm & 0x3F])
            elif op == I.ORR:
                self.slots[dst] = sext(self.slots[a] | self.slots[imm & 0x3F])
            elif op == I.SLT:
                self.slots[dst] = 1 if self.slots[a] < self.slots[imm & 0x3F] else 0
            elif op == I.HALT:
                return cycles      # `cold` is cleared by the program itself
            else:
                raise ValueError(f"bad op {op}")
        raise RuntimeError("frame did not halt")
