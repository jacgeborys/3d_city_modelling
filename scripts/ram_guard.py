"""Run a command with a log file and kill it when free RAM drops under 1.5 GB: py -3.8 scripts/ram_guard.py LOG cmd ..."""
import subprocess,sys,psutil,time
p=subprocess.Popen(sys.argv[2:],stdout=open(sys.argv[1],'w'),stderr=subprocess.STDOUT); low=99
while p.poll() is None:
    f=psutil.virtual_memory().available/2**30; low=min(low,f)
    if f<1.5: p.kill(); print('stopped, RAM',f); break
    time.sleep(.5)
print('exit',p.wait(),'min free GB',round(low,1))
