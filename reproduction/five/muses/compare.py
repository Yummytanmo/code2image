"""Re-run Blender in isolation and measure pixel differences from the stored outputs."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import probe as p
import numpy as np
from PIL import Image

stored = p.OUT
origin = p.HERE
with TemporaryDirectory(dir=p.WORK) as tmp:
    p.HERE = Path(tmp)
    (p.HERE / 'logs').mkdir()
    p.OUT = p.HERE / 'results'
    p.OUT.mkdir()
    try:
        p.main(p.HERE)
        for name in ('frame000.png', 'depth.png', 'canny.png'):
            a = np.array(Image.open(stored / name).convert('RGB'), dtype=np.int16)
            b = np.array(Image.open(p.OUT / name).convert('RGB'), dtype=np.int16)
            delta = np.abs(a - b)
            print(f'{name} 8-bit differing pixels={np.any(delta != 0, axis=2).sum()}'
                  f' max={delta.max()} mean={delta.mean():.8f}')
            if name == 'canny.png':
                print('Canny IoU', np.logical_and(a,b).sum() / np.logical_or(a,b).sum())
    finally:
        os.chdir(origin)
