# -*- coding: utf-8 -*-
"""把已缓存的视频封面里的黑边裁掉（竖屏视频原来被塞进 16:9 画布）。"""
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mxzbook.assets import autocrop_black

HERE = Path(__file__).resolve().parent.parent
n = 0
for f in sorted((HERE / 'cache' / 'img').glob('video_*.jpg')):
    im = Image.open(f).convert('RGB')
    w, h = im.size
    cropped = autocrop_black(im)
    if cropped.size != (w, h):
        cropped.save(f, 'JPEG', quality=90, optimize=True)
        print(f'{f.name}: {w}x{h} -> {cropped.size[0]}x{cropped.size[1]}')
        n += 1
print('cropped', n)
