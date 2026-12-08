/* Reference model of the systolic arrays. See sa_ref.h. */
#include <string.h>
#include "sa_ref.h"

ips_t ips_next(ips_t cur, int rst, int8_t a, int8_t b, int16_t c)
{
    ips_t n;
    (void)cur;                       /* the cell's next state depends on inputs only (§4.1), not on RA/RB */
    if (rst) { n.ra = 0; n.rb = 0; n.rc = 0; return n; }
    n.ra = a;
    n.rb = b;
    int32_t s = (int32_t)c + (int32_t)a * (int32_t)b;   /* exact, |s| < 2^17 */
    n.rc = (int16_t)(uint16_t)((uint32_t)s & 0xFFFFu);   /* mod 2^16, two's complement */
    return n;
}

void lin_init(lin_t *m, int W) { memset(m, 0, sizeof *m); m->W = W; }

void lin_step(lin_t *m, const lin_in_t *in)
{
    lin_t o = *m;                                        /* all registers update together */
    for (int k = 1; k <= m->W; k++) {
        int8_t  a = in->a[k - 1];                        /* lane k-1 is cell k's A */
        int8_t  b = (k == 1)    ? in->x : o.cell[k - 2].rb;   /* x enters cell 1; B flows left to right */
        int16_t c = (k == m->W) ? in->y : o.cell[k].rc;       /* y enters cell W; C flows right to left */
        m->cell[k - 1] = ips_next(o.cell[k - 1], in->rst, a, b, c);
    }
}
int16_t lin_y_out(const lin_t *m) { return m->cell[0].rc; }
int8_t  lin_x_out(const lin_t *m) { return m->cell[m->W - 1].rb; }

void hex_init(hex_t *m, int W1, int W2) { memset(m, 0, sizeof *m); m->W1 = W1; m->W2 = W2; }

static int imin(int a, int b) { return a < b ? a : b; }
static int imax(int a, int b) { return a > b ? a : b; }

void hex_step(hex_t *m, const hex_in_t *in)
{
    hex_t o = *m;
    int W1 = m->W1, W2 = m->W2;
    /* Entry cell of each c lane (§2.2): diagonal e = lane - (W2-1), cell (u0, u0-e), u0 = min(W1-1, W2-1+e). */
    int entry_lane[SA_MAXW][SA_MAXW];
    for (int u = 0; u < W1; u++) for (int v = 0; v < W2; v++) entry_lane[u][v] = -1;
    for (int lane = 0; lane < W1 + W2 - 1; lane++) {
        int e = lane - (W2 - 1);
        int u0 = imin(W1 - 1, W2 - 1 + e);
        entry_lane[u0][u0 - e] = lane;
    }
    for (int u = 0; u < W1; u++) for (int v = 0; v < W2; v++) {
        int8_t  a = (v == 0) ? in->a[u] : o.cell[u][v - 1].ra;       /* A flows along +v, enters at v = 0 */
        int8_t  b = (u == 0) ? in->b[v] : o.cell[u - 1][v].rb;       /* B flows along +u, enters at u = 0 */
        int16_t c = (entry_lane[u][v] >= 0) ? in->c[entry_lane[u][v]]  /* entry cell: from the pin */
                                            : o.cell[u + 1][v + 1].rc; /* else from (u+1,v+1): C moves to (u-1,v-1) */
        m->cell[u][v] = ips_next(o.cell[u][v], in->rst, a, b, c);
    }
}
int16_t hex_c_out(const hex_t *m, int lane)
{
    int e = lane - (m->W2 - 1);
    return m->cell[imax(0, e)][imax(0, -e)].rc;                      /* exit cell (max(0,e), max(0,-e)) */
}
int8_t hex_a_out(const hex_t *m, int u) { return m->cell[u][m->W2 - 1].ra; }
int8_t hex_b_out(const hex_t *m, int v) { return m->cell[m->W1 - 1][v].rb; }
