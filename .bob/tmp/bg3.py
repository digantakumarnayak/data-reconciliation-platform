import numpy as np
from PIL import Image, ImageFilter
W,H=1920,1080
intro=np.asarray(Image.open(".bob/tmp/intro4.png").convert("RGB")).astype(np.float32)
clean=np.asarray(Image.open(".bob/tmp/bg_clean.png").convert("RGB")).astype(np.float32)
out=intro.copy()
# inpaint the intro logo/text block by vertical interpolation (keeps vertical grid lines)
y0,y1=262,806; x0,x1=420,1460
top=intro[y0-1,x0:x1]; bot=intro[y1,x0:x1]
t=((np.arange(y0,y1)-y0+1)/(y1-y0+1))[:,None,None]
out[y0:y1,x0:x1]=top[None]*(1-t)+bot[None]*t
# restore horizontal grid lines inside patch
for gy in range(64*5,64*13,64):
    if y0<=gy<y1:
        out[gy,x0:x1]+=1.0
# soften seam: blend a band around the patch edges
patch=np.zeros((H,W),np.float32); patch[y0:y1,x0:x1]=1
# bring in the real header (logo + wordmark) from a content-slide background
hdr=np.zeros((H,W),bool); hdr[60:135,1420:1830]=True
diff=np.abs(clean-intro).sum(2)
m=(diff>24)&hdr
m=np.asarray(Image.fromarray((m*255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(1.2))).astype(np.float32)/255
out=out*(1-m[...,None])+clean*m[...,None]
Image.fromarray(np.clip(out,0,255).astype(np.uint8)).save(".bob/tmp/v4/bg.png")
print("ok")
