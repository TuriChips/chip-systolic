// R1 (Beru): random + scheduled stimulus, RTL vs the C reference model (ref/sa_ref.c), every register and pin.
// Build with -DHEX (sa_hex, SA_W1/SA_W2 from the wrapper) or without (sa_linear). See tests/random/run.sh.
//
// Per clock edge the harness:
//   1. optionally wiggles the inputs and rst with clk LOW (garbage), checks nothing moved,
//   2. drives the real inputs, checks nothing moved (outputs come straight from registers, no async anything),
//   3. rises clk, steps the model, compares EVERY cell register and EVERY pin,
//   4. optionally wiggles inputs and rst with clk HIGH, checks nothing moved,
//   5. falls clk (with those garbage inputs still applied), checks nothing moved.
// Stimulus segments: arbitrary values on every input (uniform / extremes / sparse / held), with resets;
// and spec 6 / 7 schedules with random bands, whose RESULTS are also checked against plain matrix arithmetic
// (spec 6.4 / 7.4, incl. zeros elsewhere, and the 2n+w / 3n+min(w1,w2) time bounds).
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cstdint>
#include <vector>
#include <algorithm>

#include "../../ref/sa_ref.h"
#include "verilated.h"
#ifdef HEX
#include "Vr1_hex.h"
typedef Vr1_hex Top;
#else
#include "Vr1_lin.h"
typedef Vr1_lin Top;
#endif

#ifdef HEX
#ifndef SA_W1
#define SA_W1 4
#endif
#ifndef SA_W2
#define SA_W2 4
#endif
static const int NC = SA_W1 + SA_W2 - 1, NA = SA_W1, NB = SA_W2;
#else
#ifndef SA_W
#define SA_W 4
#endif
static const int NC = 1, NA = SA_W, NB = 1;
#endif

// ---------------------------------------------------------------- rng
static uint64_t rs = 88172645463325252ull;
static inline uint64_t rnd() { rs ^= rs >> 12; rs ^= rs << 25; rs ^= rs >> 27; return rs * 2685821657736338717ull; }
static inline int rint_(int n) { return (int)((rnd() >> 11) % (uint64_t)n); }  // 0..n-1

// ---------------------------------------------------------------- stimulus
struct Stim { int8_t a[8]; int8_t b[8]; int16_t c[15]; int rst; };   // linear: b[0] = x, c[0] = y
static Stim zero_stim() { Stim s; memset(&s, 0, sizeof s); return s; }

static const int8_t  X8[]  = {-128, -127, -1, 0, 1, 126, 127, 64, -64, 2, -2};
static const int16_t X16[] = {-32768, -32767, -16384, -1, 0, 1, 16384, 32766, 32767, 255, -256, 16256, -16256};
enum Dist { D_UNI, D_EXT, D_SPARSE, D_SMALL };
static int8_t  v8 (Dist d) {
  switch (d) {
    case D_UNI:    return (int8_t)rnd();
    case D_EXT:    return X8[rint_(sizeof X8)];
    case D_SPARSE: return rint_(6) ? 0 : (int8_t)rnd();
    default:       return (int8_t)(rint_(7) - 3);
  }
}
static int16_t v16(Dist d) {
  switch (d) {
    case D_UNI:    return (int16_t)rnd();
    case D_EXT:    return X16[rint_(sizeof X16 / sizeof X16[0])];
    case D_SPARSE: return rint_(6) ? 0 : (int16_t)rnd();
    default:       return (int16_t)(rint_(9) - 4);
  }
}
static Stim random_stim(Dist d, int rst) {
  Stim s = zero_stim();
  for (int i = 0; i < 8; i++)  { s.a[i] = v8(d); s.b[i] = v8(d); }
  for (int i = 0; i < 15; i++) s.c[i] = v16(d);
  s.rst = rst;
  return s;
}

// ---------------------------------------------------------------- dut + model
static Top *dut;
static uint64_t g_edges = 0, g_checks = 0, g_diffs = 0, g_rstedges = 0, g_prob_ok = 0, g_prob_abort = 0, g_results = 0;
static uint64_t g_glitch = 0, g_arb = 0, g_sched = 0;
static const char *g_phase = "?";
#ifdef HEX
static hex_t M;
#else
static lin_t M;
#endif

template <class T> static uint8_t *B(T &p) { return (uint8_t *)&p; }   // verilator ports are little-endian byte containers

static void apply(const Stim &s) {
  dut->rst = s.rst;
#ifdef HEX
  for (int u = 0; u < SA_W1; u++) B(dut->a_in)[u] = (uint8_t)s.a[u];
  for (int v = 0; v < SA_W2; v++) B(dut->b_in)[v] = (uint8_t)s.b[v];
  for (int m = 0; m < NC; m++) memcpy(B(dut->c_in) + 2 * m, &s.c[m], 2);
#else
  for (int k = 0; k < SA_W; k++) B(dut->a_in)[k] = (uint8_t)s.a[k];
  dut->x_in = (uint8_t)s.b[0];
  dut->y_in = (uint16_t)s.c[0];
#endif
}
static void model_step(const Stim &s) {
#ifdef HEX
  hex_in_t in; memset(&in, 0, sizeof in); in.rst = s.rst;
  for (int u = 0; u < SA_W1; u++) in.a[u] = s.a[u];
  for (int v = 0; v < SA_W2; v++) in.b[v] = s.b[v];
  for (int m = 0; m < NC; m++) in.c[m] = s.c[m];
  hex_step(&M, &in);
#else
  lin_in_t in; memset(&in, 0, sizeof in); in.rst = s.rst;
  for (int k = 0; k < SA_W; k++) in.a[k] = s.a[k];
  in.x = s.b[0]; in.y = s.c[0];
  lin_step(&M, &in);
#endif
}
static void diff(const char *what, int idx, long got, long want) {
  g_diffs++;
  if (g_diffs <= 25)
    printf("DIFF edge %llu [%s] %s[%d]: rtl=%ld model=%ld\n", (unsigned long long)g_edges, g_phase, what, idx, got, want);
}
#define CMP(what, idx, got, want) do { g_checks++; if ((long)(got) != (long)(want)) diff(what, idx, (long)(got), (long)(want)); } while (0)

static void check_state(const char *where) {
  const char *save = g_phase; (void)where;
#ifdef HEX
  const int8_t *ra = (const int8_t *)B(dut->ra_all), *rb = (const int8_t *)B(dut->rb_all);
  const int16_t *rc = (const int16_t *)B(dut->rc_all);   // 2-byte aligned (offset 0 of the port)
  for (int u = 0; u < SA_W1; u++) for (int v = 0; v < SA_W2; v++) {
    int i = u * SA_W2 + v; int16_t r16; memcpy(&r16, (const uint8_t *)rc + 2 * i, 2);
    CMP(where, 3 * i + 0, ra[i], M.cell[u][v].ra);
    CMP(where, 3 * i + 1, rb[i], M.cell[u][v].rb);
    CMP(where, 3 * i + 2, r16,   M.cell[u][v].rc);
  }
  for (int m = 0; m < NC; m++) { int16_t c; memcpy(&c, B(dut->c_out) + 2 * m, 2); CMP("c_out", m, c, hex_c_out(&M, m)); }
  for (int u = 0; u < SA_W1; u++) CMP("a_out", u, (int8_t)B(dut->a_out)[u], hex_a_out(&M, u));
  for (int v = 0; v < SA_W2; v++) CMP("b_out", v, (int8_t)B(dut->b_out)[v], hex_b_out(&M, v));
#else
  const int8_t *ra = (const int8_t *)B(dut->ra_all), *rb = (const int8_t *)B(dut->rb_all);
  for (int k = 0; k < SA_W; k++) {
    int16_t r16; memcpy(&r16, B(dut->rc_all) + 2 * k, 2);
    CMP(where, 3 * k + 0, ra[k], M.cell[k].ra);
    CMP(where, 3 * k + 1, rb[k], M.cell[k].rb);
    CMP(where, 3 * k + 2, r16,   M.cell[k].rc);
  }
  CMP("y_out", 0, (int16_t)dut->y_out, lin_y_out(&M));
  CMP("x_out", 0, (int8_t)dut->x_out, lin_x_out(&M));
#endif
  g_phase = save;
}

struct Outs { int16_t c[15]; int8_t x; };
static Outs read_outs() {
  Outs o; memset(&o, 0, sizeof o);
#ifdef HEX
  for (int m = 0; m < NC; m++) memcpy(&o.c[m], B(dut->c_out) + 2 * m, 2);
#else
  o.c[0] = (int16_t)dut->y_out; o.x = (int8_t)dut->x_out;
#endif
  return o;
}

static void clk_eval(int c) { dut->clk = c; dut->eval(); }

// one full clock cycle with checks; returns the outputs after the rising edge (= "pulse" state)
static Outs cycle(const Stim &s) {
  bool wig = rint_(4) == 0;
  if (wig) {   // clk low: garbage on inputs and rst, nothing may move
    Stim g = random_stim((Dist)rint_(4), rint_(2)); apply(g); dut->eval(); check_state("wiggle-low"); g_glitch++;
  }
  apply(s); dut->eval(); check_state("inputs-low");
  clk_eval(1); model_step(s); g_edges++; if (s.rst) g_rstedges++;
  check_state("edge");
  Outs o = read_outs();
  if (rint_(4) == 0) {  // clk high: garbage on inputs and rst, nothing may move
    Stim g = random_stim((Dist)rint_(4), rint_(2)); apply(g); dut->eval(); check_state("wiggle-high"); g_glitch++;
  }
  clk_eval(0); check_state("negedge");
  return o;
}

// ---------------------------------------------------------------- arbitrary segments
static void arbitrary_segment() {
  g_phase = "arbitrary"; g_arb++;
  int len = 10 + rint_(400);
  Dist d = (Dist)rint_(4);
  bool hold = rint_(8) == 0; Stim held = random_stim(d, 0);
  int rst_left = 0;
  for (int i = 0; i < len; i++) {
    if (rst_left == 0 && rint_(150) == 0) rst_left = 1 + rint_(3);
    Stim s = hold ? held : random_stim(d, 0);
    if (rint_(40) == 0) d = (Dist)rint_(4);
    s.rst = rst_left > 0; if (rst_left > 0) rst_left--;
    cycle(s);
  }
}

static void do_reset(int n) { for (int i = 0; i < n; i++) cycle(random_stim((Dist)rint_(4), 1)); }

// ---------------------------------------------------------------- scheduled problems
static int16_t wrap16(long v) { return (int16_t)(uint16_t)((uint64_t)v & 0xFFFF); }
static int8_t  v8s(Dist d) { return v8(d); }

struct Problem {
  int T = 0;
  std::vector<Stim> in;
  std::vector<Outs> expect;       // expected pins after each edge (pulse t); only checked where `check` is set
  bool ok = true;                 // generator self-consistency (a failure here is a spec finding)
  char why[160] = "";
  int n = 0, p = 0, p2 = 0, s = 0, last_sample = 0, bound = 0;
  void grow(int t) { if (t >= T) { T = t + 1; in.resize(T, zero_stim()); expect.resize(T, Outs()); } }
};

#ifdef HEX
// spec 7
static bool feed_c(Problem &P, int t, int lane, int16_t v, int8_t *sentinel, std::vector<uint8_t> &occ) { (void)sentinel; (void)occ; (void)P; (void)t; (void)lane; (void)v; return true; }
static Problem gen_problem() {
  Problem P; Dist d = (Dist)rint_(4);
  int p1 = 1 + rint_(SA_W1), q1 = SA_W1 - p1 + 1, p2 = 1 + rint_(SA_W2), q2 = SA_W2 - p2 + 1;
  int n = 1 + rint_(1 + rint_(24));
  P.n = n; P.p = p1; P.p2 = p2;
  int s = std::max(std::max(0, p1 - 4), std::max(q2 - 4, std::min(q1, p2) - 4));
  P.s = s;
  static int A[26][26], Bm[26][26], D[26][26];
  memset(A, 0, sizeof A); memset(Bm, 0, sizeof Bm); memset(D, 0, sizeof D);
  for (int i = 1; i <= n; i++) for (int k = 1; k <= n; k++) { int u = i - k + p1 - 1; if (u >= 0 && u < SA_W1) A[i][k] = v8s(d); }
  for (int k = 1; k <= n; k++) for (int j = 1; j <= n; j++) { int v = q2 - 1 - (k - j); if (v >= 0 && v < SA_W2) Bm[k][j] = v8s(d); }
  for (int i = 1; i <= n; i++) for (int j = 1; j <= n; j++) {
    int m = i - j + p1 + SA_W2 - 1 - q2; if (m >= 0 && m < NC) D[i][j] = (d == D_SMALL) ? (int16_t)(rint_(9) - 4) : v16(d);
  }
  std::vector<uint8_t> occA(1), occB(1);   // occupancy sets: (edge, lane)
  std::vector<std::vector<uint8_t>> oa, ob, oc;
  auto occ = [&](std::vector<std::vector<uint8_t>> &o, int t, int lane) -> bool {
    if ((int)o.size() <= t) o.resize(t + 1, std::vector<uint8_t>(16, 0));
    if (o[t][lane]) return false; o[t][lane] = 1; return true; };
  auto fail = [&](const char *w) { P.ok = false; snprintf(P.why, sizeof P.why, "%s (n=%d p1=%d p2=%d W=%dx%d)", w, n, p1, p2, SA_W1, SA_W2); };
  for (int i = 1; i <= n; i++) for (int k = 1; k <= n; k++) {
    int u = i - k + p1 - 1; if (u < 0 || u >= SA_W1) continue;
    int t = i + 2 * k - q2 + 1 + s; if (t < 0) { fail("a feed before edge 0"); continue; }
    if (!occ(oa, t, u)) fail("two a feeds on one lane/edge");
    P.grow(t); P.in[t].a[u] = A[i][k];
  }
  for (int k = 1; k <= n; k++) for (int j = 1; j <= n; j++) {
    int v = q2 - 1 - (k - j); if (v < 0 || v >= SA_W2) continue;
    int t = 2 * k + j - p1 + 1 + s; if (t < 0) { fail("b feed before edge 0"); continue; }
    if (!occ(ob, t, v)) fail("two b feeds on one lane/edge");
    P.grow(t); P.in[t].b[v] = Bm[k][j];
  }
  // results
  struct R { int t, lane; int16_t v; }; std::vector<R> rs_;
  for (int i = 1; i <= n; i++) for (int j = 1; j <= n; j++) {
    long c = D[i][j]; for (int k = 1; k <= n; k++) c += (long)A[i][k] * Bm[k][j];
    int16_t cv = wrap16(c);
    int m = i - j + p1 + SA_W2 - 1 - q2;
    if (m < 0 || m >= NC) { if (cv != 0) fail("nonzero C entry outside the c lanes"); continue; }
    int e = m - (SA_W2 - 1), u0 = std::min(SA_W1 - 1, SA_W2 - 1 + e), ux = std::max(0, e);
    int tf = 2 * i + j + p1 - 1 - u0 + s;
    if (tf < 0) { fail("c feed before edge 0"); continue; }
    if (!occ(oc, tf, m)) fail("two c feeds on one lane/edge");
    P.grow(tf); P.in[tf].c[m] = D[i][j];
    int tr = 2 * i + j + p1 - 1 - ux + s;
    rs_.push_back({tr, m, cv});
    P.last_sample = std::max(P.last_sample, tr + 1);
  }
  int last = P.T; for (auto &r : rs_) last = std::max(last, r.t + 1);
  P.grow(last + 2);
  for (auto &r : rs_) { P.expect[r.t].c[r.lane] = r.v; g_results++; }
  P.bound = 3 * n + std::min(SA_W1, SA_W2) + s;
  return P;
}
#else
// spec 6
static Problem gen_problem() {
  Problem P; Dist d = (Dist)rint_(4);
  int p = 1 + rint_(SA_W), q = SA_W - p + 1, n = 1 + rint_(1 + rint_(40));
  P.n = n; P.p = p;
  int s = std::max(0, std::max(p - 3, q - 3)); P.s = s;
  static int A[42][42]; static int x[42], dd[42];
  memset(A, 0, sizeof A);
  for (int i = 1; i <= n; i++) for (int j = 1; j <= n; j++) { int k = i - j + p; if (k >= 1 && k <= SA_W) A[i][j] = v8s(d); }
  for (int j = 1; j <= n; j++) x[j] = v8s(d);
  for (int i = 1; i <= n; i++) dd[i] = (d == D_SMALL) ? (rint_(9) - 4) : v16(d);
  auto fail = [&](const char *w) { P.ok = false; snprintf(P.why, sizeof P.why, "%s (n=%d p=%d W=%d)", w, n, p, SA_W); };
  std::vector<std::vector<uint8_t>> oa;
  for (int i = 1; i <= n; i++) for (int j = 1; j <= n; j++) {
    int k = i - j + p; if (k < 1 || k > SA_W) continue;
    int t = i + j + s; if (t < 0) { fail("a feed before edge 0"); continue; }
    if ((int)oa.size() <= t) oa.resize(t + 1, std::vector<uint8_t>(16, 0));
    if (oa[t][k - 1]) fail("two a feeds on one lane/edge"); oa[t][k - 1] = 1;
    P.grow(t); P.in[t].a[k - 1] = A[i][j];
  }
  for (int j = 1; j <= n; j++) { int t = 2 * j + 1 - p + s; if (t < 0) { fail("x feed before edge 0"); continue; } P.grow(t); P.in[t].b[0] = x[j]; }
  for (int i = 1; i <= n; i++) { int t = 2 * i + p - SA_W + s; if (t < 0) { fail("y feed before edge 0"); continue; } P.grow(t); P.in[t].c[0] = dd[i]; }
  struct R { int t; int16_t v; }; std::vector<R> ys; std::vector<R> xs;
  for (int i = 1; i <= n; i++) {
    long y = dd[i]; for (int j = 1; j <= n; j++) y += (long)A[i][j] * x[j];
    ys.push_back({2 * i + p - 1 + s, wrap16(y)}); P.last_sample = std::max(P.last_sample, 2 * i + p + s);
  }
  for (int j = 1; j <= n; j++) xs.push_back({2 * j + SA_W - p + s, (int16_t)x[j]});
  int last = P.T; for (auto &r : ys) last = std::max(last, r.t + 1); for (auto &r : xs) last = std::max(last, r.t + 1);
  P.grow(last + 2);
  for (auto &r : ys) { P.expect[r.t].c[0] = r.v; g_results++; }
  for (auto &r : xs) P.expect[r.t].x = (int8_t)r.v;
  P.bound = 2 * n + SA_W + s;
  return P;
}
#endif

static void scheduled_problem() {
  g_phase = "scheduled"; g_sched++;
  Problem P = gen_problem();
  if (!P.ok) { g_diffs++; printf("SPEC-FINDING: schedule generator inconsistent: %s\n", P.why); return; }
  do_reset(1 + rint_(3));                         // edge 0 is the first edge with rst = 0 (spec 4.2)
  int abort_at = rint_(12) == 0 ? rint_(P.T) : -1;
  std::vector<Outs> got;
  for (int t = 0; t < P.T; t++) {
    Stim s = P.in[t];
    if (t == abort_at) { do_reset(1 + rint_(3)); g_prob_abort++; return; }   // reset mid-stream: no result check
    got.push_back(cycle(s));
  }
  bool good = true;
  for (int t = 0; t < P.T; t++) {
    for (int m = 0; m < NC; m++) { g_checks++; if (got[t].c[m] != P.expect[t].c[m]) { good = false; g_diffs++; if (g_diffs <= 25) printf("SCHED-DIFF problem n=%d p=%d p2=%d s=%d pulse %d lane %d: pin=%d expected(spec+arith)=%d\n", P.n, P.p, P.p2, P.s, t, m, got[t].c[m], P.expect[t].c[m]); } }
#ifndef HEX
    g_checks++; if (got[t].x != P.expect[t].x) { good = false; g_diffs++; if (g_diffs <= 25) printf("SCHED-DIFF x_out n=%d p=%d pulse %d: pin=%d expected=%d\n", P.n, P.p, t, got[t].x, P.expect[t].x); }
#endif
  }
  g_checks++; if (P.s == 0 && P.last_sample > P.bound) { good = false; g_diffs++; printf("TIME-BOUND violated: n=%d sample edge %d > %d\n", P.n, P.last_sample, P.bound); }
  if (good) g_prob_ok++;
}

// ---------------------------------------------------------------- main
int main(int argc, char **argv) {
  uint64_t N = 1000000; uint64_t seed = 1;
  for (int i = 1; i < argc; i++) {
    if (!strncmp(argv[i], "+edges=", 7)) N = strtoull(argv[i] + 7, 0, 10);
    else if (!strncmp(argv[i], "+seed=", 6)) seed = strtoull(argv[i] + 6, 0, 10);
  }
  rs ^= seed * 0x9E3779B97F4A7C15ull; for (int i = 0; i < 10; i++) rnd();
  Verilated::commandArgs(argc, argv);
  Verilated::randReset(2); Verilated::randSeed((int)seed);
  dut = new Top;
#ifdef HEX
  hex_init(&M, SA_W1, SA_W2);
  char cfg[64]; snprintf(cfg, sizeof cfg, "sa_hex W1=%d W2=%d", SA_W1, SA_W2);
#else
  lin_init(&M, SA_W);
  char cfg[64]; snprintf(cfg, sizeof cfg, "sa_linear W=%d", SA_W);
#endif
  dut->clk = 0; apply(zero_stim()); dut->eval();
  g_phase = "init-reset";
  { Stim r = random_stim(D_UNI, 1); apply(r); dut->eval(); clk_eval(1); model_step(r); clk_eval(0); }  // aligns DUT's random power-on state
  check_state("after-first-reset");
  g_edges = 0;
  while (g_edges < N) { if (rint_(2)) arbitrary_segment(); else scheduled_problem(); }
  printf("R1 %s seed=%llu: edges=%llu (reset edges %llu) checks=%llu wiggles=%llu arbitrary-segments=%llu scheduled=%llu (checked ok %llu, aborted by reset %llu, results %llu) differences=%llu -> %s\n",
         cfg, (unsigned long long)seed, (unsigned long long)g_edges, (unsigned long long)g_rstedges, (unsigned long long)g_checks,
         (unsigned long long)g_glitch, (unsigned long long)g_arb, (unsigned long long)g_sched, (unsigned long long)g_prob_ok,
         (unsigned long long)g_prob_abort, (unsigned long long)g_results, (unsigned long long)g_diffs, g_diffs ? "FAIL" : "PASS");
  delete dut;
  return g_diffs ? 1 : 0;
}
