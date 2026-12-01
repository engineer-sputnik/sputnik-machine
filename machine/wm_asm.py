"""WM program builder: named slots, labels, Python-level macros.

The builder is the "compiler". It is deliberately dumb: every emitted op is a
whole word, slots are addressed by name, and repeated code (like calling the
collision macro twice) is simply expanded. ROM space is free; agent effort is
not.
"""
from . import wm_isa as I


class Asm:
    def __init__(self, abi=None):
        self.code = []          # list of [op, dst, a, imm_or_label]
        self.labels = {}
        self.slots = {}
        self.next_free = 0
        if abi:                 # fixed ABI: indices are part of the machine
            for name, idx in abi.items():
                self.slots[name] = idx
            self.next_free = max(abi.values()) + 1

    # ---- slots -------------------------------------------------------
    def s(self, name):
        if name not in self.slots:
            if self.next_free >= 64:
                raise ValueError("slot file full (64)")
            self.slots[name] = self.next_free
            self.next_free += 1
        return self.slots[name]

    # ---- labels ------------------------------------------------------
    def label(self, name):
        if name in self.labels:
            raise ValueError(f"duplicate label {name}")
        self.labels[name] = len(self.code)
        return name

    # ---- raw emit ----------------------------------------------------
    def emit(self, op, dst=None, a=None, imm=0):
        d = 0 if dst is None else (dst if isinstance(dst, int) else self.s(dst))
        aa = 0 if a is None else (a if isinstance(a, int) else self.s(a))
        self.code.append([op, d, aa, imm])

    def imm(self, op, dst, a, imm):
        self.emit(op, dst, a, imm & I.MASK20)

    def lab(self, op, a, label):
        self.emit(op, None, a, label)          # label resolved at link

    # ---- convenience ops --------------------------------------------
    def seti(self, dst, v):      self.imm(I.SETI, dst, None, v)
    def mov(self, dst, a):       self.emit(I.MOV, dst, a)
    def add(self, dst, a, v):    self.imm(I.ADD, dst, a, v)
    def addr(self, dst, a, b):   self.emit(I.ADDR, dst, a, (b if isinstance(b, int) else self.s(b)))
    def sub(self, dst, a, v):    self.imm(I.SUB, dst, a, v)
    def subr(self, dst, a, b):   self.emit(I.SUBR, dst, a, (b if isinstance(b, int) else self.s(b)))
    def sra(self, dst, a, n):    self.imm(I.SRA, dst, a, n)
    def tsol(self, dst, x, y):   self.emit(I.TSOL, dst, x, (y if isinstance(y, int) else self.s(y)))
    def andr(self, dst, a, b):   self.emit(I.ANDR, dst, a, (b if isinstance(b, int) else self.s(b)))
    def orr(self, dst, a, b):    self.emit(I.ORR, dst, a, (b if isinstance(b, int) else self.s(b)))
    def slt(self, dst, a, b):    self.emit(I.SLT, dst, a, (b if isinstance(b, int) else self.s(b)))
    def jmp(self, label):        self.lab(I.JMP, None, label)
    def jz(self, a, label):      self.lab(I.JZR, a, label)
    def jnz(self, a, label):     self.lab(I.JNZR, a, label)
    def halt(self):              self.emit(I.HALT)

    # ---- link --------------------------------------------------------
    def link(self):
        out = []
        for op, dst, a, imm in self.code:
            if isinstance(imm, str):
                if imm not in self.labels:
                    raise ValueError(f"undefined label {imm}")
                val = self.labels[imm]
            else:
                val = imm
            out.append(I.encode(op, dst, a, val))
        return out

    def rom_hex(self):
        return [f"{(w >> 16) & 0xFFFFF:05x}{w & 0xFFFF:04x}"
                for w in self.link()]
