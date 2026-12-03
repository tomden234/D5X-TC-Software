// SPDX-License-Identifier: AGPL-3.0-or-later
// Minimal stand-in, see trapq.h. The step generation itself is not part of the cross-check.
#pragma once
enum { AF_X = 1, AF_Y = 2, AF_Z = 4, AF_A = 8, AF_B = 16, AF_I = 32, AF_J = 64 };
struct move;
struct stepper_kinematics;
typedef double (*sk_calc_callback)(struct stepper_kinematics *sk, struct move *m, double t);
struct stepper_kinematics { sk_calc_callback calc_position_cb; int active_flags; };
