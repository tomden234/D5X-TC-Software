// DTC virtual board (simulation only): replaces src/linux/gpio.c
//
// SPDX-License-Identifier: GPL-3.0-or-later
//
// No hardware: step pins are counted, endstops trigger from the counted
// position, heater pins feed a simple thermal model (see analog.c).
// The wiring of the virtual machine is read from $D5X_SIM_RIG:
//   axis   <step_gpio> <dir_gpio> <stop_gpio> <steps_to_endstop>
//   heater <heater_gpio> <analog_channel> <gain_K> <tau_s>
//   probe  <probe_gpio>  (bed probe from ~/.dtc-sim/bed_probe)
//   xyprobe <gpio>      (separate contact pin from ~/.dtc-sim/xy_probe)

#include <fcntl.h>
#include <math.h> // fabs
#include <limits.h>
#include <stdint.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>
#include <stdio.h> // fopen
#include <stdlib.h> // getenv
#include <time.h> // clock_gettime
#include "command.h" // shutdown
#include "gpio.h" // gpio_out_write
#include "internal.h" // MAX_GPIO_LINES
#include "sched.h" // sched_shutdown

DECL_ENUMERATION_RANGE("pin", "gpio0", GPIO(0, 0), MAX_GPIO_LINES);

struct gpio_line {
    int state;
    int step_axis;      // axis index + 1 if this is a step pin
    int stop_axis;      // axis index + 1 if this is an endstop pin
    double high_since;  // for the heater duty cycle
    double high_time;
    int is_heater;
    int is_probe;
};
static struct gpio_line gpio_lines[MAX_GPIO_LINES];

struct sim_axis { int dir_pin; long pos, trigger; };
static struct sim_axis axes[16];
static int axis_count;
static int64_t *tower_steps;
static char simulation_paths[3][PATH_MAX];

struct sim_heater { int pin, adc; double gain, tau, temp, last, duty_avg; };
static struct sim_heater heaters[8];
static int heater_count, rig_loaded;

static double
now_s(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec + ts.tv_nsec * 1e-9;
}

static void
load_simulation_paths(void)
{
    const char *home = getenv("HOME");
    if (!home)
        return;
    char dir[PATH_MAX];
    int written = snprintf(dir, sizeof(dir), "%s/.dtc-sim", home);
    if (written < 0 || (size_t)written >= sizeof(dir))
        return;
    mkdir(dir, 0700);
    const char *names[] = {"bed_probe", "xy_probe", "tower_steps"};
    for (int i = 0; i < 3; i++)
        if (snprintf(simulation_paths[i], sizeof(simulation_paths[i]), "%s/%s",
                     dir, names[i]) >= (int)sizeof(simulation_paths[i]))
            simulation_paths[i][0] = 0;
}

// Signed distance in steps from each carriage to its own upper endstop.
static void
load_tower_positions(void)
{
    if (axis_count != 3)
        return;
    int fd = open(simulation_paths[2], O_RDWR | O_CREAT, 0600);
    if (fd < 0)
        return;
    struct stat st;
    size_t size = 3 * sizeof(*tower_steps);
    int reuse = !fstat(fd, &st) && (size_t)st.st_size == size;
    if (!reuse && ftruncate(fd, size)) {
        close(fd);
        return;
    }
    void *map = mmap(NULL, size, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
    close(fd);
    if (map == MAP_FAILED)
        return;
    tower_steps = map;
    for (int i = 0; i < axis_count; i++) {
        struct sim_axis *a = &axes[i];
        if (reuse && tower_steps[i] >= -97 && tower_steps[i] <= 100000)
            a->pos = a->trigger - tower_steps[i];
        tower_steps[i] = a->trigger - a->pos;
    }
}

static void
load_rig(void)
{
    if (rig_loaded)
        return;
    rig_loaded = 1;
    const char *path = getenv("D5X_SIM_RIG");
    FILE *f = path ? fopen(path, "r") : NULL;
    if (!f)
        return;
    char line[160];
    while (fgets(line, sizeof(line), f)) {
        int a, b, c;
        long steps;
        double gain, tau;
        if (sscanf(line, "axis %d %d %d %ld", &a, &b, &c, &steps) == 4
            && axis_count < 16) {
            axes[axis_count] = (struct sim_axis){ .dir_pin = b,
                                                  .trigger = steps };
            gpio_lines[a].step_axis = axis_count + 1;
            gpio_lines[c].stop_axis = axis_count + 1;
            axis_count++;
        } else if (sscanf(line, "xyprobe %d", &a) == 1 && a >= 0 && a < MAX_GPIO_LINES) {
            gpio_lines[a].is_probe = 2;
        } else if (sscanf(line, "probe %d", &a) == 1 && a >= 0 && a < MAX_GPIO_LINES) {
            gpio_lines[a].is_probe = 1;
        } else if (sscanf(line, "heater %d %d %lf %lf", &a, &b, &gain, &tau)
                   == 4 && heater_count < 8) {
            heaters[heater_count++] = (struct sim_heater){
                .pin = a, .adc = b, .gain = gain, .tau = tau, .temp = 22. };
            gpio_lines[a].is_heater = 1;
        }
    }
    fclose(f);
    load_simulation_paths();
    load_tower_positions();
}

// Simulation only: the twin writes a factor into /tmp/d5x_heat_x to let the heaters warm up faster
// ("skip heating" button); no file or a factor below 1 means real time.
static double
heat_factor(void)
{
    static double v = 1., checked;
    double t = now_s();
    if (t - checked < .5)
        return v;
    checked = t;
    v = 1.;
    FILE *f = fopen("/tmp/d5x_heat_x", "r");
    if (f) {
        double x;
        if (fscanf(f, "%lf", &x) == 1 && x >= 1. && x <= 1000.)
            v = x;
        fclose(f);
    }
    return v;
}

// Heater speed-up applies fully from this drive on (K between the temperature the duty would reach and now)
#define HEAT_FAST_FROM 25.
#define HEAT_FAST_SPAN 50.
#define HEAT_AVG_S 4.

// Temperature of the sensor on the given analog channel (used by analog.c)
double
d5x_sim_temperature(int channel)
{
    load_rig();
    int i;
    for (i=0; i<heater_count; i++) {
        struct sim_heater *h = &heaters[i];
        if (h->adc != channel)
            continue;
        struct gpio_line *line = &gpio_lines[h->pin];
        double t = now_s(), dt = t - h->last;
        if (!h->last) {
            h->last = t;
            return h->temp;
        }
        if (dt < .05)
            return h->temp;
        double on = line->high_time;
        if (line->state) {
            on += t - line->high_since;
            line->high_since = t;
        }
        line->high_time = 0.;
        double duty = on / dt;
        if (duty > 1.)
            duty = 1.;
        // After a stall of the PC (0.3 s are 30 s at 100x) the heater pin was simply left on or off. Counting all of
        // that as heating time threw the nozzle over its limit ("ADC out of range"): count 2 s at most.
        if (dt > 2.)
            dt = 2.;
        // Faster heating (simulation only, factor from the twin) only where the heater drives hard: with the
        // whole model faster, Klipper's PID (tuned for the real, slow heater) swung 216..224 C at 220 and
        // M109 never finished (Tom 21.12.: 5x while heating hangs, no lines). Near its balance the heater now
        // reacts in real time, so the controller settles as on the machine.
        // the drive is judged on the duty averaged over HEAT_AVG_S: the PWM of a settling PID swings 0..1 within
        // a second (instantaneous drive always large, measured: bang-bang around the target with factor 5)
        // heat-model-begin (test/d5x/test_sim_heizmodell.py compiles this block)
        double k = dt / HEAT_AVG_S;
        h->duty_avg += (duty - h->duty_avg) * (k > 1. ? 1. : k);
        double drive = 22. + h->duty_avg * h->gain - h->temp;
        double w = (fabs(drive) - HEAT_FAST_FROM) / HEAT_FAST_SPAN;
        if (w < 0.)
            w = 0.;
        if (w > 1.)
            w = 1.;
        double step = dt * (1. + (heat_factor() - 1.) * w) / h->tau;
        if (step > 1.)
            step = 1.;
        h->temp += (22. + duty * h->gain - h->temp) * step;
        // heat-model-end
        h->last = t;
        return h->temp;
    }
    return 22.;
}

static void
set_line(struct gpio_line *line, int val)
{
    val = !!val;
    if (val == line->state)
        return;
    line->state = val;
    if (line->step_axis && val) {
        struct sim_axis *a = &axes[line->step_axis - 1];
        a->pos += gpio_lines[a->dir_pin].state ? 1 : -1;
        // hard stop at the switch: after a stall of the PC the late steps drove each carriage a different
        // distance (up to 8 mm) past its switch, and the calibration at the top failed
        if (a->pos > a->trigger)
            a->pos = a->trigger;
        if (tower_steps)
            __atomic_store_n(&tower_steps[line->step_axis - 1], a->trigger - a->pos,
                             __ATOMIC_RELAXED);
    }
    if (line->is_heater) {
        if (val)
            line->high_since = now_s();
        else
            line->high_time += now_s() - line->high_since;
    }
}

struct gpio_out
gpio_out_setup(uint32_t pin, uint8_t val)
{
    if (pin >= ARRAY_SIZE(gpio_lines))
        shutdown("Not an output pin");
    load_rig();
    struct gpio_out g = { .line = &gpio_lines[pin] };
    gpio_out_reset(g, val);
    return g;
}

void
gpio_out_reset(struct gpio_out g, uint8_t val)
{
    set_line(g.line, val);
}

void
gpio_out_write(struct gpio_out g, uint8_t val)
{
    set_line(g.line, val);
}

void
gpio_out_toggle_noirq(struct gpio_out g)
{
    set_line(g.line, !g.line->state);
}

void
gpio_out_toggle(struct gpio_out g)
{
    gpio_out_toggle_noirq(g);
}

struct gpio_in
gpio_in_setup(uint32_t pin, int8_t pull_up)
{
    if (pin >= ARRAY_SIZE(gpio_lines))
        shutdown("Not an input pin");
    load_rig();
    return (struct gpio_in){ .line = &gpio_lines[pin] };
}

void
gpio_in_reset(struct gpio_in g, int8_t pull_up)
{
}

static uint8_t
probe_state(int channel)
{
    static uint8_t state[2];
    static double checked[2];
    int i = channel - 1;
    double t = now_s();
    if (t - checked[i] < .0005)
        return state[i];
    checked[i] = t;
    FILE *f = fopen(simulation_paths[i], "r");
    state[i] = 0;
    if (f) {
        state[i] = fgetc(f) == '1';
        fclose(f);
    }
    return state[i];
}

uint8_t
gpio_in_read(struct gpio_in g)
{
    if (g.line->is_probe)
        return probe_state(g.line->is_probe);
    if (!g.line->stop_axis)
        return 0;
    struct sim_axis *a = &axes[g.line->stop_axis - 1];
    return a->pos >= a->trigger;
}
