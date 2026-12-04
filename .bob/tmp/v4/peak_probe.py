import numpy as np
from pathlib import Path
import sys
sys.path.insert(0, ".bob/tmp/v4")
from content import ORDER, BEATS

a = np.concatenate([np.load(f".bob/tmp/v4/audio/{s}_{i}.npy") for s in ORDER for i in range(len(BEATS[s]))])
g = 1.50
x = np.abs(a) * g
print("samples:", len(a))
for th in (0.7, 0.8, 0.9, 1.0):
    print(f"> {th}: {100*(x>th).mean():.4f}%")
print("percentiles of |x|*gain:", np.percentile(x, [99, 99.9, 99.99]).round(3), "max", x.max().round(3))
