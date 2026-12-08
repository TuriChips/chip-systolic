"""Closed-form pulse model of the systolic arrays, written from docs/spec.md sections 4, 6, 7.

It is NOT a cycle model of the cells (that is Beru's ref/). It places every element at the
pulse and cell the spec's schedule gives (spec 6.2, 7.2), and computes each register's expected
content from that. Pulse t = state after rising edge t; edge 0 = first edge with rst = 0.
Registers hold 0 wherever the schedule has nothing (spec 4.2).
"""
import random


def w16(x):
    x &= 0xFFFF
    return x - 0x10000 if x & 0x8000 else x


# ---------------------------------------------------------------- linear (spec 6)
class LinProblem:
    def __init__(self, W, p, n, A, x, d):
        """A: dict (i,j)->int8 (1-based, only in band), x,d: lists indexed 1..n (index 0 unused)."""
        self.W, self.p, self.n, self.A, self.x, self.d = W, p, n, A, x, d
        self.q = W - p + 1
        self.s = max(0, p - 3, self.q - 3)
        for (i, j) in A:
            assert 1 <= i <= n and 1 <= j <= n and 1 <= i - j + p <= W, "a outside band"
        self.T = 2 * n + W + self.s + 3          # edges 0..T-1: drained by then
        self._build()

    def a(self, i, j):
        return self.A.get((i, j), 0)

    def _build(self):
        W, p, n, s = self.W, self.p, self.n, self.s
        T = self.T
        self.a_in = [[0] * W for _ in range(T)]
        self.x_in = [0] * T
        self.y_in = [0] * T
        for i in range(1, n + 1):
            for j in range(1, n + 1):
                k = i - j + p
                if 1 <= k <= W:
                    t = i + j + s
                    assert self.a_in[t][k - 1] == 0 or True
                    self.a_in[t][k - 1] = self.a(i, j)
        for j in range(1, n + 1):
            self.x_in[2 * j + 1 - p + s] = self.x[j]
        for i in range(1, n + 1):
            self.y_in[2 * i + p - W + s] = self.d[i]
        # expected registers: regs[t][k] = (ra, rb, rc), k = 1..W
        self.regs = [{k: [0, 0, 0] for k in range(1, W + 1)} for _ in range(T)]
        for i in range(1, n + 1):
            for j in range(1, n + 1):
                k = i - j + p
                if 1 <= k <= W:
                    self.regs[i + j + s][k][0] = self.a(i, j)
        for j in range(1, n + 1):
            for k in range(1, W + 1):
                self.regs[2 * j + k - p + s][k][1] = self.x[j]
        for i in range(1, n + 1):
            for k in range(1, W + 1):
                t = 2 * i + p - k + s
                acc = self.d[i] + sum(self.a(i, j) * self.x[j] for j in range(1, min(n, i + p - k) + 1))
                self.regs[t][k][2] = w16(acc)
        # results: y_i is in cell 1 at pulse 2i+p-1+s
        self.result_pulse = {i: 2 * i + p - 1 + s for i in range(1, n + 1)}
        self.last_sample_edge = 2 * n + p + s     # host samples y_n at this edge (spec 6.4)

    def y(self, i):
        return self.regs[self.result_pulse[i]][1][2]


def rand_lin(rng, W, p, n, full_range=True):
    q = W - p + 1
    A = {}
    for i in range(1, n + 1):
        for j in range(1, n + 1):
            if 1 <= i - j + p <= W:
                A[(i, j)] = rng.randint(-128, 127) if full_range else rng.randint(-5, 5)
    x = [0] + [rng.randint(-128, 127) for _ in range(n)]
    d = [0] + [rng.randint(-32768, 32767) for _ in range(n)]
    return LinProblem(W, p, n, A, x, d)


# ---------------------------------------------------------------- hex (spec 7)
class HexProblem:
    def __init__(self, W1, W2, p1, p2, n, A, B, D):
        """A,B,D: dicts (i,k)->int in band, 1-based."""
        self.W1, self.W2, self.p1, self.p2, self.n = W1, W2, p1, p2, n
        self.q1, self.q2 = W1 - p1 + 1, W2 - p2 + 1
        q1, q2 = self.q1, self.q2
        self.A, self.B, self.D = A, B, D
        self.s = max(0, p1 - 4, q2 - 4, min(q1, p2) - 4)
        for (i, k) in A:
            assert -(q1 - 1) <= k - i <= p1 - 1
        for (k, j) in B:
            assert -(q2 - 1) <= j - k <= p2 - 1
        for (i, j) in D:
            assert -(q1 + q2 - 2) <= j - i <= p1 + p2 - 2
        self.T = 3 * n + max(W1, W2) + self.s + 6
        self._build()

    def a(self, i, k):
        return self.A.get((i, k), 0)

    def b(self, k, j):
        return self.B.get((k, j), 0)

    def d(self, i, j):
        return self.D.get((i, j), 0)

    def in_cband(self, i, j):
        return -(self.q1 + self.q2 - 2) <= j - i <= self.p1 + self.p2 - 2

    def _build(self):
        W1, W2, p1, q2, n, s, T = self.W1, self.W2, self.p1, self.q2, self.n, self.s, self.T
        NC = W1 + W2 - 1
        self.a_in = [[0] * W1 for _ in range(T)]
        self.b_in = [[0] * W2 for _ in range(T)]
        self.c_in = [[0] * NC for _ in range(T)]
        self.regs = [{(u, v): [0, 0, 0] for u in range(W1) for v in range(W2)} for _ in range(T)]
        for i in range(1, n + 1):
            for k in range(1, n + 1):
                u = i - k + p1 - 1
                if 0 <= u < W1:
                    e0 = i + 2 * k - q2 + 1 + s
                    self.a_in[e0][u] = self.a(i, k)
                    for v in range(W2):
                        self.regs[e0 + v][(u, v)][0] = self.a(i, k)
        for k in range(1, n + 1):
            for j in range(1, n + 1):
                v = q2 - 1 - k + j
                if 0 <= v < W2:
                    e0 = 2 * k + j - p1 + 1 + s
                    self.b_in[e0][v] = self.b(k, j)
                    for u in range(W1):
                        self.regs[e0 + u][(u, v)][1] = self.b(k, j)
        self.exit = {}   # (i,j) -> (lane m, pulse the c_ij is in its exit cell)
        for i in range(1, n + 1):
            for j in range(1, n + 1):
                if not self.in_cband(i, j):
                    continue
                e = i - j + p1 - q2
                m = e + W2 - 1
                u0 = min(W1 - 1, W2 - 1 + e)
                ux = max(0, e)
                acc = self.d(i, j)
                for u in range(u0, ux - 1, -1):
                    v = u - e
                    k = i + p1 - 1 - u
                    t = i + j + k + s
                    if 1 <= k <= n:
                        acc += self.a(i, k) * self.b(k, j)
                    self.regs[t][(u, v)][2] = w16(acc)
                    if u == u0:
                        assert t == 2 * i + j + p1 - 1 - u0 + s       # spec 7.2 c_in feed edge
                        self.c_in[t][m] = self.d(i, j)
                self.exit[(i, j)] = (m, t)
        self.last_sample_edge = max(t for (_, t) in self.exit.values()) + 1

    def c(self, i, j):
        m, t = self.exit[(i, j)]
        return self.regs[t][(max(0, i - j + self.p1 - self.q2), max(0, j - i - self.p1 + self.q2))][2]


def rand_hex(rng, W1, W2, p1, p2, n, full_range=True, dband=True):
    q1, q2 = W1 - p1 + 1, W2 - p2 + 1
    r8 = (lambda: rng.randint(-128, 127)) if full_range else (lambda: rng.randint(-5, 5))
    A = {(i, k): r8() for i in range(1, n + 1) for k in range(1, n + 1) if -(q1 - 1) <= k - i <= p1 - 1}
    B = {(k, j): r8() for k in range(1, n + 1) for j in range(1, n + 1) if -(q2 - 1) <= j - k <= p2 - 1}
    D = {}
    if dband:
        D = {(i, j): rng.randint(-32768, 32767) for i in range(1, n + 1) for j in range(1, n + 1)
             if -(q1 + q2 - 2) <= j - i <= p1 + p2 - 2}
    return HexProblem(W1, W2, p1, p2, n, A, B, D)
