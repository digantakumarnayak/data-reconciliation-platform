import subprocess, numpy as np, imageio_ffmpeg
ff = imageio_ffmpeg.get_ffmpeg_exe()
raw = subprocess.run([ff,"-hide_banner","-loglevel","error","-ss","476.3","-t","1.4","-i","IBM_Reconciliation_Platform_Demo_v3.mp4","-vn","-ac","1","-ar","48000","-f","s16le","-"],capture_output=True).stdout
a = np.frombuffer(raw,np.int16).astype(np.float32)/32768
S = np.abs(np.fft.rfft(a*np.hanning(len(a)))); f = np.fft.rfftfreq(len(a),1/48000)
top = np.argsort(S)[::-1][:12]
print("top bins Hz:", sorted([round(float(f[i])) for i in top]))
print("rms dB %.1f; sample peak %.4f" % (20*np.log10(np.sqrt((a**2).mean())), np.abs(a).max()))
# is the floor present as a tonal drone? check spectral flatness 100-2000Hz
m=(f>100)&(f<2000); print("flatness", float(np.exp(np.log(S[m]+1e-9).mean())/S[m].mean()))
