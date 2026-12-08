#!/usr/bin/env python3
"""Vector generator for the systolic testbenches (Titus, from docs/spec.md; no RTL is read).

usage: gen.py <set> <outdir>
Sets: lin (L1..L4, AT1, AT3-lin), hex (H1..H4, AT2, AT3-hex), die (S1), at4lin, at4hex, cell (C1, C2)

Vector line = whitespace-separated hex fields (see tb/*/tb.sv for the reader):
  linear: rst a_in x_in y_in  chk  y_out x_out  [ra rb rc]*W            (cell 1..W)
  hex   : rst a_in b_in c_in  chk  cmask c_out a_out b_out  [ra rb rc]*(W1*W2)   (cell (u,v), u major)
  chk bit0 = check pins (all), bit1 = check every cell register, bit2 = check only y_out / only the lanes in cmask.
  A line with rst=1 expects every register and pin to be 0 after the edge (spec 5).
A line starting with '#' is a comment the testbench prints (problem headers). Edge numbers: spec 4.2.
"""
import os
import random
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from model import LinProblem, HexProblem, rand_lin, rand_hex, w16  # noqa: E402

M8, M16 = 0xFF, 0xFFFF


def pack(vals, bits):
    r = 0
    for n, v in enumerate(vals):
        r |= (v & ((1 << bits) - 1)) << (bits * n)
    return r


class Out:
    def __init__(self, path):
        self.f = open(path, "w")
        self.lines = 0

    def put(self, *fields):
        self.f.write(" ".join(f if isinstance(f, str) else format(f, "x") for f in fields) + "\n")
        self.lines += 1

    def note(self, s):
        self.f.write("# " + s + "\n")

    def close(self):
        self.f.close()


# ---------------------------------------------------------------- linear writers
def lin_edge(o, P, t, rst=0, ins=None, regs=True, pins=True, only_y=False):
    W = P.W
    a_in, x_in, y_in = ins if ins is not None else (P.a_in[t], P.x_in[t], P.y_in[t])
    chk = (1 if pins else 0) | (2 if regs else 0) | (4 if only_y else 0)
    r = P.regs[t]
    f = [rst, pack(a_in, 8), x_in & M8, y_in & M16, chk, r[1][2] & M16, r[W][1] & M8]
    for k in range(1, W + 1):
        f += [r[k][0] & M8, r[k][1] & M8, r[k][2] & M16]
    o.put(*f)


def lin_zero_edge(o, W, rst, rng=None):
    ins = ([0] * W, 0, 0)
    if rng:
        ins = ([rng.randint(-128, 127) for _ in range(W)], rng.randint(-128, 127), rng.randint(-32768, 32767))
    f = [rst, pack(ins[0], 8), ins[1] & M8, ins[2] & M16, 3, 0, 0] + [0] * (3 * W)
    o.put(*f)


def lin_problem(o, P, tag):
    o.note(f"{tag} W={P.W} p={P.p} n={P.n} s={P.s} last_sample_edge={P.last_sample_edge}")
    for t in range(P.T):
        lin_edge(o, P, t)


def gen_lin(outdir, W=4, seed=1):
    rng = random.Random(seed)
    o = Out(os.path.join(outdir, "lin.vec"))
    for _ in range(2):
        lin_zero_edge(o, W, 1)
    worst = {}
    # AT1 (own file) is separate; L2: every n 1..40, every p 1..W
    for n in range(1, 41):
        for p in range(1, W + 1):
            P = rand_lin(rng, W, p, n)
            lin_problem(o, P, f"L2")
            worst[(n)] = max(worst.get(n, 0), P.last_sample_edge - (P.s))
            for _ in range(rng.randint(1, 3)):
                lin_zero_edge(o, W, 1, rng if rng.random() < 0.5 else None)
    o.close()
    # AT3 (linear): measured worst case of the last sample edge, s = 0 problems only (spec 6.4, 9)
    with open(os.path.join(outdir, "at3_lin.txt"), "w") as f:
        bad = 0
        f.write("n  worst_last_sample_edge  bound(2n+w)\n")
        for n in range(1, 41):
            wst = 0
            for p in range(1, W + 1):
                P = rand_lin(rng, W, p, n)
                if P.s == 0:
                    wst = max(wst, P.last_sample_edge)
            f.write(f"{n} {wst} {2 * n + W}\n")
            bad += wst > 2 * n + W
        f.write(f"AT3-lin violations: {bad}\n")
        assert bad == 0
    # L3 pass-through
    o = Out(os.path.join(outdir, "lin3.vec"))
    for _ in range(2):
        lin_zero_edge(o, W, 1)
    gen_lin3(o, rng, W)
    o.close()
    # L4 reset mid-stream
    o = Out(os.path.join(outdir, "lin4.vec"))
    for _ in range(2):
        lin_zero_edge(o, W, 1)
    for trial in range(300):
        n1 = rng.randint(2, 20)
        P1 = rand_lin(rng, W, rng.randint(1, W), n1)
        r_at = rng.randint(1, P1.T - 4)       # first reset edge
        nrst = rng.choice([1, 2, 3])
        o.note(f"L4 trial {trial}: first problem n={n1} p={P1.p}, rst at edge {r_at} for {nrst} edges")
        for t in range(r_at):
            lin_edge(o, P1, t)
        for t in range(r_at, r_at + nrst):    # inputs of problem 1 keep coming while rst=1
            ins = (P1.a_in[t], P1.x_in[t], P1.y_in[t]) if t < P1.T else ([0] * W, 0, 0)
            f = [1, pack(ins[0], 8), ins[1] & M8, ins[2] & M16, 3, 0, 0] + [0] * (3 * W)
            o.put(*f)
        P2 = rand_lin(rng, W, rng.randint(1, W), rng.randint(1, 20))
        lin_problem(o, P2, "L4 second problem")
        lin_zero_edge(o, W, 1)
    o.close()
    # AT1
    gen_at1(outdir)


def gen_lin3(o, rng, W):
    """x_in value on x_out at e+W-1; a lane k-1 only into cell k (spec L3). Impulses with closed-form registers."""
    T = 3 * W + 8
    for trial in range(400):
        kind = rng.choice(["x", "a", "ax"])
        k = rng.randint(1, W)
        A = rng.choice([rng.randint(-128, 127), -128, 127, 1])
        X = rng.choice([rng.randint(-128, 127), -128, 127, -1])
        e = rng.randint(W, W + 3)           # edge of the a impulse
        ex = e - (k - 1) if kind == "ax" else rng.randint(0, 4)   # x impulse edge so x meets a at cell k
        regs = [{kk: [0, 0, 0] for kk in range(1, W + 1)} for _ in range(T)]
        a_in = [[0] * W for _ in range(T)]
        x_in = [0] * T
        if kind in ("x", "ax"):
            x_in[ex] = X
            for kk in range(1, W + 1):
                regs[ex + kk - 1][kk][1] = X
        if kind in ("a", "ax"):
            a_in[e][k - 1] = A
            regs[e][k][0] = A
            if kind == "ax":
                for kk in range(k, 0, -1):          # product, then it ripples left on c, nothing is added
                    regs[e + k - kk][kk][2] = w16(A * X)
        o.note(f"L3 trial {trial} kind={kind} k={k} A={A} X={X} e={e} ex={ex}")
        # only lanes check is by registers; x_out is cell W's RB
        for t in range(T):
            f = [0, pack(a_in[t], 8), x_in[t] & M8, 0, 3, regs[t][1][2] & M16, regs[t][W][1] & M8]
            for kk in range(1, W + 1):
                f += [regs[t][kk][0] & M8, regs[t][kk][1] & M8, regs[t][kk][2] & M16]
            o.put(*f)
        lin_zero_edge(o, W, 1)


# ---------------------------------------------------------------- AT1 (KL Fig 3-3, p.8), transcribed
# pulse -> {cell: (RA symbol, RB symbol, RC symbol)}   symbols as drawn in the figure / spec 9 AT1 table
FIG33 = {
    0: {4: (None, None, "y1")},
    1: {1: (None, "x1", None), 3: (None, None, "y1")},
    2: {2: ("a11", "x1", "y1"), 4: (None, None, "y2")},
    3: {1: ("a12", "x2", "y1"), 3: ("a21", "x1", "y2")},
    4: {2: ("a22", "x2", "y2"), 4: ("a31", "x1", "y3")},
    5: {1: ("a23", "x3", "y2"), 3: ("a32", "x2", "y3")},
    6: {2: ("a33", "x3", "y3"), 4: ("a42", "x2", "y4")},
}


def gen_at1(outdir):
    n, p, W = 4, 2, 4
    A = {(i, j): 10 * i + j for i in range(1, n + 1) for j in range(1, n + 1) if 1 <= i - j + p <= W}
    x = [0] + [100 + j for j in range(1, n + 1)]
    d = [0] * (n + 1)
    P = LinProblem(W, p, n, A, x, d)
    assert P.s == 0

    # partial sums for the y symbols, from the figure's own contents: y_i at pulse t is in the cell k and
    # has collected a_ij*x_j for every cell k' >= k it has passed that held (a_ij, x_j) in Fig 3-3.
    # The figure puts y_i, a_ij, x_j in the same box when it multiplies; we replay that rule by symbol:
    acc = {}                                           # y symbol -> running sum
    o = Out(os.path.join(outdir, "at1.vec"))
    for _ in range(2):
        lin_zero_edge(o, W, 1)
    o.note("AT1 KL Fig 3-3 p.8, a_ij=10i+j, x_j=100+j; every register vs the figure (symbols below)")
    for t in range(7):
        # replay: process the cells in the order y moves (right to left): high cell first
        for k in sorted(FIG33[t], reverse=True):
            ra, rb, rc = FIG33[t][k]
            if rc and rc not in acc:
                acc[rc] = 0
            if rc and ra and rb:
                acc[rc] += val(ra) * val(rb)
        row = {kk: [0, 0, 0] for kk in range(1, W + 1)}
        for k, (ra, rb, rc) in FIG33[t].items():
            row[k] = [val(ra) if ra else 0, val(rb) if rb else 0, acc[rc] if rc else 0]
        # figure box: cells with y but no a/x pair hold just the partial sum so far (acc)
        f = [0, pack(P.a_in[t], 8), P.x_in[t] & M8, P.y_in[t] & M16, 3, row[1][2] & M16, row[W][1] & M8]
        for kk in range(1, W + 1):
            f += [row[kk][0] & M8, row[kk][1] & M8, row[kk][2] & M16]
        o.note(f"pulse {t}: " + ", ".join(f"cell{k}={FIG33[t][k]}" for k in sorted(FIG33[t])))
        o.put(*f)
    o.close()


def val(s):
    if s[0] == "a":
        return 10 * int(s[1]) + int(s[2])
    if s[0] == "x":
        return 100 + int(s[1])
    raise ValueError(s)


# ---------------------------------------------------------------- hex writers
def hex_edge(o, P, t, rst=0, ins=None, regs=True, pins=True, cmask=None):
    W1, W2 = P.W1, P.W2
    NC = W1 + W2 - 1
    a_in, b_in, c_in = ins if ins is not None else (P.a_in[t], P.b_in[t], P.c_in[t])
    chk = (1 if pins else 0) | (2 if regs else 0) | (4 if cmask is not None else 0)
    r = P.regs[t]
    c_out, a_out, b_out = hex_pins(P, r)
    f = [rst, pack(a_in, 8), pack(b_in, 8), pack(c_in, 16), chk, cmask if cmask is not None else (1 << NC) - 1,
         pack(c_out, 16), pack(a_out, 8), pack(b_out, 8)]
    for u in range(W1):
        for v in range(W2):
            f += [r[(u, v)][0] & M8, r[(u, v)][1] & M8, r[(u, v)][2] & M16]
    o.put(*f)


def hex_pins(P, r):
    W1, W2 = P.W1, P.W2
    c_out = []
    for m in range(W1 + W2 - 1):
        e = m - (W2 - 1)
        c_out.append(r[(max(0, e), max(0, -e))][2])
    return c_out, [r[(u, W2 - 1)][0] for u in range(W1)], [r[(W1 - 1, v)][1] for v in range(W2)]


def hex_zero_edge(o, W1, W2, rst, rng=None):
    NC = W1 + W2 - 1
    if rng:
        ins = ([rng.randint(-128, 127) for _ in range(W1)], [rng.randint(-128, 127) for _ in range(W2)],
               [rng.randint(-32768, 32767) for _ in range(NC)])
    else:
        ins = ([0] * W1, [0] * W2, [0] * NC)
    f = [rst, pack(ins[0], 8), pack(ins[1], 8), pack(ins[2], 16), 3, (1 << NC) - 1, 0, 0, 0] + [0] * (3 * W1 * W2)
    o.put(*f)


def hex_problem(o, P, tag):
    o.note(f"{tag} W1={P.W1} W2={P.W2} p1={P.p1} p2={P.p2} n={P.n} s={P.s} last_sample_edge={P.last_sample_edge}")
    for t in range(P.T):
        hex_edge(o, P, t)


def rand_hex_problem(rng, W1, W2, n):
    return rand_hex(rng, W1, W2, rng.randint(1, W1), rng.randint(1, W2), n)


def gen_hex(outdir, W1=4, W2=4, seed=2):
    rng = random.Random(seed)
    o = Out(os.path.join(outdir, "hex.vec"))
    for _ in range(2):
        hex_zero_edge(o, W1, W2, 1)
    for n in range(1, 25):
        for p1 in range(1, W1 + 1):
            for p2 in range(1, W2 + 1):
                P = rand_hex(rng, W1, W2, p1, p2, n)
                hex_problem(o, P, "H2")
                for _ in range(rng.randint(1, 3)):
                    hex_zero_edge(o, W1, W2, 1, rng if rng.random() < 0.5 else None)
    o.close()
    with open(os.path.join(outdir, "at3_hex.txt"), "w") as f:
        f.write("n  worst_last_sample_edge  bound(3n+min(w1,w2))\n")
        bad = 0
        for n in range(1, 25):
            wst = 0
            for p1 in range(1, W1 + 1):
                for p2 in range(1, W2 + 1):
                    P = rand_hex(rng, W1, W2, p1, p2, n)
                    if P.s == 0:
                        wst = max(wst, P.last_sample_edge)
            f.write(f"{n} {wst} {3 * n + min(W1, W2)}\n")
            bad += wst > 3 * n + min(W1, W2)
        f.write(f"AT3-hex violations: {bad}\n")
        assert bad == 0
    # H3 pass-through
    o = Out(os.path.join(outdir, "hex3.vec"))
    for _ in range(2):
        hex_zero_edge(o, W1, W2, 1)
    gen_hex3(o, rng, W1, W2)
    o.close()
    # H4
    o = Out(os.path.join(outdir, "hex4.vec"))
    for _ in range(2):
        hex_zero_edge(o, W1, W2, 1)
    NC = W1 + W2 - 1
    for trial in range(300):
        n1 = rng.randint(2, 12)
        P1 = rand_hex_problem(rng, W1, W2, n1)
        r_at = rng.randint(1, P1.T - 4)
        nrst = rng.choice([1, 2, 3])
        o.note(f"H4 trial {trial}: first problem n={n1}, rst at edge {r_at} for {nrst} edges")
        for t in range(r_at):
            hex_edge(o, P1, t)
        for t in range(r_at, r_at + nrst):
            ins = (P1.a_in[t], P1.b_in[t], P1.c_in[t]) if t < P1.T else ([0] * W1, [0] * W2, [0] * NC)
            o.put(1, pack(ins[0], 8), pack(ins[1], 8), pack(ins[2], 16), 3, (1 << NC) - 1, 0, 0, 0,
                  *([0] * (3 * W1 * W2)))
        hex_problem(o, rand_hex_problem(rng, W1, W2, rng.randint(1, 12)), "H4 second problem")
        hex_zero_edge(o, W1, W2, 1)
    o.close()
    gen_at2(outdir)


def gen_hex3(o, rng, W1, W2):
    T = 2 * (W1 + W2) + 10
    NC = W1 + W2 - 1
    for trial in range(500):
        kind = rng.choice(["a", "b", "ab"])
        u, v = rng.randint(0, W1 - 1), rng.randint(0, W2 - 1)
        A = rng.choice([rng.randint(-128, 127), -128, 127, 1])
        B = rng.choice([rng.randint(-128, 127), -128, 127, -1])
        regs = [{(uu, vv): [0, 0, 0] for uu in range(W1) for vv in range(W2)} for _ in range(T)]
        a_in = [[0] * W1 for _ in range(T)]
        b_in = [[0] * W2 for _ in range(T)]
        ea = rng.randint(W1, W1 + 3)
        eb = ea + v - u if kind == "ab" else rng.randint(0, 5)   # meet in cell (u, v) at pulse ea+v = eb+u
        if kind == "ab" and eb < 0:
            ea, eb = ea - eb, 0
        if kind in ("a", "ab"):
            a_in[ea][u] = A
            for vv in range(W2):
                regs[ea + vv][(u, vv)][0] = A
        if kind in ("b", "ab"):
            b_in[eb][v] = B
            for uu in range(W1):
                regs[eb + uu][(uu, v)][1] = B
        if kind == "ab":
            t0 = ea + v
            assert t0 == eb + u
            d = 0
            while u - d >= 0 and v - d >= 0:
                regs[t0 + d][(u - d, v - d)][2] = w16(A * B)
                d += 1
        o.note(f"H3 trial {trial} kind={kind} cell=({u},{v}) A={A} B={B} ea={ea} eb={eb}")
        for t in range(T):
            c_out, a_out, b_out = hex_pins(type("P", (), {"W1": W1, "W2": W2})(), regs[t])
            f = [0, pack(a_in[t], 8), pack(b_in[t], 8), 0, 3, (1 << NC) - 1, pack(c_out, 16), pack(a_out, 8),
                 pack(b_out, 8)]
            for uu in range(W1):
                for vv in range(W2):
                    r = regs[t][(uu, vv)]
                    f += [r[0] & M8, r[1] & M8, r[2] & M16]
            o.put(*f)
        hex_zero_edge(o, W1, W2, 1)


# ---------------------------------------------------------------- AT2 (KL Fig 4-3), transcribed from pp.12-13
# pulse -> {(u,v): (a_ik, b_kj, c_ij as (i,j,k))} and the c_ij drawn as leaving above the array
FIG43 = {
    8: ({(0, 1): ((2, 3), (3, 3), (2, 3, 3)), (1, 0): ((3, 3), (3, 2), (3, 2, 3)),
         (1, 3): ((2, 2), (2, 4), (2, 4, 2)), (2, 2): ((3, 2), (2, 3), (3, 3, 2)),
         (3, 1): ((4, 2), (2, 2), (4, 2, 2))}, [(4, 1), (2, 2), (1, 4)]),
    9: ({(0, 2): ((2, 3), (3, 4), (2, 4, 3)), (1, 1): ((3, 3), (3, 3), (3, 3, 3)),
         (2, 0): ((4, 3), (3, 2), (4, 2, 3)), (2, 3): ((3, 2), (2, 4), (3, 4, 2)),
         (3, 2): ((4, 2), (2, 3), (4, 3, 2))}, [(3, 2), (2, 3)]),
    10: ({(0, 0): ((3, 4), (4, 3), (3, 3, 4)), (0, 3): ((2, 3), (3, 5), (2, 5, 3)),
          (1, 2): ((3, 3), (3, 4), (3, 4, 3)), (2, 1): ((4, 3), (3, 3), (4, 3, 3)),
          (3, 0): ((5, 3), (3, 2), (5, 2, 3)), (3, 3): ((4, 2), (2, 4), (4, 4, 2))}, [(4, 2), (2, 4)]),
    11: ({(0, 1): ((3, 4), (4, 4), (3, 4, 4)), (1, 0): ((4, 4), (4, 3), (4, 3, 4)),
          (1, 3): ((3, 3), (3, 5), (3, 5, 3)), (2, 2): ((4, 3), (3, 4), (4, 4, 3)),
          (3, 1): ((5, 3), (3, 3), (5, 3, 3))}, [(5, 2), (3, 3), (2, 5)]),
}


def gen_at2(outdir):
    n, W1, W2, p1, p2 = 6, 4, 4, 2, 3
    q1, q2 = 3, 2
    av = lambda i, k: 10 * i + k
    bv = lambda k, j: -(10 * k + j)
    A = {(i, k): av(i, k) for i in range(1, n + 1) for k in range(1, n + 1) if -(q1 - 1) <= k - i <= p1 - 1}
    B = {(k, j): bv(k, j) for k in range(1, n + 1) for j in range(1, n + 1) if -(q2 - 1) <= j - k <= p2 - 1}
    P = HexProblem(W1, W2, p1, p2, n, A, B, {})
    assert P.s == 0
    o = Out(os.path.join(outdir, "at2.vec"))
    for _ in range(2):
        hex_zero_edge(o, W1, W2, 1)
    o.note("AT2 KL Fig 4-3 (a)-(d) pulses 8-11: a_ik=10i+k, b_kj=-(10k+j); figure panels vs every register")
    partial = lambda i, j, k: sum(av(i, kk) * bv(kk, j) for kk in range(1, k + 1)
                                  if (i, kk) in A and (kk, j) in B)
    final = lambda i, j: partial(i, j, n)
    fig_regs = {}
    for t in range(P.T):
        r = {(u, v): [0, 0, 0] for u in range(W1) for v in range(W2)}
        if t in FIG43:
            cells, leaving = FIG43[t]
            for (u, v), (ak, bk, (i, j, k)) in cells.items():
                assert ak == (i, k) and bk == (k, j)
                r[(u, v)] = [av(*ak), bv(*bk), partial(i, j, k)]
            fig_regs[t] = r
        # use the figure's registers at pulses 8-11 (checked also against the schedule model below), else the schedule's
        cmp_regs = r if t in FIG43 else P.regs[t]
        if t in FIG43:
            assert all(cmp_regs[c] == P.regs[t][c] for c in cmp_regs), f"fig vs schedule model differ at pulse {t}"
            # c_out sampled before edge t shows the 'leaving' c_ij (full sums): state after pulse t-1
        saved = P.regs[t]
        P.regs[t] = cmp_regs
        hex_edge(o, P, t)
        P.regs[t] = saved
    # leaving labels: c_out lane m after pulse t-1 equals the full c_ij (spec 7.4)
    with open(os.path.join(outdir, "at2_leave.txt"), "w") as f:
        for t, (_, leaving) in FIG43.items():
            for (i, j) in leaving:
                m = i - j + p1 + W2 - 1 - q2
                f.write(f"{t - 1} {m} {final(i, j)} c{i}{j}\n")
                assert P.c(i, j) == w16(final(i, j))
                assert P.exit[(i, j)] == (m, t - 1), f"leaving label c{i}{j} not at lane {m} after pulse {t-1}"
    o.close()


# ---------------------------------------------------------------- AT4 (NumPy oracle)
def gen_at4(outdir, kind):
    import numpy as np
    with open(os.path.join(outdir, f"numpy_version_{kind}.txt"), "w") as f:
        f.write(np.__version__ + "\n")
    print("NumPy version:", np.__version__)
    rng = random.Random(4 if kind == "lin" else 5)
    o = Out(os.path.join(outdir, f"at4{kind}.vec"))
    W = 4
    n_prob = 10000
    diffs = 0
    if kind == "lin":
        for _ in range(2):
            lin_zero_edge(o, W, 1)
        cases = []
        for idx in range(n_prob):
            cases.append((rng.randint(1, 40), 1 + idx % W))        # every split equally often
        cases += [(2, 2)] * 1000     # dense 2x2 (spec 7.5): p=2, q=3 after padding to W=4
        for idx, (n, p) in enumerate(cases):
            Pn = rand_lin(rng, W, p, n)
            # oracle: NumPy on a dense matrix
            An = np.zeros((n, n), dtype=np.int64)
            for (i, j), v in Pn.A.items():
                An[i - 1, j - 1] = v
            xn = np.array(Pn.x[1:], dtype=np.int64)
            dn = np.array(Pn.d[1:], dtype=np.int64)
            yn = (An @ xn + dn).astype(np.int64)
            yn = ((yn + 0x8000) & 0xFFFF) - 0x8000
            o.note(f"AT4 lin {idx} n={n} p={p} s={Pn.s}")
            for t in range(Pn.T):
                # spec 6.4: y_i on y_out from edge 2i+p-1+s; sample after pulse (2i+p-1+s)
                ysamp = None
                for i in range(1, n + 1):
                    if t == 2 * i + p - 1 + Pn.s:
                        ysamp = int(yn[i - 1])
                f = [0, pack(Pn.a_in[t], 8), Pn.x_in[t] & M8, Pn.y_in[t] & M16,
                     4 if ysamp is not None else 0, (ysamp or 0) & M16, 0] + [0] * (3 * W)
                o.put(*f)
            lin_zero_edge(o, W, 1)
    else:
        W1 = W2 = 4
        NC = 7
        for _ in range(2):
            hex_zero_edge(o, W1, W2, 1)
        cases = [(rng.randint(1, 24), 1 + idx % 4, 1 + (idx // 4) % 4) for idx in range(n_prob)]
        cases += [(2, 2, 3)] * 1000     # dense 2x2: p1=2,q1=3,p2=3,q2=2 (spec 7.5)
        for idx, (n, p1, p2) in enumerate(cases):
            P = rand_hex(rng, W1, W2, p1, p2, n)
            An = np.zeros((n, n), dtype=np.int64)
            Bn = np.zeros((n, n), dtype=np.int64)
            Dn = np.zeros((n, n), dtype=np.int64)
            for (i, k), v in P.A.items():
                An[i - 1, k - 1] = v
            for (k, j), v in P.B.items():
                Bn[k - 1, j - 1] = v
            for (i, j), v in P.D.items():
                Dn[i - 1, j - 1] = v
            Cn = An @ Bn + Dn
            Cn = ((Cn + 0x8000) & 0xFFFF) - 0x8000
            o.note(f"AT4 hex {idx} n={n} p1={p1} p2={p2} s={P.s}")
            smask = [0] * P.T
            sval = [[0] * NC for _ in range(P.T)]
            for (i, j), (m, t) in P.exit.items():
                smask[t] |= 1 << m
                sval[t][m] = int(Cn[i - 1, j - 1])
            for t in range(P.T):
                f = [0, pack(P.a_in[t], 8), pack(P.b_in[t], 8), pack(P.c_in[t], 16), 4 if smask[t] else 0,
                     smask[t], pack(sval[t], 16), 0, 0] + [0] * (3 * W1 * W2)
                o.put(*f)
            hex_zero_edge(o, W1, W2, 1)
    o.close()


# ---------------------------------------------------------------- C1 / C2 (ips_cell)
def gen_cell(outdir):
    """line: rst a b c  ra rb rc   (expected registers after the edge)"""
    rng = random.Random(7)
    o = Out(os.path.join(outdir, "cell.vec"))
    o.put(1, 0, 0, 0, 0, 0, 0)
    vals = [-128, -127, -1, 0, 1, 126, 127]
    cs = [-32768, -1, 0, 1, 32767]
    for a in vals:
        for b in vals:
            for c in cs:
                o.put(0, a & M8, b & M8, c & M16, a & M8, b & M8, w16(c + a * b) & M16)
    for a, b, c, e in [(1, 1, 32767, -32768), (1, -1, -32768, 32767), (-128, -128, 0, 16384),
                       (127, 127, 32767, w16(32767 + 127 * 127)), (-128, 127, -32768, w16(-32768 - 16256))]:
        o.put(0, a & M8, b & M8, c & M16, a & M8, b & M8, e & M16)
        assert w16(c + a * b) == e
    for _ in range(100000):
        a, b, c = rng.randint(-128, 127), rng.randint(-128, 127), rng.randint(-32768, 32767)
        o.put(0, a & M8, b & M8, c & M16, a & M8, b & M8, w16(c + a * b) & M16)
    # C2 reset: held 1 and 3 edges, with arbitrary inputs, then loads normally
    for hold in (1, 3, 1, 3):
        for _ in range(hold):
            a, b, c = rng.randint(-128, 127), rng.randint(-128, 127), rng.randint(-32768, 32767)
            o.put(1, a & M8, b & M8, c & M16, 0, 0, 0)
        a, b, c = rng.randint(-128, 127), rng.randint(-128, 127), rng.randint(-32768, 32767)
        o.put(0, a & M8, b & M8, c & M16, a & M8, b & M8, w16(c + a * b) & M16)
    o.close()


def gen_die(outdir):
    """S1: one L2 and one H2 problem at the same time; expected from the stand-alone models."""
    rng = random.Random(9)
    o = Out(os.path.join(outdir, "die.vec"))
    # line: rst | lin: a x y | hex: a b c | chk | lin expected y_out x_out regs.. | hex expected c_out a_out b_out regs..
    cases = []
    for trial in range(200):
        PL = rand_lin(rng, 4, rng.randint(1, 4), rng.randint(1, 30))
        PH = rand_hex(rng, 4, 4, rng.randint(1, 4), rng.randint(1, 4), rng.randint(1, 16))
        cases.append((PL, PH))
    def zero(rst, rng2=None):
        la = [0] * 4 if not rng2 else [rng2.randint(-128, 127) for _ in range(4)]
        ha = [0] * 4
        hb = [0] * 4
        hc = [0] * 7
        f = [rst, pack(la, 8), 0, 0, pack(ha, 8), pack(hb, 8), pack(hc, 16), 3, 0, 0] + [0] * 12
        f += [(1 << 7) - 1, 0, 0, 0] + [0] * 48
        o.put(*f)
    zero(1); zero(1)
    for idx, (PL, PH) in enumerate(cases):
        o.note(f"S1 trial {idx}: L2 n={PL.n} p={PL.p}  H2 n={PH.n} p1={PH.p1} p2={PH.p2}")
        T = max(PL.T, PH.T)
        for t in range(T):
            la = PL.a_in[t] if t < PL.T else [0] * 4
            lx = PL.x_in[t] if t < PL.T else 0
            ly = PL.y_in[t] if t < PL.T else 0
            ha = PH.a_in[t] if t < PH.T else [0] * 4
            hb = PH.b_in[t] if t < PH.T else [0] * 4
            hc = PH.c_in[t] if t < PH.T else [0] * 7
            lr = PL.regs[t] if t < PL.T else {k: [0, 0, 0] for k in range(1, 5)}
            hr = PH.regs[t] if t < PH.T else {(u, v): [0, 0, 0] for u in range(4) for v in range(4)}
            f = [0, pack(la, 8), lx & M8, ly & M16, pack(ha, 8), pack(hb, 8), pack(hc, 16), 3,
                 lr[1][2] & M16, lr[4][1] & M8]
            for k in range(1, 5):
                f += [lr[k][0] & M8, lr[k][1] & M8, lr[k][2] & M16]
            c_out, a_out, b_out = hex_pins(PH, hr)
            f += [(1 << 7) - 1, pack(c_out, 16), pack(a_out, 8), pack(b_out, 8)]
            for u in range(4):
                for v in range(4):
                    f += [hr[(u, v)][0] & M8, hr[(u, v)][1] & M8, hr[(u, v)][2] & M16]
            o.put(*f)
        zero(1, rng if rng.random() < 0.5 else None)
    o.close()


if __name__ == "__main__":
    which, outdir = sys.argv[1], sys.argv[2]
    shutil.rmtree(outdir, ignore_errors=True)   # never leave stale vectors from an earlier run
    os.makedirs(outdir)
    {"lin": gen_lin, "hex": gen_hex, "cell": gen_cell, "die": gen_die,
     "at4lin": lambda d: gen_at4(d, "lin"), "at4hex": lambda d: gen_at4(d, "hex")}[which](outdir)
    print("generated", which, "in", outdir)
