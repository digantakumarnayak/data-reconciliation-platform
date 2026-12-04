import subprocess, numpy as np, imageio_ffmpeg
ff = imageio_ffmpeg.get_ffmpeg_exe()
raw = subprocess.run([ff,"-hide_banner","-loglevel","error","-t","477","-i","IBM_Reconciliation_Platform_Demo_v3.mp4","-vn","-ac","1","-ar","48000","-f","s16le","-"],capture_output=True).stdout
a = np.frombuffer(raw,np.int16).astype(np.float32)/32768
w = 24000
n = len(a)//w
fr = a[:n*w].reshape(n,w)
r = 20*np.log10(np.sqrt((fr**2).mean(1))+1e-9)
print("windows", n, "quietest 10 (t,dB):", [(round(i*0.5,1), round(float(r[i]),1)) for i in np.argsort(r)[:10]])
print("pctiles 1/5/10/25/50:", np.percentile(r,[1,5,10,25,50]).round(1))
idx = [i for i in range(n) if r[i] < -45]
print("windows below -45 dB:", len(idx))
q = np.argsort(r)[5:60]
S = np.zeros(w//2+1)
for i in q: S += np.abs(np.fft.rfft(fr[i]*np.hanning(w)))**2
S /= len(q); f = np.fft.rfftfreq(w, 1/48000)
for lo,hi in ((0,100),(100,300),(300,1000),(1000,3000),(3000,8000),(8000,16000),(16000,24000)):
    m=(f>=lo)&(f<hi); print(lo,hi,"%.1f dB/bin"%(10*np.log10(S[m].mean()+1e-20)))
