// SPDX-License-Identifier: AGPL-3.0-or-later
// Minimal stand-in for the AP9 trapq (7 coordinates); only static poses are evaluated here.
#pragma once
#define TRAPQ_NUM_AXES 7
struct coord { union { struct { double x, y, z, a, b, i, j; }; double axis[TRAPQ_NUM_AXES]; }; };
struct move { double move_t; struct coord start_pos; };
static inline struct coord move_get_coord(struct move *m, double t) { (void)t; return m->start_pos; }
