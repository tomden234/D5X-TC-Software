import time
t0=l=time.monotonic(); worst=0; n=0
while l-t0<45:
    time.sleep(0.005); t=time.monotonic(); g=t-l; l=t
    worst=max(worst,g); n+= g>0.05
print("worst gap ms",round(worst*1000),"gaps>50ms",n)
