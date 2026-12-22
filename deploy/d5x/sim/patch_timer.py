import sys

p = sys.argv[1]
s = open(p, encoding="utf-8").read()
a = s.index("static inline struct timespec\ntimespec_from_time(uint32_t time)")
b = s.index("// Return the current time\nstatic struct timespec\ntimespec_read")
new = """static inline struct timespec
timespec_from_time(uint32_t time)
{
    // D5X sim: 64-bit math (the 32-bit product overflowed for timers more than 2.1 s away: after a VM stall the
    // alarm was armed wrongly and the virtual board stopped for good)
    int32_t counter_diff = time - TimerInfo.next_wake_counter;
    struct timespec ts;
    int64_t ns = (int64_t)TimerInfo.next_wake.tv_nsec + (int64_t)counter_diff * NSECS_PER_TICK;
    int64_t sec = ns / NSECS;
    ns -= sec * NSECS;
    if (ns < 0) {
        ns += NSECS;
        sec--;
    }
    ts.tv_sec = TimerInfo.next_wake.tv_sec + sec;
    ts.tv_nsec = ns;
    return ts;
}

"""
s = s[:a] + new + s[b:]
open(p, "w", encoding="utf-8").write(s)
print("patched")

# Zeitraffer (Tom 21.12., Issue 43: one clock for the whole simulation): the virtual board's clock may run X times as
# fast (deploy/d5x/sim/zeitraffer.c, LD_PRELOAD). The library wakes the board early now and then so a new factor is
# seen at once; an early alarm must not run the timers before their time. A kick (timer_kick: run timers now) still
# runs them at once.
s = open(p, encoding="utf-8").read()
if "d5x_kicked" not in s:
    s = s.replace(
        "void\ntimer_kick(void)\n{\n",
        "static volatile int d5x_kicked;\n\nvoid\ntimer_kick(void)\n{\n    d5x_kicked = 1;\n",
        1,
    )
    old = "void\nirq_poll(void)\n{\n    if (readl(&TimerInfo.must_wake_timers))\n        timer_dispatch();\n}"
    assert old in s, "irq_poll not found"
    s = s.replace(
        old,
        """void
irq_poll(void)
{
    if (readl(&TimerInfo.must_wake_timers)) {
        // D5X sim (Zeitraffer): an alarm that came early is armed again instead of running timers ahead of time
        if (!d5x_kicked && timer_is_before(timer_read_time() + TIMER_MIN_TRY_TICKS, TimerInfo.next_wake_counter)) {
            TimerInfo.must_wake_timers = 0;
            struct itimerspec it = { .it_interval = {0, 0}, .it_value = TimerInfo.next_wake };
            timer_settime(TimerInfo.t_alarm, TIMER_ABSTIME, &it, NULL);
            return;
        }
        d5x_kicked = 0;
        timer_dispatch();
    }
}""",
    )
    open(p, "w", encoding="utf-8").write(s)
    print("patched zeitraffer")
