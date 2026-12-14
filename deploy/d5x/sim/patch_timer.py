import re,sys
p=sys.argv[1]
s=open(p,encoding='utf-8').read()
a=s.index("static inline struct timespec\ntimespec_from_time(uint32_t time)")
b=s.index("// Return the current time\nstatic struct timespec\ntimespec_read")
new='''static inline struct timespec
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

'''
s=s[:a]+new+s[b:]
open(p,'w',encoding='utf-8').write(s)
print("patched")
