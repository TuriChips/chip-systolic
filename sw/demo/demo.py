#!/usr/bin/env python3
"""Homer: the systolic demo. `demo.py gen` writes the per-edge stimulus, `demo.py check` reads what the
RTL's pins showed, compares it with NumPy, draws the SVGs and writes the verdict.

The schedules below are copied from docs/spec.md section 6.2/6.4 (linear) and 7.2/7.4 (hex). The oracle is
NumPy only: nothing here is compared with another model of ours. Python 3 + NumPy, no other packages.
"""
import sys, os
import numpy as np

B = "build/demo"
W = 4            # sa_linear #(4)
W1 = W2 = 4      # sa_hex #(4,4)


def wrap16(a):
    """NumPy int64 -> signed 16-bit (spec D2: the sum wraps mod 2^16)."""
    return ((np.asarray(a, dtype=np.int64) + 32768) % 65536 - 32768)


# ---------------------------------------------------------------- the data
def fir_data():
    """Our own sampled signal: a slow 'wanted' tone, a fast 'unwanted' tone and a little noise, as int8."""
    n = 80
    t = np.arange(n)
    rs = np.random.RandomState(1978)                      # legacy generator: stable across NumPy versions
    sig = 70 * np.sin(2 * np.pi * t / 40) + 40 * np.sin(2 * np.pi * t * 0.41) + rs.randint(-6, 7, n)
    x = np.clip(np.round(sig), -128, 127).astype(np.int64)
    w = np.array([8, 24, 24, 8], dtype=np.int64)          # 4-tap smoother (binomial 1 3 3 1, times 8)
    return x, w


def band_data():
    """KL Fig 4-1's bands: A has p1=2, q1=3; B has p2=3, q2=2. n=8. D is a random matrix inside C's band."""
    n, p1, q1, p2, q2 = 8, 2, 3, 3, 2
    rs = np.random.RandomState(1979)
    A = np.zeros((n, n), dtype=np.int64); Bm = np.zeros((n, n), dtype=np.int64); D = np.zeros((n, n), dtype=np.int64)
    inA = np.zeros((n, n), bool); inB = np.zeros((n, n), bool); inC = np.zeros((n, n), bool)
    for i in range(1, n + 1):
        for j in range(1, n + 1):
            if -q1 < j - i < p1: inA[i-1, j-1] = True; A[i-1, j-1] = rs.randint(-12, 13)
            if -q2 < j - i < p2: inB[i-1, j-1] = True; Bm[i-1, j-1] = rs.randint(-12, 13)
            if -(q1 + q2 - 2) <= j - i <= p1 + p2 - 2: inC[i-1, j-1] = True; D[i-1, j-1] = rs.randint(-100, 101)
    return n, (p1, q1, p2, q2), A, Bm, D, inA, inB, inC


# ---------------------------------------------------------------- schedules
def fir_schedule(x, w):
    """y_i = w1 x_i + w2 x_(i-1) + w3 x_(i-2) + w4 x_(i-3). A is lower-triangular Toeplitz, a_ij = w_(i-j+1):
    p = 1, q = 4 (w = W = 4). Spec 6.2/6.3."""
    n = len(x); p = 1; s = max(0, p - 3, (W - p + 1) - 3)
    A = np.zeros((n, n), dtype=np.int64)
    for i in range(1, n + 1):
        for j in range(1, n + 1):
            if 0 <= i - j <= 3: A[i-1, j-1] = w[i - j]
    last = 2 * n + p + s
    N = last + 3
    a = np.zeros((N, W), dtype=np.int64); xin = np.zeros(N, dtype=np.int64); yin = np.zeros(N, dtype=np.int64)
    for i in range(1, n + 1):
        for j in range(1, n + 1):
            k = i - j + p
            if 1 <= k <= W:
                assert a[i + j + s, k - 1] == 0
                a[i + j + s, k - 1] = A[i-1, j-1]
    for j in range(1, n + 1): xin[2 * j + 1 - p + s] = x[j-1]
    # d_i = 0 for a plain FIR, so y_in stays 0 (spec 6.2: d_i at edge 2i + p - W + s)
    return A, a, xin, yin, (n, p, s)


def band_schedule(n, bands, A, Bm, D, inA, inB, inC):
    p1, q1, p2, q2 = bands
    s = max(0, p1 - 4, q2 - 4, min(q1, p2) - 4)
    N = 3 * n + 4 + 10 + s
    a = np.zeros((N, W1), dtype=np.int64); b = np.zeros((N, W2), dtype=np.int64); c = np.zeros((N, W1 + W2 - 1), dtype=np.int64)
    def put(arr, e, lane, val):
        assert 0 <= e < N and arr[e, lane] == 0, (e, lane)
        arr[e, lane] = val
    for i in range(1, n + 1):
        for k in range(1, n + 1):
            u = i - k + p1 - 1
            if inA[i-1, k-1] and 0 <= u <= W1 - 1: put(a, i + 2 * k - q2 + 1 + s, u, A[i-1, k-1])
    for k in range(1, n + 1):
        for j in range(1, n + 1):
            v = q2 - 1 - (k - j)
            if inB[k-1, j-1] and 0 <= v <= W2 - 1: put(b, 2 * k + j - p1 + 1 + s, v, Bm[k-1, j-1])
    for i in range(1, n + 1):
        for j in range(1, n + 1):
            if inC[i-1, j-1]:
                m = i - j + p1 + W2 - 1 - q2; e = m - (W2 - 1)
                u0 = min(W1 - 1, W2 - 1 + e)
                put(c, 2 * i + j + p1 - 1 - u0 + s, m, D[i-1, j-1])
    return a, b, c, s, N


def write_stim(path, rows):
    with open(path, "w") as f:
        f.write(f"{len(rows)}\n")
        for r in rows: f.write(" ".join(str(int(v)) for v in r) + "\n")


def gen():
    os.makedirs(B, exist_ok=True)
    x, w = fir_data()
    _, a, xin, yin, _ = fir_schedule(x, w)
    write_stim(f"{B}/fir.stim", [list(a[e]) + [xin[e], yin[e]] for e in range(len(xin))])
    n, bands, A, Bm, D, inA, inB, inC = band_data()
    a, b, c, s, N = band_schedule(n, bands, A, Bm, D, inA, inB, inC)
    write_stim(f"{B}/band.stim", [list(a[e]) + list(b[e]) + list(c[e]) for e in range(N)])
    print(f"gen: fir {len(xin)} edges, band {N} edges")


# ---------------------------------------------------------------- SVG
INK, MUTED, GRID, BLUE, ORANGE, SURF = "#0b0b0b", "#52514e", "#e3e2de", "#2a78d6", "#eb6834", "#fcfcfb"


def svg_open(wd, ht):
    return [f'<svg xmlns="http://www.w3.org/2000/svg" width="{wd}" height="{ht}" viewBox="0 0 {wd} {ht}" font-family="DejaVu Sans, Verdana, sans-serif" font-size="12">',
            f'<rect width="{wd}" height="{ht}" fill="{SURF}"/>']


def text(x, y, s, anchor="start", size=12, fill=MUTED, weight="normal", rot=None):
    t = f' transform="rotate({rot} {x} {y})"' if rot else ""
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" fill="{fill}" font-weight="{weight}"{t}>{s}</text>'


def panel(out, x0, y0, wd, ht, xs, ymin, ymax, xmax, ylabel, yticks, xlabel=None):
    sx = lambda v: x0 + wd * v / xmax
    sy = lambda v: y0 + ht * (1 - (v - ymin) / (ymax - ymin))
    for t in yticks:
        out.append(f'<line x1="{x0}" x2="{x0+wd}" y1="{sy(t):.1f}" y2="{sy(t):.1f}" stroke="{GRID}" stroke-width="1"/>')
        out.append(text(x0 - 6, sy(t) + 4, str(t), "end"))
    for t in range(0, xmax + 1, 10):
        out.append(text(sx(t), y0 + ht + 16, str(t), "middle"))
    out.append(f'<line x1="{x0}" x2="{x0+wd}" y1="{y0+ht}" y2="{y0+ht}" stroke="{MUTED}"/>')
    out.append(text(x0 - 46, y0 + ht / 2, ylabel, "middle", rot=-90))
    if xlabel: out.append(text(x0 + wd / 2, y0 + ht + 34, xlabel, "middle"))
    return sx, sy


def fir_svg(path, x, ynp, ychip):
    n = len(x); out = svg_open(900, 520)
    out.append(text(60, 26, "4-tap FIR filter on sa_linear (simulated RTL) vs NumPy", size=15, fill=INK, weight="bold"))
    out.append(text(60, 44, "Our own sampled signal: a slow tone plus a fast tone plus noise. The filter keeps the slow one."))
    sx, sy = panel(out, 70, 70, 790, 170, None, -128, 127, n, "input x (int8)", [-100, -50, 0, 50, 100])
    pts = " ".join(f"{sx(i+1):.1f},{sy(v):.1f}" for i, v in enumerate(x))
    out.append(f'<polyline points="{pts}" fill="none" stroke="{MUTED}" stroke-width="1.5"/>')
    sx, sy = panel(out, 70, 300, 790, 170, None, -6000, 6000, n, "output y (16-bit)", [-5000, -2500, 0, 2500, 5000], "sample number i")
    pts = " ".join(f"{sx(i+1):.1f},{sy(v):.1f}" for i, v in enumerate(ynp))
    out.append(f'<polyline points="{pts}" fill="none" stroke="{ORANGE}" stroke-width="2"/>')
    for i, v in enumerate(ychip):
        out.append(f'<circle cx="{sx(i+1):.1f}" cy="{sy(v):.1f}" r="3.5" fill="{BLUE}" stroke="{SURF}" stroke-width="2"/>')
    out.append(f'<line x1="520" x2="544" y1="287" y2="287" stroke="{ORANGE}" stroke-width="2"/>' + text(550, 291, "NumPy"))
    out.append(f'<circle cx="640" cy="287" r="3.5" fill="{BLUE}" stroke="{SURF}" stroke-width="2"/>' + text(652, 291, "sa_linear RTL, read from y_out"))
    out.append("</svg>")
    open(path, "w").write("\n".join(out))


def lerp(c0, c1, t): return "#" + "".join(f"{int(round(int(c0[k:k+2], 16) * (1 - t) + int(c1[k:k+2], 16) * t)):02x}" for k in (1, 3, 5))


def heat(out, x0, y0, M, mask, title, vmax, cell=36):
    n = M.shape[0]
    out.append(text(x0, y0 - 10, title, size=13, fill=INK, weight="bold"))
    for i in range(n):
        for j in range(n):
            x, y = x0 + j * cell, y0 + i * cell
            if mask[i, j]:
                v = M[i, j]; t = min(abs(v) / vmax, 1) * 0.65
                col = lerp("#eeeeec", BLUE if v < 0 else ORANGE, t) if v else "#eeeeec"
                out.append(f'<rect x="{x}" y="{y}" width="{cell-2}" height="{cell-2}" fill="{col}"/>')
                out.append(text(x + (cell - 2) / 2, y + cell / 2 + 4, str(int(v)), "middle", 11, INK))
            else:
                out.append(f'<rect x="{x}" y="{y}" width="{cell-2}" height="{cell-2}" fill="none" stroke="{GRID}"/>')


def band_svg(path, A, Bm, Cchip, inA, inB, inC, ndiff):
    n = A.shape[0]; cell = 36; out = svg_open(1060, 420)
    out.append(text(30, 26, "Band matrix product on sa_hex #(4,4): C = A x B + D, n = 8", size=15, fill=INK, weight="bold"))
    out.append(text(30, 44, f"C is what the RTL's c_out pins showed. Entries differing from NumPy: {ndiff} of {int(inC.sum())} in the band. Blue is negative, orange positive; empty = outside the band."))
    heat(out, 30, 100, A, inA, "A (p1=2, q1=3)", 12, cell)
    heat(out, 30 + n * cell + 60, 100, Bm, inB, "B (p2=3, q2=2)", 12, cell)
    heat(out, 30 + 2 * (n * cell + 60), 100, Cchip, inC, "C from the chip", 300, cell)
    out.append("</svg>")
    open(path, "w").write("\n".join(out))


# ---------------------------------------------------------------- check
def read_out(path):
    return np.array([[int(v) for v in line.split()] for line in open(path)], dtype=np.int64)


def check():
    log = []
    def say(s): print(s); log.append(s)
    fails = 0
    # ---- FIR
    x, w = fir_data(); A, a, xin, yin, (n, p, s) = fir_schedule(x, w)
    o = read_out(f"{B}/fir.out")
    ychip = np.array([o[2 * i + p + s, 1] for i in range(1, n + 1)])          # spec 6.4: sampled at edge 2i + p + s
    ynp = wrap16(np.convolve(x, w)[:n])                                         # NumPy's own convolution
    ymm = wrap16(A @ x)                                                         # and NumPy's matrix product
    assert (ynp == ymm).all()
    d = int((ychip != ynp).sum())
    say(f"FIR  sa_linear #4: {n} samples, 4 taps {list(w)}, schedule offset s={s}, {len(o)} edges simulated")
    say(f"FIR  NumPy convolve and NumPy A@x agree with each other; chip vs NumPy: {d} differences of {n}")
    say(f"FIR  largest |y| = {int(np.abs(ynp).max())} (fits 16 bits, no wrap); last result sampled at edge {2*n+p+s} (KL bound 2n+w = {2*n+W} plus s)")
    fir_svg("logs/demo/fir.svg", x, ynp, ychip)
    fails += d
    # ---- band matmul
    n, bands, A, Bm, D, inA, inB, inC = band_data(); p1, q1, p2, q2 = bands
    a, b, c, s, N = band_schedule(n, bands, A, Bm, D, inA, inB, inC)
    o = read_out(f"{B}/band.out")
    Cchip = np.zeros((n, n), dtype=np.int64); last = 0
    for i in range(1, n + 1):
        for j in range(1, n + 1):
            if inC[i-1, j-1]:
                e = i - j + p1 - q2; m = e + W2 - 1; ux = max(0, e)
                P = 2 * i + j + p1 - 1 - ux + s                                # spec 7.4: in the exit cell at pulse P
                Cchip[i-1, j-1] = o[P + 1, 1 + m]; last = max(last, P + 1)    # sampled at the next edge
    Cnp = wrap16(A @ Bm + D)
    Cnp = np.where(inC, Cnp, 0)
    d = int((Cchip != Cnp).sum())
    # every c_out lane must be 0 at every edge that is not a result edge (spec 7.4)
    expected = np.zeros_like(o[:, 1:])
    for i in range(1, n + 1):
        for j in range(1, n + 1):
            if inC[i-1, j-1]:
                e = i - j + p1 - q2; expected[2 * i + j + p1 - 1 - max(0, e) + s + 1, e + W2 - 1] = Cnp[i-1, j-1]
    stray = int((o[:, 1:] != expected).sum())
    say(f"BAND sa_hex #(4,4): n={n}, A band p1={p1} q1={q1}, B band p2={p2} q2={q2}, D random in C's band, schedule offset s={s}, {len(o)} edges simulated")
    say(f"BAND C = A@B + D: chip vs NumPy (int64, reduced mod 2^16): {d} differences of {int(inC.sum())} band entries")
    say(f"BAND c_out lanes at all {len(o)} edges vs the spec 7.4 expectation (results on their edge, zero elsewhere): {stray} differences")
    say(f"BAND last result sampled at edge {last} (KL bound 3n+min(w1,w2) = {3*n+min(W1,W2)} plus s)")
    say("A rows:  " + str(A.tolist())); say("B rows:  " + str(Bm.tolist())); say("C (NumPy, in band): " + str(Cnp.tolist()))
    band_svg("logs/demo/band.svg", A, Bm, Cchip, inA, inB, inC, d)
    fails += d + stray
    say("DEMO PASS" if fails == 0 else f"DEMO FAIL: {fails} differences")
    with open("logs/demo/check.txt", "w") as f: f.write("\n".join(log) + f"\nnumpy {np.__version__}\n")
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    if sys.argv[1] == "gen": gen()
    else: sys.exit(check())
