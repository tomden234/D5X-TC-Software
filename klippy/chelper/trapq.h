#ifndef TRAPQ_H
#define TRAPQ_H

#include "list.h" // list_node

// D5X: the coordinate carries four additional synchronous axes (bed angles
// a/b in degrees and the head tool-axis projection i/j, see kin_d5x.c). They
// are interpolated with the same velocity profile as x/y/z. All other
// kinematics ignore them; trapq_append() sets them to zero.
#define TRAPQ_NUM_AXES 7
#define TRAPQ_NUM_EXTRA_AXES 4

struct coord {
    union {
        struct {
            double x, y, z;
            double a, b, i, j; // D5X: synchronous extra axes
        };
        double axis[TRAPQ_NUM_AXES];
    };
};

struct move {
    double print_time, move_t;
    double start_v, half_accel;
    struct coord start_pos, axes_r;

    struct list_node node;
};

struct trapq {
    struct list_head moves, history;
};

struct pull_move {
    double print_time, move_t;
    double start_v, accel;
    double start_x, start_y, start_z;
    double x_r, y_r, z_r;
    // D5X: synchronous extra axes (a, b, i, j)
    double start_ex[TRAPQ_NUM_EXTRA_AXES], ex_r[TRAPQ_NUM_EXTRA_AXES];
};

struct move *move_alloc(void);
double move_get_distance(struct move *m, double move_time);
struct coord move_get_coord(struct move *m, double move_time);
struct trapq *trapq_alloc(void);
void trapq_free(struct trapq *tq);
void trapq_check_sentinels(struct trapq *tq);
void trapq_add_move(struct trapq *tq, struct move *m);
void trapq_append(struct trapq *tq, double print_time
                  , double accel_t, double cruise_t, double decel_t
                  , double start_pos_x, double start_pos_y, double start_pos_z
                  , double axes_r_x, double axes_r_y, double axes_r_z
                  , double start_v, double cruise_v, double accel);
// D5X: variants that take all TRAPQ_NUM_AXES coordinates
void trapq_append_axes(struct trapq *tq, double print_time
                       , double accel_t, double cruise_t, double decel_t
                       , const double *start_pos, const double *axes_r
                       , double start_v, double cruise_v, double accel);
void trapq_set_position_axes(struct trapq *tq, double print_time
                             , const double *pos);
void trapq_finalize_moves(struct trapq *tq, double print_time
                          , double clear_history_time);
void trapq_set_position(struct trapq *tq, double print_time
                        , double pos_x, double pos_y, double pos_z);
int trapq_extract_old(struct trapq *tq, struct pull_move *p, int max
                      , double start_time, double end_time);

#endif // trapq.h
