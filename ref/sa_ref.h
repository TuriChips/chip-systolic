/* Reference model of the systolic arrays (spec §2, §4, §5). Beru, R1.
 * Written from spec §2 (pins, cell numbering, entry/exit cells) and §4.1/§5 (the cell) ONLY.
 * It does not use the §6/§7 schedules and was not derived from the Verilog.
 * Plain C99. State is "the registers after the last rising edge". */
#ifndef SA_REF_H
#define SA_REF_H
#include <stdint.h>

#define SA_MAXW 8
#ifdef __cplusplus
extern "C" {
#endif

/* §4.1: one cell. RC' = (c + sext(a)*sext(b)) mod 2^16 ; RA' = a ; RB' = b. rst zeroes (§5). */
typedef struct { int8_t ra, rb; int16_t rc; } ips_t;
ips_t ips_next(ips_t cur, int rst, int8_t a, int8_t b, int16_t c);

/* §2.1: sa_linear. Cells k = 1..W stored at index k-1. */
typedef struct { int W; ips_t cell[SA_MAXW]; } lin_t;
typedef struct { int8_t a[SA_MAXW]; int8_t x; int16_t y; int rst; } lin_in_t;
void lin_init(lin_t *m, int W);                    /* power-on state is all zero (as after reset) */
void lin_step(lin_t *m, const lin_in_t *in);       /* one rising edge */
int16_t lin_y_out(const lin_t *m);                 /* cell 1's RC */
int8_t  lin_x_out(const lin_t *m);                 /* cell W's RB */

/* §2.2: sa_hex. Cell (u,v) at [u][v]. Lanes m = 0..W1+W2-2. */
typedef struct { int W1, W2; ips_t cell[SA_MAXW][SA_MAXW]; } hex_t;
typedef struct { int8_t a[SA_MAXW]; int8_t b[SA_MAXW]; int16_t c[2*SA_MAXW-1]; int rst; } hex_in_t;
void hex_init(hex_t *m, int W1, int W2);
void hex_step(hex_t *m, const hex_in_t *in);
int16_t hex_c_out(const hex_t *m, int lane);       /* RC of the exit cell of lane m's diagonal */
int8_t  hex_a_out(const hex_t *m, int u);          /* RA of cell (u, W2-1) */
int8_t  hex_b_out(const hex_t *m, int v);          /* RB of cell (W1-1, v) */

#ifdef __cplusplus
}
#endif

#endif
