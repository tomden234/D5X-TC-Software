// D5X-TC kinematics: linear hexapod delta head (6 carriages) and 3-PRS bed
//
// Copyright (C) 2026  D5X-TC project (Hendrik Schuster, Tom Denner)
//
// SPDX-License-Identifier: AGPL-3.0-or-later
//
// This file is a new file of the D5X-TC fork of Kalico and may be distributed
// under the terms of the GNU Affero General Public License v3 or later. The
// unchanged Kalico files keep their GPLv3 license (see docs/d5x/README.md).
//
// Coordinates of the toolhead trapq (struct coord, see trapq.h):
//   x, y, z  nozzle tip (TCP) of the active tool in the machine world frame
//            (I3 v0.1: world coordinates, RTCP already done by the slicer)
//   a, b     bed angles in degrees: bed normal n = Ry(b) Rx(a) ez
//   i, j     projection of the head tool axis onto world x/y:
//            i = sin(P) cos(Q), j = sin(P) sin(Q) (P = tilt, Q = azimuth)
// The reference implementation is the Python digital twin (d5x_twin, DT1):
//   head:  Hexapod.ik(), carriage joint height zc = Bw.z + sqrt(L^2 - dxy^2)
//   bed:   Bed3PRS.pose(), slider = pivot height relative to the flat bed
// The head yaw is fixed to zero (minimal rotation from ez to the tool axis).

#include <math.h> // sqrt
#include <stddef.h> // offsetof
#include <stdlib.h> // malloc
#include <string.h> // memset
#include "compiler.h" // __visible
#include "itersolve.h" // struct stepper_kinematics
#include "trapq.h" // move_get_coord

#define D5X_ARMS 6
#define D5X_LEGS 3
#define D5X_HULL_MAX 1024
#define DEG (M_PI / 180.)

// Limit table indices (must match klippy/kinematics/d5x.py)
enum {
    LIM_ZC_MIN, LIM_ZC_MAX, LIM_THETA_MAX, LIM_CONE_EFF, LIM_CONE_CAR,
    LIM_AMP_MAX, LIM_TILT_MAX, LIM_SLIDER_MIN, LIM_SLIDER_MAX, LIM_LEAN_MIN,
    LIM_LEAN_MAX, LIM_BED_COND_MAX, LIM_VOL_R, LIM_VOL_H, LIM_CLEARANCE,
    LIM_PLATE_R, LIM_COUNT
};

// Violation bits (same names and order as the twin reason codes, DT1)
enum {
    V_BUILD_VOLUME = 1 << 0, V_BED_TILT = 1 << 1, V_BED_STROKE = 1 << 2,
    V_BED_STRUT = 1 << 3, V_BED_SINGULARITY = 1 << 4,
    V_ANGLE_REPRESENTATION = 1 << 5, V_ARM_REACH = 1 << 6,
    V_ARM_ANGLE = 1 << 7, V_CARRIAGE_STROKE = 1 << 8,
    V_JOINT_EFFECTOR = 1 << 9, V_JOINT_CARRIAGE = 1 << 10,
    V_HEAD_SINGULARITY = 1 << 11, V_COLLISION = 1 << 12,
    V_NUMERIC = 1 << 13,
};

// Check flags
enum {
    CF_VOLUME = 1 << 0, CF_AMPLIFICATION = 1 << 1, CF_BED_COND = 1 << 2,
    CF_COLLISION = 1 << 3,
};

struct d5x_geom {
    // head
    double arm2;
    double cxy[D5X_ARMS][2];        // carriage joint xy, world
    double eff[D5X_ARMS][3];        // effector joint, head frame (z = plane)
    double tool_off[3];             // active tool offset, head frame
    double e[D5X_ARMS][3];          // eff - tool_off
    double axE[D5X_ARMS][3], axC[D5X_ARMS][3];  // joint cone axes
    // bed
    double u[D5X_LEGS][3], t[D5X_LEGS][3];
    double star_r, star_z, pivot_r, strut_len, heave;
    double lam[D5X_LEGS], Minv[2][2];
    double pivot_flat[D5X_LEGS];
    // limits and simplified head hull: points in the head frame relative to
    // the reference nozzle tip (eg the vertices of the convex hull of the
    // CAD head body); checked against the bed plane
    double lim[LIM_COUNT];
    int hull_n;
    double hull[D5X_HULL_MAX][3];
};

struct d5x_bed_state {
    double R[3][3], p[3], yaw, tilt;
    double S[D5X_LEGS][3], dr[D5X_LEGS], slider[D5X_LEGS], lean[D5X_LEGS];
    int ok;
};

struct d5x_head_state {
    double R[3][3], w[D5X_ARMS][3], Bw[D5X_ARMS][3];
    double dx[D5X_ARMS], dy[D5X_ARMS], s[D5X_ARMS], zc[D5X_ARMS];
    double theta[D5X_ARMS];
    int reach_ok;
};


/****************************************************************
 * Small math helpers
 ****************************************************************/

// Minimal rotation that maps ez onto the unit vector n (yaw = 0); same as
// rot_from_z() / rot_tilt() of the twin
static inline void
rot_from_n(double nx, double ny, double nz, double R[3][3])
{
    double k = 1. / (1. + nz);
    R[0][0] = 1. - k * nx * nx; R[0][1] = -k * nx * ny; R[0][2] = nx;
    R[1][0] = -k * nx * ny; R[1][1] = 1. - k * ny * ny; R[1][2] = ny;
    R[2][0] = -nx; R[2][1] = -ny; R[2][2] = nz;
}

static inline void
head_rot(double i, double j, double R[3][3])
{
    double nz2 = 1. - i * i - j * j;
    rot_from_n(i, j, nz2 > 0. ? sqrt(nz2) : 0., R);
}

static inline void
mat_vec(double R[3][3], const double v[3], double out[3])
{
    out[0] = R[0][0] * v[0] + R[0][1] * v[1] + R[0][2] * v[2];
    out[1] = R[1][0] * v[0] + R[1][1] * v[1] + R[1][2] * v[2];
    out[2] = R[2][0] * v[0] + R[2][1] * v[1] + R[2][2] * v[2];
}

static inline double
dot3(const double a[3], const double b[3])
{
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
}

static inline double
angle_deg(const double a[3], const double b[3])
{
    double c = dot3(a, b) / sqrt(dot3(a, a) * dot3(b, b));
    if (c > 1.) c = 1.;
    if (c < -1.) c = -1.;
    return acos(c) / DEG;
}

// Rotation matrix from a rotation vector (radians)
static void
rotvec(const double w[3], double R[3][3])
{
    double th = sqrt(dot3(w, w));
    if (th < 1e-15) {
        memset(R, 0, sizeof(double) * 9);
        R[0][0] = R[1][1] = R[2][2] = 1.;
        return;
    }
    double k[3] = { w[0] / th, w[1] / th, w[2] / th };
    double s = sin(th), c = 1. - cos(th);
    double K[3][3] = { { 0., -k[2], k[1] }, { k[2], 0., -k[0] }
                       , { -k[1], k[0], 0. } };
    int r, q, m;
    for (r = 0; r < 3; r++)
        for (q = 0; q < 3; q++) {
            double kk = 0.;
            for (m = 0; m < 3; m++)
                kk += K[r][m] * K[m][q];
            R[r][q] = (r == q ? 1. : 0.) + s * K[r][q] + c * kk;
        }
}

static void
mat_mul(double A[3][3], double B[3][3], double out[3][3])
{
    double tmp[3][3];
    int r, q;
    for (r = 0; r < 3; r++)
        for (q = 0; q < 3; q++)
            tmp[r][q] = A[r][0] * B[0][q] + A[r][1] * B[1][q]
                + A[r][2] * B[2][q];
    memcpy(out, tmp, sizeof(tmp));
}

// Solve A x = b in place (n <= 6), Gauss with partial pivoting; 0 on success
static int
solve_lin(int n, double A[6][6], double b[6])
{
    int c, r, q;
    for (c = 0; c < n; c++) {
        int piv = c;
        for (r = c + 1; r < n; r++)
            if (fabs(A[r][c]) > fabs(A[piv][c]))
                piv = r;
        if (fabs(A[piv][c]) < 1e-300)
            return -1;
        if (piv != c) {
            for (q = 0; q < n; q++) {
                double tq = A[c][q]; A[c][q] = A[piv][q]; A[piv][q] = tq;
            }
            double tb = b[c]; b[c] = b[piv]; b[piv] = tb;
        }
        for (r = c + 1; r < n; r++) {
            double f = A[r][c] / A[c][c];
            for (q = c; q < n; q++)
                A[r][q] -= f * A[c][q];
            b[r] -= f * b[c];
        }
    }
    for (c = n - 1; c >= 0; c--) {
        double sum = b[c];
        for (q = c + 1; q < n; q++)
            sum -= A[c][q] * b[q];
        b[c] = sum / A[c][c];
    }
    return 0;
}

// Invert a n x n matrix (n <= 6); 0 on success
static int
invert(int n, double A[6][6], double Ainv[6][6])
{
    int c, r;
    for (c = 0; c < n; c++) {
        double M[6][6], b[6];
        memcpy(M, A, sizeof(M));
        for (r = 0; r < n; r++)
            b[r] = (r == c) ? 1. : 0.;
        if (solve_lin(n, M, b))
            return -1;
        for (r = 0; r < n; r++)
            Ainv[r][c] = b[r];
    }
    return 0;
}

// Eigenvalues of a symmetric 3x3 matrix (analytic, ascending)
static void
sym3_eig(double A[3][3], double ev[3])
{
    double p1 = A[0][1] * A[0][1] + A[0][2] * A[0][2] + A[1][2] * A[1][2];
    double q = (A[0][0] + A[1][1] + A[2][2]) / 3.;
    if (p1 < 1e-30) {
        ev[0] = A[0][0]; ev[1] = A[1][1]; ev[2] = A[2][2];
    } else {
        double p2 = (A[0][0] - q) * (A[0][0] - q) + (A[1][1] - q)
            * (A[1][1] - q) + (A[2][2] - q) * (A[2][2] - q) + 2. * p1;
        double p = sqrt(p2 / 6.);
        double B[3][3];
        int r, c;
        for (r = 0; r < 3; r++)
            for (c = 0; c < 3; c++)
                B[r][c] = (A[r][c] - (r == c ? q : 0.)) / p;
        double detB = B[0][0] * (B[1][1] * B[2][2] - B[1][2] * B[2][1])
            - B[0][1] * (B[1][0] * B[2][2] - B[1][2] * B[2][0])
            + B[0][2] * (B[1][0] * B[2][1] - B[1][1] * B[2][0]);
        double rr = detB / 2.;
        double phi = rr <= -1. ? M_PI / 3. : (rr >= 1. ? 0. : acos(rr) / 3.);
        ev[2] = q + 2. * p * cos(phi);
        ev[0] = q + 2. * p * cos(phi + 2. * M_PI / 3.);
        ev[1] = 3. * q - ev[0] - ev[2];
    }
    // sort ascending
    int a, b;
    for (a = 0; a < 2; a++)
        for (b = a + 1; b < 3; b++)
            if (ev[b] < ev[a]) {
                double tv = ev[a]; ev[a] = ev[b]; ev[b] = tv;
            }
}


/****************************************************************
 * Geometry setup
 ****************************************************************/

struct d5x_geom * __visible
d5x_geom_alloc(void)
{
    struct d5x_geom *g = malloc(sizeof(*g));
    memset(g, 0, sizeof(*g));
    return g;
}

void __visible
d5x_geom_free(struct d5x_geom *g)
{
    free(g);
}

static void
update_effector(struct d5x_geom *g)
{
    int k, q;
    for (k = 0; k < D5X_ARMS; k++)
        for (q = 0; q < 3; q++)
            g->e[k][q] = g->eff[k][q] - g->tool_off[q];
}

// carriage_xy: 12 values (x, y per arm), effector_xy: 12 values (head frame)
void __visible
d5x_geom_set_head(struct d5x_geom *g, double arm_length
                  , double joint_plane_height, const double *carriage_xy
                  , const double *effector_xy)
{
    int k;
    g->arm2 = arm_length * arm_length;
    for (k = 0; k < D5X_ARMS; k++) {
        g->cxy[k][0] = carriage_xy[2 * k];
        g->cxy[k][1] = carriage_xy[2 * k + 1];
        g->eff[k][0] = effector_xy[2 * k];
        g->eff[k][1] = effector_xy[2 * k + 1];
        g->eff[k][2] = joint_plane_height;
    }
    update_effector(g);
}

// Offset of the active tool's nozzle relative to the reference nozzle, in
// the head frame (like the twin's tool offsets)
void __visible
d5x_geom_set_tool_offset(struct d5x_geom *g, double ox, double oy, double oz)
{
    g->tool_off[0] = ox;
    g->tool_off[1] = oy;
    g->tool_off[2] = oz;
    update_effector(g);
}

// cones: 36 values: 6 effector-frame cone axes, then 6 world cone axes
void __visible
d5x_geom_set_cone_axes(struct d5x_geom *g, const double *cones)
{
    int k, q;
    for (k = 0; k < D5X_ARMS; k++)
        for (q = 0; q < 3; q++) {
            g->axE[k][q] = cones[3 * k + q];
            g->axC[k][q] = cones[18 + 3 * k + q];
        }
}

void __visible
d5x_geom_set_limits(struct d5x_geom *g, const double *lim, int count)
{
    int k;
    for (k = 0; k < count && k < LIM_COUNT; k++)
        g->lim[k] = lim[k];
}

// pts: count points (x, y, z) of the head hull, head frame, relative to the
// reference nozzle tip
void __visible
d5x_geom_set_hull(struct d5x_geom *g, const double *pts, int count)
{
    int k;
    if (count > D5X_HULL_MAX)
        count = D5X_HULL_MAX;
    for (k = 0; k < count; k++) {
        g->hull[k][0] = pts[3 * k];
        g->hull[k][1] = pts[3 * k + 1];
        g->hull[k][2] = pts[3 * k + 2];
    }
    g->hull_n = count < 0 ? 0 : count;
}

static int bed_solve(struct d5x_geom *g, double a, double b, double heave
                     , struct d5x_bed_state *bs);

// tower_angles: 3 values (deg) of the legs A, B, C
void __visible
d5x_geom_set_bed(struct d5x_geom *g, const double *tower_angles
                 , double star_r, double star_z, double pivot_r
                 , double strut_len, double heave)
{
    int k;
    for (k = 0; k < D5X_LEGS; k++) {
        double ph = tower_angles[k] * DEG;
        g->u[k][0] = cos(ph); g->u[k][1] = sin(ph); g->u[k][2] = 0.;
        g->t[k][0] = -sin(ph); g->t[k][1] = cos(ph); g->t[k][2] = 0.;
    }
    g->star_r = star_r;
    g->star_z = star_z;
    g->pivot_r = pivot_r;
    g->strut_len = strut_len;
    g->heave = heave;
    // Null vector of the 2x3 tangent matrix (eliminates the bed xy shift)
    double r1[3] = { g->t[0][0], g->t[1][0], g->t[2][0] };
    double r2[3] = { g->t[0][1], g->t[1][1], g->t[2][1] };
    g->lam[0] = r1[1] * r2[2] - r1[2] * r2[1];
    g->lam[1] = r1[2] * r2[0] - r1[0] * r2[2];
    g->lam[2] = r1[0] * r2[1] - r1[1] * r2[0];
    // Inverse of sum(t t^T) (2x2)
    double m00 = 0., m01 = 0., m11 = 0.;
    for (k = 0; k < D5X_LEGS; k++) {
        m00 += g->t[k][0] * g->t[k][0];
        m01 += g->t[k][0] * g->t[k][1];
        m11 += g->t[k][1] * g->t[k][1];
    }
    double det = m00 * m11 - m01 * m01;
    g->Minv[0][0] = m11 / det; g->Minv[0][1] = -m01 / det;
    g->Minv[1][0] = -m01 / det; g->Minv[1][1] = m00 / det;
    // Pivot heights of the flat bed (reference of the slider coordinate)
    struct d5x_bed_state bs;
    memset(g->pivot_flat, 0, sizeof(g->pivot_flat));
    bed_solve(g, 0., 0., 0., &bs);
    for (k = 0; k < D5X_LEGS; k++)
        g->pivot_flat[k] = bs.slider[k];
}


/****************************************************************
 * Bed (3-PRS): closed form inverse kinematics
 ****************************************************************/

static inline void
bed_normal(double a, double b, double n[3])
{
    double ca = cos(a * DEG), sa = sin(a * DEG);
    double cb = cos(b * DEG), sb = sin(b * DEG);
    n[0] = sb * ca;
    n[1] = -sa;
    n[2] = cb * ca;
}

// Solve the bed pose for bed angles a, b (deg) and heave. The star joints
// S_k = R sP_k + p must stay in the vertical plane of their leg
// (S_k . t_k = 0); R = Rt Rz(yaw) with Rt the minimal rotation to the bed
// normal. The constraints are linear in (px, py, cos yaw, sin yaw), so the
// solution is closed form (the twin solves the same equations by Newton).
static int
bed_solve(struct d5x_geom *g, double a, double b, double heave
          , struct d5x_bed_state *bs)
{
    double n[3], Rt[3][3];
    bed_normal(a, b, n);
    rot_from_n(n[0], n[1], n[2], Rt);
    double nz = n[2] > 1. ? 1. : (n[2] < -1. ? -1. : n[2]);
    bs->tilt = acos(nz) / DEG;
    double al[D5X_LEGS], be[D5X_LEGS], ga[D5X_LEGS];
    double A = 0., B = 0., C = 0.;
    int k;
    for (k = 0; k < D5X_LEGS; k++) {
        double Ru[3], Rtt[3];
        mat_vec(Rt, g->u[k], Ru);
        mat_vec(Rt, g->t[k], Rtt);
        al[k] = g->star_r * dot3(Ru, g->t[k]);
        be[k] = g->star_r * dot3(Rtt, g->t[k]);
        ga[k] = g->star_z * dot3(n, g->t[k]);
        A += g->lam[k] * al[k];
        B += g->lam[k] * be[k];
        C += g->lam[k] * ga[k];
    }
    double R0 = sqrt(A * A + B * B);
    int ok = 1;
    double yaw = 0.;
    if (R0 < 1e-12 || fabs(C) > R0) {
        ok = 0;
    } else {
        double ph = atan2(B, A), de = acos(-C / R0);
        double y1 = remainder(ph + de, 2. * M_PI);
        double y2 = remainder(ph - de, 2. * M_PI);
        yaw = fabs(y1) <= fabs(y2) ? y1 : y2;
    }
    double c = cos(yaw), s = sin(yaw);
    double gx = 0., gy = 0.;
    for (k = 0; k < D5X_LEGS; k++) {
        double gk = c * al[k] + s * be[k] + ga[k];
        gx += g->t[k][0] * gk;
        gy += g->t[k][1] * gk;
    }
    bs->p[0] = -(g->Minv[0][0] * gx + g->Minv[0][1] * gy);
    bs->p[1] = -(g->Minv[1][0] * gx + g->Minv[1][1] * gy);
    bs->p[2] = heave;
    double Rz[3][3] = { { c, -s, 0. }, { s, c, 0. }, { 0., 0., 1. } };
    mat_mul(Rt, Rz, bs->R);
    bs->yaw = yaw / DEG;
    double ls = g->strut_len;
    for (k = 0; k < D5X_LEGS; k++) {
        double sP[3] = { g->star_r * g->u[k][0], g->star_r * g->u[k][1]
                         , g->star_z };
        double Sk[3];
        mat_vec(bs->R, sP, Sk);
        Sk[0] += bs->p[0]; Sk[1] += bs->p[1]; Sk[2] += bs->p[2];
        memcpy(bs->S[k], Sk, sizeof(Sk));
        double dr = dot3(Sk, g->u[k]) - g->pivot_r;
        bs->dr[k] = dr;
        if (!(fabs(dr) < ls))
            ok = 0;
        double drc = dr > ls ? ls : (dr < -ls ? -ls : dr);
        bs->slider[k] = Sk[2] - sqrt(ls * ls - drc * drc) - g->pivot_flat[k];
        bs->lean[k] = asin(drc / ls) / DEG;
    }
    bs->ok = ok;
    return ok ? 0 : -1;
}

void __visible
d5x_bed_ik(struct d5x_geom *g, double a, double b, double heave, double *out)
{
    // out (25): slider[3], lean[3], R[9], p[3], yaw, tilt, ok, dr[3], unused
    struct d5x_bed_state bs;
    bed_solve(g, a, b, heave, &bs);
    int k, q;
    for (k = 0; k < 3; k++) {
        out[k] = bs.slider[k];
        out[3 + k] = bs.lean[k];
        for (q = 0; q < 3; q++)
            out[6 + 3 * k + q] = bs.R[k][q];
        out[15 + k] = bs.p[k];
        out[21 + k] = bs.dr[k];
    }
    out[18] = bs.yaw;
    out[19] = bs.tilt;
    out[20] = bs.ok;
    out[24] = 0.;
}


/****************************************************************
 * Head (hexapod): inverse kinematics
 ****************************************************************/

static inline double
head_zc(struct d5x_geom *g, const double tcp[3], double R[3][3], int k
        , double *d2_out)
{
    double w[3];
    mat_vec(R, g->e[k], w);
    double dx = g->cxy[k][0] - (tcp[0] + w[0]);
    double dy = g->cxy[k][1] - (tcp[1] + w[1]);
    double d2 = dx * dx + dy * dy;
    if (d2_out)
        *d2_out = d2;
    // out of reach: clamp like the twin (d <= L (1 - 1e-12)); such poses are
    // rejected by the pose check, the clamp only keeps the value finite
    double d2max = g->arm2 * (1. - 1e-12) * (1. - 1e-12);
    return tcp[2] + w[2] + sqrt(g->arm2 - (d2 < d2max ? d2 : d2max));
}

static void
head_solve(struct d5x_geom *g, const double tcp[3], double R[3][3]
           , struct d5x_head_state *hs)
{
    int k;
    memcpy(hs->R, R, sizeof(hs->R));
    double L = sqrt(g->arm2);
    hs->reach_ok = 1;
    for (k = 0; k < D5X_ARMS; k++) {
        double *w = hs->w[k], *Bw = hs->Bw[k];
        mat_vec(R, g->e[k], w);
        Bw[0] = tcp[0] + w[0]; Bw[1] = tcp[1] + w[1]; Bw[2] = tcp[2] + w[2];
        double dx = g->cxy[k][0] - Bw[0], dy = g->cxy[k][1] - Bw[1];
        double d = sqrt(dx * dx + dy * dy);
        if (!(d < L))
            hs->reach_ok = 0;
        double dd = d < L * (1. - 1e-12) ? d : L * (1. - 1e-12);
        hs->dx[k] = dx;
        hs->dy[k] = dy;
        hs->s[k] = sqrt(g->arm2 - dd * dd);
        hs->zc[k] = Bw[2] + hs->s[k];
        hs->theta[k] = asin(dd / L) / DEG;
    }
}

// d zc / d (tcp, world rotation vector), analytic (6x6)
static void
head_jacobian(struct d5x_head_state *hs, double J[6][6])
{
    int k;
    for (k = 0; k < D5X_ARMS; k++) {
        double gv[3] = { hs->dx[k] / hs->s[k], hs->dy[k] / hs->s[k], 1. };
        double *w = hs->w[k];
        J[k][0] = gv[0]; J[k][1] = gv[1]; J[k][2] = gv[2];
        // (w x g)
        J[k][3] = w[1] * gv[2] - w[2] * gv[1];
        J[k][4] = w[2] * gv[0] - w[0] * gv[2];
        J[k][5] = w[0] * gv[1] - w[1] * gv[0];
    }
}

// Worst TCP error per unit carriage error (twin: Hexapod.amplification)
static double
head_amplification(struct d5x_head_state *hs)
{
    double J[6][6], Ji[6][6];
    head_jacobian(hs, J);
    if (invert(6, J, Ji))
        return INFINITY;
    double worst = 0.;
    int sig, k, r;
    for (sig = 0; sig < 64; sig++) {
        double v[3] = { 0., 0., 0. };
        for (k = 0; k < 6; k++) {
            double sg = (sig >> k) & 1 ? 1. : -1.;
            for (r = 0; r < 3; r++)
                v[r] += Ji[r][k] * sg;
        }
        double nv = sqrt(dot3(v, v));
        if (nv > worst)
            worst = nv;
    }
    return worst;
}

// pose: x, y, z, a, b, i, j -> out: 6 carriage joint heights (world z)
void __visible
d5x_head_ik(struct d5x_geom *g, const double *pose, double *zc)
{
    double R[3][3];
    head_rot(pose[5], pose[6], R);
    int k;
    for (k = 0; k < D5X_ARMS; k++)
        zc[k] = head_zc(g, pose, R, k, NULL);
}

// Forward kinematics of the head: 6 carriage heights -> pose. guess and out:
// x, y, z, i, j, yaw(deg). Returns the number of iterations or -1.
int __visible
d5x_head_fk(struct d5x_geom *g, const double *zc, const double *guess
            , double *out)
{
    double tcp[3] = { guess[0], guess[1], guess[2] }, R[3][3], Ry[3][3];
    double n[3] = { guess[3], guess[4], 0. };
    double nz2 = 1. - n[0] * n[0] - n[1] * n[1];
    n[2] = nz2 > 0. ? sqrt(nz2) : 0.;
    rot_from_n(n[0], n[1], n[2], R);
    double yw = guess[5] * DEG;
    double Rz[3][3] = { { cos(yw), -sin(yw), 0. }, { sin(yw), cos(yw), 0. }
                        , { 0., 0., 1. } };
    mat_mul(R, Rz, R);
    int it, k;
    for (it = 0; it < 60; it++) {
        struct d5x_head_state hs;
        head_solve(g, tcp, R, &hs);
        double res[6], maxr = 0.;
        for (k = 0; k < 6; k++) {
            res[k] = -(hs.zc[k] - zc[k]);
            if (fabs(res[k]) > maxr)
                maxr = fabs(res[k]);
        }
        if (maxr < 1e-10)
            break;
        double J[6][6];
        head_jacobian(&hs, J);
        if (solve_lin(6, J, res))
            return -1;
        tcp[0] += res[0]; tcp[1] += res[1]; tcp[2] += res[2];
        double dw[3] = { res[3], res[4], res[5] }, dR[3][3];
        rotvec(dw, dR);
        mat_mul(dR, R, R);
    }
    if (it >= 60)
        return -1;
    out[0] = tcp[0]; out[1] = tcp[1]; out[2] = tcp[2];
    out[3] = R[0][2]; out[4] = R[1][2];
    // yaw: R = R(n) Rz(yaw)
    rot_from_n(R[0][2], R[1][2], R[2][2], Ry);
    double c = Ry[0][0] * R[0][0] + Ry[1][0] * R[1][0] + Ry[2][0] * R[2][0];
    double s = Ry[0][1] * R[0][0] + Ry[1][1] * R[1][0] + Ry[2][1] * R[2][0];
    out[5] = atan2(s, c) / DEG;
    return it;
}

// Forward kinematics of the bed: 3 slider positions -> (a, b, heave).
// guess and out: a, b, heave. Returns the number of iterations or -1.
int __visible
d5x_bed_fk(struct d5x_geom *g, const double *slider, const double *guess
           , double *out)
{
    double x[3] = { guess[0], guess[1], guess[2] };
    int it, k, q;
    for (it = 0; it < 40; it++) {
        struct d5x_bed_state bs;
        bed_solve(g, x[0], x[1], x[2], &bs);
        double r[6], maxr = 0.;
        for (k = 0; k < 3; k++) {
            r[k] = -(bs.slider[k] - slider[k]);
            if (fabs(r[k]) > maxr)
                maxr = fabs(r[k]);
        }
        if (maxr < 1e-10)
            break;
        double J[6][6];
        for (q = 0; q < 3; q++) {
            double xe[3] = { x[0], x[1], x[2] };
            xe[q] += 1e-6;
            struct d5x_bed_state be;
            bed_solve(g, xe[0], xe[1], xe[2], &be);
            for (k = 0; k < 3; k++)
                J[k][q] = (be.slider[k] - bs.slider[k]) / 1e-6;
        }
        if (solve_lin(3, J, r))
            return -1;
        for (q = 0; q < 3; q++)
            x[q] += r[q];
    }
    if (it >= 40)
        return -1;
    out[0] = x[0]; out[1] = x[1]; out[2] = x[2];
    return it;
}


/****************************************************************
 * Pose and segment checks (limits of the twin, DT1)
 ****************************************************************/

static double
bed_condition(struct d5x_geom *g, double a, double b, double heave
              , struct d5x_bed_state *bs0)
{
    // d slider / d (heave, a, b) like Bed3PRS.jacobian (eps 1e-4), 2-norm
    // condition number from the eigenvalues of J^T J
    double J[3][3], JtJ[3][3], ev[3];
    double eps = 1e-4;
    int k, q, m;
    for (q = 0; q < 3; q++) {
        struct d5x_bed_state be;
        bed_solve(g, a + (q == 1 ? eps : 0.), b + (q == 2 ? eps : 0.)
                  , heave + (q == 0 ? eps : 0.), &be);
        for (k = 0; k < 3; k++)
            J[k][q] = (be.slider[k] - bs0->slider[k]) / eps;
    }
    for (k = 0; k < 3; k++)
        for (q = 0; q < 3; q++) {
            double sum = 0.;
            for (m = 0; m < 3; m++)
                sum += J[m][k] * J[m][q];
            JtJ[k][q] = sum;
        }
    sym3_eig(JtJ, ev);
    if (ev[0] <= 0.)
        return INFINITY;
    return sqrt(ev[2] / ev[0]);
}

// Check a pose (x, y, z, a, b, i, j). flags: CF_*. metrics (16):
// [0] max theta, [1] max effector cone angle, [2] max carriage cone angle,
// [3] amplification, [4] bed condition, [5] bed tilt, [6] min slider,
// [7] max slider, [8] min lean, [9] max lean, [10] min zc, [11] max zc,
// [12] bed-frame radius, [13] bed-frame height, [14] min hull clearance,
// [15] bed yaw. Returns the violation bits (V_*).
int __visible
d5x_check_pose(struct d5x_geom *g, const double *pose, int flags
               , double *metrics)
{
    double *lim = g->lim;
    int v = 0, k;
    double m[16];
    memset(m, 0, sizeof(m));
    // bed
    struct d5x_bed_state bs;
    bed_solve(g, pose[3], pose[4], g->heave, &bs);
    if (fabs(fabs(pose[3]) - 90.) < 1.)
        v |= V_ANGLE_REPRESENTATION;
    if (!bs.ok)
        v |= V_BED_STRUT;
    if (bs.tilt > lim[LIM_TILT_MAX] + 1e-9)
        v |= V_BED_TILT;
    m[6] = m[7] = bs.slider[0];
    m[8] = m[9] = bs.lean[0];
    for (k = 0; k < D5X_LEGS; k++) {
        if (bs.slider[k] < lim[LIM_SLIDER_MIN] - 1e-9
            || bs.slider[k] > lim[LIM_SLIDER_MAX] + 1e-9)
            v |= V_BED_STROKE;
        if (bs.lean[k] < lim[LIM_LEAN_MIN] || bs.lean[k] > lim[LIM_LEAN_MAX])
            v |= V_BED_STRUT;
        if (bs.slider[k] < m[6]) m[6] = bs.slider[k];
        if (bs.slider[k] > m[7]) m[7] = bs.slider[k];
        if (bs.lean[k] < m[8]) m[8] = bs.lean[k];
        if (bs.lean[k] > m[9]) m[9] = bs.lean[k];
    }
    m[5] = bs.tilt;
    m[15] = bs.yaw;
    if (flags & CF_BED_COND) {
        m[4] = bed_condition(g, pose[3], pose[4], g->heave, &bs);
        if (!(m[4] <= lim[LIM_BED_COND_MAX]))
            v |= V_BED_SINGULARITY;
    }
    // head
    double R[3][3];
    head_rot(pose[5], pose[6], R);
    struct d5x_head_state hs;
    head_solve(g, pose, R, &hs);
    if (!hs.reach_ok)
        v |= V_ARM_REACH;
    m[10] = m[11] = hs.zc[0];
    double L = sqrt(g->arm2);
    for (k = 0; k < D5X_ARMS; k++) {
        if (hs.theta[k] > m[0]) m[0] = hs.theta[k];
        if (hs.zc[k] < m[10]) m[10] = hs.zc[k];
        if (hs.zc[k] > m[11]) m[11] = hs.zc[k];
        double arm[3] = { hs.dx[k] / L, hs.dy[k] / L, hs.s[k] / L };
        // effector frame: R^T arm
        double armE[3] = {
            R[0][0] * arm[0] + R[1][0] * arm[1] + R[2][0] * arm[2],
            R[0][1] * arm[0] + R[1][1] * arm[1] + R[2][1] * arm[2],
            R[0][2] * arm[0] + R[1][2] * arm[1] + R[2][2] * arm[2] };
        double ae = angle_deg(armE, g->axE[k]);
        double ac = angle_deg(arm, g->axC[k]);
        if (ae > m[1]) m[1] = ae;
        if (ac > m[2]) m[2] = ac;
    }
    if (m[0] > lim[LIM_THETA_MAX])
        v |= V_ARM_ANGLE;
    if (m[10] < lim[LIM_ZC_MIN] || m[11] > lim[LIM_ZC_MAX])
        v |= V_CARRIAGE_STROKE;
    if (m[1] > lim[LIM_CONE_EFF])
        v |= V_JOINT_EFFECTOR;
    if (m[2] > lim[LIM_CONE_CAR])
        v |= V_JOINT_CARRIAGE;
    if ((flags & CF_AMPLIFICATION) && hs.reach_ok) {
        m[3] = head_amplification(&hs);
        if (!(m[3] <= lim[LIM_AMP_MAX]))
            v |= V_HEAD_SINGULARITY;
    }
    // TCP in bed coordinates
    double dp[3] = { pose[0] - bs.p[0], pose[1] - bs.p[1], pose[2] - bs.p[2] };
    double pb[3] = {
        bs.R[0][0] * dp[0] + bs.R[1][0] * dp[1] + bs.R[2][0] * dp[2],
        bs.R[0][1] * dp[0] + bs.R[1][1] * dp[1] + bs.R[2][1] * dp[2],
        bs.R[0][2] * dp[0] + bs.R[1][2] * dp[1] + bs.R[2][2] * dp[2] };
    m[12] = sqrt(pb[0] * pb[0] + pb[1] * pb[1]);
    m[13] = pb[2];
    if (flags & CF_VOLUME) {
        if (m[12] > lim[LIM_VOL_R] + 1e-9 || pb[2] < -1e-9
            || pb[2] > lim[LIM_VOL_H] + 1e-9)
            v |= V_BUILD_VOLUME;
    }
    // simplified collision check: head hull points vs the bed plate (plane
    // of the print surface within the plate radius + clearance)
    m[14] = INFINITY;
    if (g->hull_n) {
        double rlim = lim[LIM_PLATE_R] + lim[LIM_CLEARANCE];
        for (k = 0; k < g->hull_n; k++) {
            double hv[3] = { g->hull[k][0] - g->tool_off[0]
                             , g->hull[k][1] - g->tool_off[1]
                             , g->hull[k][2] - g->tool_off[2] };
            double w[3];
            mat_vec(R, hv, w);
            double q[3] = { pose[0] + w[0] - bs.p[0], pose[1] + w[1] - bs.p[1]
                            , pose[2] + w[2] - bs.p[2] };
            double hb = bs.R[0][2] * q[0] + bs.R[1][2] * q[1]
                + bs.R[2][2] * q[2];
            if (hb >= m[14])
                continue;
            double xb = bs.R[0][0] * q[0] + bs.R[1][0] * q[1]
                + bs.R[2][0] * q[2];
            double yb = bs.R[0][1] * q[0] + bs.R[1][1] * q[1]
                + bs.R[2][1] * q[2];
            if (xb * xb + yb * yb <= rlim * rlim)
                m[14] = hb;
        }
        if ((flags & CF_COLLISION) && m[14] < lim[LIM_CLEARANCE])
            v |= V_COLLISION;
    }
    for (k = 0; k < 7; k++)
        if (!isfinite(pose[k]))
            v |= V_NUMERIC;
    if (metrics)
        memcpy(metrics, m, sizeof(m));
    return v;
}

// Joint positions of a pose: out (9): 6 carriage heights, 3 sliders
void __visible
d5x_joints(struct d5x_geom *g, const double *pose, double *out)
{
    d5x_head_ik(g, pose, out);
    struct d5x_bed_state bs;
    bed_solve(g, pose[3], pose[4], g->heave, &bs);
    out[6] = bs.slider[0];
    out[7] = bs.slider[1];
    out[8] = bs.slider[2];
}

// Check a straight segment of the trapq coordinates (linear interpolation of
// all 7 coordinates, like the trapq) at `samples` + 1 points. move_d: length
// of the segment in the move's distance unit. out (4): max |d carriage| per
// unit distance, max |d slider| per unit distance, index of the first
// failing sample (-1 if none), number of samples. Returns the OR of the
// violation bits of all samples.
int __visible
d5x_check_segment(struct d5x_geom *g, const double *start, const double *end
                  , double move_d, int samples, int flags, double *out)
{
    if (samples < 1)
        samples = 1;
    int v = 0, s, k, first = -1;
    double prev[9], cur[9], pose[7];
    double rc = 0., rs = 0.;
    for (s = 0; s <= samples; s++) {
        double f = (double)s / samples;
        for (k = 0; k < 7; k++)
            pose[k] = start[k] + (end[k] - start[k]) * f;
        int pv = d5x_check_pose(g, pose, (s == 0 || s == samples) ? flags
                                : (flags & ~CF_AMPLIFICATION), NULL);
        if (pv && first < 0)
            first = s;
        v |= pv;
        d5x_joints(g, pose, cur);
        if (s > 0 && move_d > 0.) {
            double ds = move_d / samples;
            for (k = 0; k < 6; k++)
                if (fabs(cur[k] - prev[k]) / ds > rc)
                    rc = fabs(cur[k] - prev[k]) / ds;
            for (k = 6; k < 9; k++)
                if (fabs(cur[k] - prev[k]) / ds > rs)
                    rs = fabs(cur[k] - prev[k]) / ds;
        }
        memcpy(prev, cur, sizeof(cur));
    }
    out[0] = rc;
    out[1] = rs;
    out[2] = first;
    out[3] = samples + 1;
    return v;
}


/****************************************************************
 * Stepper kinematics (itersolve callbacks)
 ****************************************************************/

struct d5x_carriage_stepper {
    struct stepper_kinematics sk;
    struct d5x_geom *g;
    int idx;
};

static double
d5x_carriage_calc_position(struct stepper_kinematics *sk, struct move *m
                           , double move_time)
{
    struct d5x_carriage_stepper *cs = container_of(
        sk, struct d5x_carriage_stepper, sk);
    struct coord c = move_get_coord(m, move_time);
    double R[3][3];
    head_rot(c.i, c.j, R);
    double tcp[3] = { c.x, c.y, c.z };
    return head_zc(cs->g, tcp, R, cs->idx, NULL);
}

struct stepper_kinematics * __visible
d5x_carriage_stepper_alloc(struct d5x_geom *g, int idx)
{
    struct d5x_carriage_stepper *cs = malloc(sizeof(*cs));
    memset(cs, 0, sizeof(*cs));
    cs->g = g;
    cs->idx = idx;
    cs->sk.calc_position_cb = d5x_carriage_calc_position;
    cs->sk.active_flags = AF_X | AF_Y | AF_Z | AF_I | AF_J;
    return &cs->sk;
}

struct d5x_slider_stepper {
    struct stepper_kinematics sk;
    struct d5x_geom *g;
    int idx;
    // cache of the last bed solution (the bed angles change slowly)
    double last_a, last_b, last_pos;
    int have_last;
};

static double
d5x_slider_calc_position(struct stepper_kinematics *sk, struct move *m
                         , double move_time)
{
    struct d5x_slider_stepper *ss = container_of(
        sk, struct d5x_slider_stepper, sk);
    struct coord c = move_get_coord(m, move_time);
    if (ss->have_last && c.a == ss->last_a && c.b == ss->last_b)
        return ss->last_pos;
    struct d5x_bed_state bs;
    bed_solve(ss->g, c.a, c.b, ss->g->heave, &bs);
    ss->last_a = c.a;
    ss->last_b = c.b;
    ss->last_pos = bs.slider[ss->idx];
    ss->have_last = 1;
    return ss->last_pos;
}

struct stepper_kinematics * __visible
d5x_slider_stepper_alloc(struct d5x_geom *g, int idx)
{
    struct d5x_slider_stepper *ss = malloc(sizeof(*ss));
    memset(ss, 0, sizeof(*ss));
    ss->g = g;
    ss->idx = idx;
    ss->sk.calc_position_cb = d5x_slider_calc_position;
    ss->sk.active_flags = AF_A | AF_B;
    return &ss->sk;
}

// Invalidate cached bed solutions after a geometry change
void __visible
d5x_slider_stepper_reset(struct stepper_kinematics *sk)
{
    struct d5x_slider_stepper *ss = container_of(
        sk, struct d5x_slider_stepper, sk);
    ss->have_last = 0;
}

// Stepper position for a pose (x, y, z, a, b, i, j) without itersolve
double __visible
d5x_stepper_calc_pose(struct stepper_kinematics *sk, const double *pose)
{
    struct move m;
    memset(&m, 0, sizeof(m));
    int k;
    for (k = 0; k < TRAPQ_NUM_AXES; k++)
        m.start_pos.axis[k] = pose[k];
    m.move_t = 1000.;
    return sk->calc_position_cb(sk, &m, 500.);
}
