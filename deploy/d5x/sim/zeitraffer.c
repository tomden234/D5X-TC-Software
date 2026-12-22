// Zeitraffer: one clock for the whole simulated printer (simulation only, never on the real machine).
//
// Tom 21.12.2026 (Issue 43): "5x soll NUR die Zeit 5x schneller machen, sonst nichts." Before, 5x in the twin was
// three separate things: speed factor M220 500 %, higher velocity/acceleration limits, and a heater factor that the
// twin switched on and off every 0.4 s. Klipper's controller then saw a heater that suddenly reacted 5x faster and
// overshot, and everything that waits (M109, G4, dwell at the docks, station) still ran at 1x.
//
// This library is loaded with LD_PRELOAD into the virtual boards (klipper.elf, linux target) and into klippy of the
// SIMULATION only. It makes their monotonic clock run X times as fast as the wall clock: Klipper's motion planner,
// its heater controller, the thermal model of the virtual board, timeouts and waits all see the same time, so a 5x
// print behaves exactly like a 1x print, only 5 times sooner.
//
// The factor lives in a small shared file (D5X_ZEIT, default /dev/shm/d5x_zeit): seq, real0, virt0, x. Virtual time
// = virt0 + (real - real0) * x. Changing x moves the anchor to "now", so the clock never jumps. Every process reads
// the same anchor, so the host and the boards always agree. Without the file the clock is the normal one (1x).
//
// Waiting calls (poll, epoll_wait, select, nanosleep, clock_nanosleep, timer_settime) are given in virtual time by
// the programs; they are converted to real time in steps of at most ZR_MAX_WAIT_NS so a change of the factor during
// a wait is picked up quickly. A wait returns only at its virtual deadline or on an event (timer_settime: the board
// checks the time again itself).
//
// Set the factor: zeitraffer_set X  (or write the file the same way, see zr_set below / dtc_watch /instant/zeit).
#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/epoll.h>
#include <sys/mman.h>
#include <sys/select.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

#define ZR_MAX_WAIT_NS 20000000LL   // 20 ms

struct zr_shared {
    volatile uint32_t seq;          // odd while being written
    uint32_t magic;
    double real0, virt0, x;         // seconds of CLOCK_MONOTONIC
};
#define ZR_MAGIC 0x5a524431u

static struct zr_shared *zr;
static int (*real_clock_gettime)(clockid_t, struct timespec *);
static int (*real_timer_settime)(timer_t, int, const struct itimerspec *, struct itimerspec *);
static int (*real_poll)(struct pollfd *, nfds_t, int);
static int (*real_ppoll)(struct pollfd *, nfds_t, const struct timespec *, const sigset_t *);
static int (*real_epoll_wait)(int, struct epoll_event *, int, int);
static int (*real_epoll_pwait)(int, struct epoll_event *, int, int, const sigset_t *);
static int (*real_select)(int, fd_set *, fd_set *, fd_set *, struct timeval *);
static int (*real_pselect)(int, fd_set *, fd_set *, fd_set *, const struct timespec *, const sigset_t *);
static int (*real_nanosleep)(const struct timespec *, struct timespec *);
static int (*real_clock_nanosleep)(clockid_t, int, const struct timespec *, struct timespec *);
static double raw_minus_mono;       // constant offset so CLOCK_MONOTONIC_RAW stays near its own values

static const char *
zr_path(void)
{
    const char *p = getenv("D5X_ZEIT");
    return p && *p ? p : "/dev/shm/d5x_zeit";
}

static double
ts2d(struct timespec ts)
{
    return (double)ts.tv_sec + ts.tv_nsec * 1e-9;
}

static struct timespec
d2ts(double s)
{
    struct timespec ts;
    if (s < 0.)
        s = 0.;
    ts.tv_sec = (time_t)s;
    ts.tv_nsec = (long)((s - (double)ts.tv_sec) * 1e9);
    if (ts.tv_nsec >= 1000000000L) { ts.tv_sec++; ts.tv_nsec -= 1000000000L; }
    if (ts.tv_nsec < 0) ts.tv_nsec = 0;
    return ts;
}

static void
zr_init(void)
{
    if (real_clock_gettime)
        return;
    real_clock_gettime = dlsym(RTLD_NEXT, "clock_gettime");
    real_timer_settime = dlsym(RTLD_NEXT, "timer_settime");
    real_poll = dlsym(RTLD_NEXT, "poll");
    real_ppoll = dlsym(RTLD_NEXT, "ppoll");
    real_epoll_wait = dlsym(RTLD_NEXT, "epoll_wait");
    real_epoll_pwait = dlsym(RTLD_NEXT, "epoll_pwait");
    real_select = dlsym(RTLD_NEXT, "select");
    real_pselect = dlsym(RTLD_NEXT, "pselect");
    real_nanosleep = dlsym(RTLD_NEXT, "nanosleep");
    real_clock_nanosleep = dlsym(RTLD_NEXT, "clock_nanosleep");
    struct timespec a, b;
    real_clock_gettime(CLOCK_MONOTONIC, &a);
    real_clock_gettime(CLOCK_MONOTONIC_RAW, &b);
    raw_minus_mono = ts2d(b) - ts2d(a);
}

// map the shared file (created with x = 1 if missing); NULL = no time lapse
static struct zr_shared *
zr_map(void)
{
    if (zr)
        return zr;
    int fd = open(zr_path(), O_RDWR | O_CREAT, 0666);
    if (fd < 0)
        return NULL;
    struct stat st;
    if (fstat(fd, &st) == 0 && st.st_size < (off_t)sizeof(struct zr_shared)) {
        if (ftruncate(fd, sizeof(struct zr_shared)) != 0) { close(fd); return NULL; }
    }
    void *m = mmap(NULL, sizeof(struct zr_shared), PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
    close(fd);
    if (m == MAP_FAILED)
        return NULL;
    struct zr_shared *s = m;
    if (s->magic != ZR_MAGIC) {     // new file: 1x, anchored now (virtual = real)
        struct timespec now;
        real_clock_gettime(CLOCK_MONOTONIC, &now);
        s->seq = 1;
        __sync_synchronize();
        s->real0 = s->virt0 = ts2d(now);
        s->x = 1.;
        s->magic = ZR_MAGIC;
        __sync_synchronize();
        s->seq = 2;
    }
    zr = s;
    return zr;
}

static void
zr_read(double *real0, double *virt0, double *x)
{
    struct zr_shared *s = zr_map();
    if (!s) { *real0 = *virt0 = 0.; *x = 1.; return; }
    for (;;) {
        uint32_t a = s->seq;
        __sync_synchronize();
        *real0 = s->real0; *virt0 = s->virt0; *x = s->x;
        __sync_synchronize();
        if (!(a & 1) && a == s->seq)
            break;
    }
    if (!(*x > 0.))
        *x = 1.;
}

static double
real_now(void)
{
    struct timespec ts;
    real_clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts2d(ts);
}

static double
virt_of(double r)
{
    double r0, v0, x;
    zr_read(&r0, &v0, &x);
    if (!zr) return r;
    return v0 + (r - r0) * x;
}

static double
factor(void)
{
    double r0, v0, x;
    zr_read(&r0, &v0, &x);
    return x;
}

// real wait for a virtual duration, capped so a new factor is seen soon
static double
real_wait(double vsec)
{
    double w = vsec / factor();
    return w > ZR_MAX_WAIT_NS * 1e-9 ? ZR_MAX_WAIT_NS * 1e-9 : w;
}

// set a new factor: anchor at now, no jump
int
zr_set(double x)
{
    zr_init();
    struct zr_shared *s = zr_map();
    if (!s || !(x > 0.))
        return -1;
    double r = real_now(), v = virt_of(r);
    s->seq++;                       // odd
    __sync_synchronize();
    s->real0 = r; s->virt0 = v; s->x = x;
    __sync_synchronize();
    s->seq++;                       // even
    return 0;
}

int
clock_gettime(clockid_t clk, struct timespec *ts)
{
    zr_init();
    if (clk == CLOCK_MONOTONIC || clk == CLOCK_MONOTONIC_RAW || clk == CLOCK_MONOTONIC_COARSE
        || clk == CLOCK_BOOTTIME) {
        double v = virt_of(real_now());
        if (clk == CLOCK_MONOTONIC_RAW)
            v += raw_minus_mono;
        *ts = d2ts(v);
        return 0;
    }
    return real_clock_gettime(clk, ts);
}

// absolute alarm of the virtual board (POSIX timer on CLOCK_MONOTONIC): virtual -> real, capped
int
timer_settime(timer_t id, int flags, const struct itimerspec *nv, struct itimerspec *old)
{
    zr_init();
    if (!nv || (nv->it_value.tv_sec == 0 && nv->it_value.tv_nsec == 0))
        return real_timer_settime(id, flags, nv, old);
    struct itimerspec it = *nv;
    double now_r = real_now(), wait_v;
    if (flags & TIMER_ABSTIME)
        wait_v = ts2d(nv->it_value) - virt_of(now_r);
    else
        wait_v = ts2d(nv->it_value);
    double w = wait_v <= 0. ? 0. : real_wait(wait_v);
    it.it_value = d2ts(now_r + (w > 0. ? w : 1e-9));
    return real_timer_settime(id, TIMER_ABSTIME, &it, old);
}

// Waits with a timeout run until the VIRTUAL deadline: the real wait is cut into short steps (a new factor counts
// at once), and a step that ends without an event is repeated until the deadline. Returning after the first step
// looked like a finished timeout to callers that do not check the clock again (Python 3.9/3.10 time.sleep uses
// select(), so a 1 s sleep took only 20 ms).
static double
left_v(double deadline_v)
{
    return deadline_v - virt_of(real_now());
}

static int
ms_step(double left)
{
    int ms = (int)(real_wait(left) * 1e3 + 0.999);
    return ms < 1 ? 1 : ms;
}

int
poll(struct pollfd *fds, nfds_t n, int timeout)
{
    zr_init();
    if (timeout <= 0)
        return real_poll(fds, n, timeout);  // forever or no wait: nothing to convert
    double dl = virt_of(real_now()) + timeout * 1e-3, left;
    for (;;) {
        int ret = real_poll(fds, n, ms_step(left_v(dl)));
        if (ret != 0 || (left = left_v(dl)) <= 0.)
            return ret;
    }
}

int
ppoll(struct pollfd *fds, nfds_t n, const struct timespec *t, const sigset_t *sig)
{
    zr_init();
    if (!t)
        return real_ppoll(fds, n, t, sig);
    double dl = virt_of(real_now()) + ts2d(*t), left = ts2d(*t);
    for (;;) {
        struct timespec r = d2ts(left > 0. ? real_wait(left) : 0.);
        int ret = real_ppoll(fds, n, &r, sig);
        if (ret != 0 || (left = left_v(dl)) <= 0.)
            return ret;
    }
}

int
epoll_wait(int ep, struct epoll_event *ev, int max, int timeout)
{
    zr_init();
    if (timeout <= 0)
        return real_epoll_wait(ep, ev, max, timeout);
    double dl = virt_of(real_now()) + timeout * 1e-3;
    for (;;) {
        int ret = real_epoll_wait(ep, ev, max, ms_step(left_v(dl)));
        if (ret != 0 || left_v(dl) <= 0.)
            return ret;
    }
}

int
epoll_pwait(int ep, struct epoll_event *ev, int max, int timeout, const sigset_t *sig)
{
    zr_init();
    if (timeout <= 0)
        return real_epoll_pwait(ep, ev, max, timeout, sig);
    double dl = virt_of(real_now()) + timeout * 1e-3;
    for (;;) {
        int ret = real_epoll_pwait(ep, ev, max, ms_step(left_v(dl)), sig);
        if (ret != 0 || left_v(dl) <= 0.)
            return ret;
    }
}

// select clears the sets on a timeout: keep the caller's sets and restore them before each further step
int
select(int n, fd_set *r, fd_set *w, fd_set *e, struct timeval *tv)
{
    zr_init();
    if (!tv)
        return real_select(n, r, w, e, tv);
    double left = tv->tv_sec + tv->tv_usec * 1e-6, dl = virt_of(real_now()) + left;
    fd_set r0, w0, e0;
    if (r) r0 = *r;
    if (w) w0 = *w;
    if (e) e0 = *e;
    for (;;) {
        double s = left > 0. ? real_wait(left) : 0.;
        struct timeval t = {(time_t)s, (suseconds_t)((s - (double)(time_t)s) * 1e6)};
        int ret = real_select(n, r, w, e, &t);
        if (ret != 0 || (left = left_v(dl)) <= 0.) {
            tv->tv_sec = 0; tv->tv_usec = 0;
            return ret;
        }
        if (r) *r = r0;
        if (w) *w = w0;
        if (e) *e = e0;
    }
}

int
pselect(int n, fd_set *r, fd_set *w, fd_set *e, const struct timespec *t, const sigset_t *sig)
{
    zr_init();
    if (!t)
        return real_pselect(n, r, w, e, t, sig);
    double left = ts2d(*t), dl = virt_of(real_now()) + left;
    fd_set r0, w0, e0;
    if (r) r0 = *r;
    if (w) w0 = *w;
    if (e) e0 = *e;
    for (;;) {
        struct timespec x = d2ts(left > 0. ? real_wait(left) : 0.);
        int ret = real_pselect(n, r, w, e, &x, sig);
        if (ret != 0 || (left = left_v(dl)) <= 0.)
            return ret;
        if (r) *r = r0;
        if (w) *w = w0;
        if (e) *e = e0;
    }
}

// sleeps: until the virtual deadline, in short real steps (a new factor counts at once)
static int
sleep_until_virtual(double deadline_v)
{
    for (;;) {
        double left = deadline_v - virt_of(real_now());
        if (left <= 0.)
            return 0;
        struct timespec r = d2ts(real_wait(left));
        int ret = real_nanosleep(&r, NULL);
        if (ret != 0)
            return ret;             // interrupted by a signal: like the real call
    }
}

int
nanosleep(const struct timespec *req, struct timespec *rem)
{
    zr_init();
    if (rem)
        rem->tv_sec = rem->tv_nsec = 0;
    return sleep_until_virtual(virt_of(real_now()) + ts2d(*req));
}

int
clock_nanosleep(clockid_t clk, int flags, const struct timespec *req, struct timespec *rem)
{
    zr_init();
    if (clk != CLOCK_MONOTONIC && clk != CLOCK_MONOTONIC_RAW && clk != CLOCK_BOOTTIME)
        return real_clock_nanosleep(clk, flags, req, rem);
    if (rem)
        rem->tv_sec = rem->tv_nsec = 0;
    double deadline = flags & TIMER_ABSTIME ? ts2d(*req) - (clk == CLOCK_MONOTONIC_RAW ? raw_minus_mono : 0.)
                                            : virt_of(real_now()) + ts2d(*req);
    int ret = sleep_until_virtual(deadline);
    return ret ? errno : 0;
}

#ifdef ZR_MAIN
// zeitraffer_set X : set the factor for all simulated processes (no jump of the clock)
int
main(int argc, char **argv)
{
    if (argc < 2) {
        zr_init();
        zr_map();
        double r0, v0, x;
        zr_read(&r0, &v0, &x);
        printf("%g\n", x);
        return 0;
    }
    return zr_set(atof(argv[1])) ? 1 : 0;
}
#endif
