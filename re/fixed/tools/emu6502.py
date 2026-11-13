#!/usr/bin/env python3
"""Minimal NMOS 6502 interpreter (legal opcodes, binary-mode ADC/SBC) used ONLY to run Swinth's music player
code headlessly and log SID writes. Not a VICE substitute: no ROMs, no VIC/CIA."""
class CPU:
    def __init__(s, mem):
        s.m = mem; s.a = s.x = s.y = 0; s.sp = 0xFF; s.pc = 0
        s.c = s.z = s.i = s.d = s.v = s.n = 0
        s.writes = []   # hook: callable(addr,val) set externally
        s.on_write = None
        s.steps = 0
    def rd(s, a): return s.m[a & 0xFFFF]
    def wr(s, a, v):
        a &= 0xFFFF; v &= 0xFF
        s.m[a] = v
        if s.on_write: s.on_write(a, v)
    def rd16(s, a): return s.m[a & 0xFFFF] | (s.m[(a + 1) & 0xFFFF] << 8)
    def push(s, v): s.m[0x100 + s.sp] = v & 0xFF; s.sp = (s.sp - 1) & 0xFF
    def pull(s): s.sp = (s.sp + 1) & 0xFF; return s.m[0x100 + s.sp]
    def nz(s, v): s.z = 1 if (v & 0xFF) == 0 else 0; s.n = (v >> 7) & 1; return v & 0xFF
    def flags(s): return s.c | s.z << 1 | s.i << 2 | s.d << 3 | 0x30 | s.v << 6 | s.n << 7
    def setflags(s, p): s.c = p & 1; s.z = (p >> 1) & 1; s.i = (p >> 2) & 1; s.d = (p >> 3) & 1; s.v = (p >> 6) & 1; s.n = (p >> 7) & 1
    def adc(s, v):
        r = s.a + v + s.c
        s.v = 1 if (~(s.a ^ v) & (s.a ^ r) & 0x80) else 0
        s.c = 1 if r > 0xFF else 0
        s.a = s.nz(r)
    def sbc(s, v): s.adc(v ^ 0xFF)
    def cmp(s, r, v):
        t = r - v; s.c = 1 if t >= 0 else 0; s.nz(t)
    # effective address helpers return address
    def ea(s, mode):
        m = s.m
        if mode == 'zp': a = m[s.pc]; s.pc += 1; return a
        if mode == 'zpx': a = (m[s.pc] + s.x) & 0xFF; s.pc += 1; return a
        if mode == 'zpy': a = (m[s.pc] + s.y) & 0xFF; s.pc += 1; return a
        if mode == 'abs': a = m[s.pc] | m[s.pc + 1] << 8; s.pc += 2; return a
        if mode == 'absx': a = (m[s.pc] | m[s.pc + 1] << 8) + s.x; s.pc += 2; return a & 0xFFFF
        if mode == 'absy': a = (m[s.pc] | m[s.pc + 1] << 8) + s.y; s.pc += 2; return a & 0xFFFF
        if mode == 'indx':
            z = (m[s.pc] + s.x) & 0xFF; s.pc += 1; return m[z] | m[(z + 1) & 0xFF] << 8
        if mode == 'indy':
            z = m[s.pc]; s.pc += 1; return ((m[z] | m[(z + 1) & 0xFF] << 8) + s.y) & 0xFFFF
        raise Exception(mode)
    def branch(s, cond):
        o = s.m[s.pc]; s.pc += 1
        if cond: s.pc = (s.pc + (o ^ 128) - 128) & 0xFFFF
    def step(s):
        m = s.m; op = m[s.pc]; s.pc += 1; s.steps += 1
        t = OPS.get(op)
        if t is None: raise Exception('illegal opcode %02X at %04X' % (op, s.pc - 1))
        t(s)

OPS = {}
def reg(op, fn): OPS[op] = fn
MODES = {  # base offsets for the 'aaabbbcc' group encodings
}
def grp1(base, name):
    # ora and eor adc sta lda cmp sbc : cc=01
    modes = {0x09: 'imm', 0x05: 'zp', 0x15: 'zpx', 0x0D: 'abs', 0x1D: 'absx', 0x19: 'absy', 0x01: 'indx', 0x11: 'indy'}
    for off, md in modes.items():
        op = base | (off & 0x1F) if False else None
    return modes
G1 = {'ora': 0x00, 'and': 0x20, 'eor': 0x40, 'adc': 0x60, 'sta': 0x80, 'lda': 0xA0, 'cmp': 0xC0, 'sbc': 0xE0}
G1M = {0x09: 'imm', 0x05: 'zp', 0x15: 'zpx', 0x0D: 'abs', 0x1D: 'absx', 0x19: 'absy', 0x01: 'indx', 0x11: 'indy'}
def mk_g1(name, mode):
    def f(s):
        if mode == 'imm': v = s.m[s.pc]; s.pc += 1
        elif name == 'sta': a = s.ea(mode); s.wr(a, s.a); return
        else: v = s.rd(s.ea(mode))
        if name == 'ora': s.a = s.nz(s.a | v)
        elif name == 'and': s.a = s.nz(s.a & v)
        elif name == 'eor': s.a = s.nz(s.a ^ v)
        elif name == 'adc': s.adc(v)
        elif name == 'lda': s.a = s.nz(v)
        elif name == 'cmp': s.cmp(s.a, v)
        elif name == 'sbc': s.sbc(v)
    return f
for nm, b in G1.items():
    for off, md in G1M.items():
        if nm == 'sta' and md == 'imm': continue
        reg(b | off, mk_g1(nm, md))
# ldx/ldy/stx/sty/cpx/cpy
def ldr(r, mode):
    def f(s):
        if mode == 'imm': v = s.m[s.pc]; s.pc += 1
        else: v = s.rd(s.ea(mode))
        setattr(s, r, s.nz(v))
    return f
for op, md in ((0xA2, 'imm'), (0xA6, 'zp'), (0xB6, 'zpy'), (0xAE, 'abs'), (0xBE, 'absy')): reg(op, ldr('x', md))
for op, md in ((0xA0, 'imm'), (0xA4, 'zp'), (0xB4, 'zpx'), (0xAC, 'abs'), (0xBC, 'absx')): reg(op, ldr('y', md))
def str_(r, mode):
    def f(s): s.wr(s.ea(mode), getattr(s, r))
    return f
for op, md in ((0x86, 'zp'), (0x96, 'zpy'), (0x8E, 'abs')): reg(op, str_('x', md))
for op, md in ((0x84, 'zp'), (0x94, 'zpx'), (0x8C, 'abs')): reg(op, str_('y', md))
def cpr(r, mode):
    def f(s):
        if mode == 'imm': v = s.m[s.pc]; s.pc += 1
        else: v = s.rd(s.ea(mode))
        s.cmp(getattr(s, r), v)
    return f
for op, md in ((0xE0, 'imm'), (0xE4, 'zp'), (0xEC, 'abs')): reg(op, cpr('x', md))
for op, md in ((0xC0, 'imm'), (0xC4, 'zp'), (0xCC, 'abs')): reg(op, cpr('y', md))
# shifts / inc / dec
def rmw(kind, mode):
    def f(s):
        if mode == 'acc':
            v = s.a; r = ops(s, kind, v); s.a = r; return
        a = s.ea(mode); v = s.rd(a); s.wr(a, ops(s, kind, v))
    return f
def ops(s, kind, v):
    if kind == 'asl': s.c = v >> 7; return s.nz(v << 1)
    if kind == 'lsr': s.c = v & 1; return s.nz(v >> 1)
    if kind == 'rol': c = s.c; s.c = v >> 7; return s.nz((v << 1) | c)
    if kind == 'ror': c = s.c; s.c = v & 1; return s.nz((v >> 1) | c << 7)
    if kind == 'inc': return s.nz(v + 1)
    if kind == 'dec': return s.nz(v - 1)
for kind, b in (('asl', 0x00), ('rol', 0x20), ('lsr', 0x40), ('ror', 0x60)):
    reg(b | 0x0A, rmw(kind, 'acc'))
    for off, md in ((0x06, 'zp'), (0x16, 'zpx'), (0x0E, 'abs'), (0x1E, 'absx')): reg(b | off, rmw(kind, md))
for kind, b in (('dec', 0xC0), ('inc', 0xE0)):
    for off, md in ((0x06, 'zp'), (0x16, 'zpx'), (0x0E, 'abs'), (0x1E, 'absx')): reg(b | off, rmw(kind, md))
# BIT
def bit(mode):
    def f(s):
        v = s.rd(s.ea(mode)); s.z = 1 if (s.a & v) == 0 else 0; s.n = v >> 7; s.v = (v >> 6) & 1
    return f
reg(0x24, bit('zp')); reg(0x2C, bit('abs'))
# implied
def imp(fn):
    return fn
reg(0xAA, lambda s: setattr(s, 'x', s.nz(s.a))); reg(0xA8, lambda s: setattr(s, 'y', s.nz(s.a)))
reg(0x8A, lambda s: setattr(s, 'a', s.nz(s.x))); reg(0x98, lambda s: setattr(s, 'a', s.nz(s.y)))
reg(0xBA, lambda s: setattr(s, 'x', s.nz(s.sp))); reg(0x9A, lambda s: setattr(s, 'sp', s.x))
reg(0xE8, lambda s: setattr(s, 'x', s.nz(s.x + 1))); reg(0xC8, lambda s: setattr(s, 'y', s.nz(s.y + 1)))
reg(0xCA, lambda s: setattr(s, 'x', s.nz(s.x - 1))); reg(0x88, lambda s: setattr(s, 'y', s.nz(s.y - 1)))
reg(0x18, lambda s: setattr(s, 'c', 0)); reg(0x38, lambda s: setattr(s, 'c', 1))
reg(0x58, lambda s: setattr(s, 'i', 0)); reg(0x78, lambda s: setattr(s, 'i', 1))
reg(0xB8, lambda s: setattr(s, 'v', 0)); reg(0xD8, lambda s: setattr(s, 'd', 0)); reg(0xF8, lambda s: setattr(s, 'd', 1))
reg(0xEA, lambda s: None)
reg(0x48, lambda s: s.push(s.a)); reg(0x68, lambda s: setattr(s, 'a', s.nz(s.pull())))
reg(0x08, lambda s: s.push(s.flags())); reg(0x28, lambda s: s.setflags(s.pull()))
# branches
for op, fn in ((0x10, lambda s: not s.n), (0x30, lambda s: s.n), (0x50, lambda s: not s.v), (0x70, lambda s: s.v),
               (0x90, lambda s: not s.c), (0xB0, lambda s: s.c), (0xD0, lambda s: not s.z), (0xF0, lambda s: s.z)):
    reg(op, (lambda fn: lambda s: s.branch(fn(s)))(fn))
def jmp_abs(s): s.pc = s.m[s.pc] | s.m[s.pc + 1] << 8
def jmp_ind(s):
    a = s.m[s.pc] | s.m[s.pc + 1] << 8
    s.pc = s.m[a] | s.m[(a & 0xFF00) | ((a + 1) & 0xFF)] << 8
def jsr(s):
    t = s.m[s.pc] | s.m[s.pc + 1] << 8; r = s.pc + 1
    s.push(r >> 8); s.push(r & 0xFF); s.pc = t
def rts(s):
    lo = s.pull(); hi = s.pull(); s.pc = ((hi << 8 | lo) + 1) & 0xFFFF
def rti(s):
    s.setflags(s.pull()); lo = s.pull(); hi = s.pull(); s.pc = hi << 8 | lo
reg(0x4C, jmp_abs); reg(0x6C, jmp_ind); reg(0x20, jsr); reg(0x60, rts); reg(0x40, rti)
