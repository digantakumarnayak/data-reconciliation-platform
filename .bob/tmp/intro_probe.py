import subprocess, numpy as np
from PIL import Image, ImageFilter
import imageio_ffmpeg
ff = imageio_ffmpeg.get_ffmpeg_exe()
W,H=1920,1080
SRC="IBM_Reconciliation_Platform_Demo_v3.mp4"
def frame(t):
    r=subprocess.run([ff,"-hide_banner","-loglevel","error","-ss",str(t),"-i",SRC,"-frames:v","1","-f","rawvideo","-pix_fmt","rgb24","-"],capture_output=True).stdout
    return np.frombuffer(r,np.uint8).reshape(H,W,3).astype(np.float32)
intro=frame(4.0)
Image.fromarray(intro.astype(np.uint8)).save(".bob/tmp/intro4.png")
# which pixels differ from a smooth version => content
low=np.asarray(Image.fromarray(intro.astype(np.uint8)).filter(ImageFilter.GaussianBlur(12))).astype(np.float32)
d=np.abs(intro-low).sum(2)
ys,xs=np.where(d>40)
print("content bbox (diff>40):", xs.min(), ys.min(), xs.max(), ys.max())
# grid check on intro: column profile in empty bottom strip
strip=intro[900:1060,:,:].mean((0,2)); hp=strip-np.asarray(Image.fromarray(strip[None,:].astype(np.uint8)).resize((W,1)).filter(ImageFilter.GaussianBlur(3)))[0] if False else strip-np.convolve(strip,np.ones(63)/63,'same')
ph=[hp[i::64][2:-2].mean() for i in range(64)]
print("grid col phase max", int(np.argmax(ph)), round(max(ph),2), "min", round(min(ph),2))
strip=intro[:,1850:1900,:].mean((1,2)); hp=strip-np.convolve(strip,np.ones(63)/63,'same')
ph=[hp[i::64][2:-2].mean() for i in range(64)]
print("grid row phase max", int(np.argmax(ph)), round(max(ph),2), "min", round(min(ph),2))
