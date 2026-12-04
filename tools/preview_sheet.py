# -*- coding: utf-8 -*-
"""生成一张多页预览图，方便发群里看效果。"""
import sys
from pathlib import Path
import fitz
from PIL import Image

pdf = Path(sys.argv[1] if len(sys.argv) > 1 else 'output/2019_前行连接_年度文章合集.pdf')
picks = [int(x) for x in (sys.argv[2].split(',') if len(sys.argv) > 2 else '0,1,4,30,104,155'.split(','))]
out = Path('build/preview_book.png')

imgs = []
for i in picks:
    d = fitz.open(pdf)
    pix = d[i].get_pixmap(dpi=80)
    pix.save(f'build/_pv{i}.png')
    imgs.append(Image.open(f'build/_pv{i}.png'))
    d.close()

w, h = imgs[0].size
cols, rows, gap = 3, 2, 22
sheet = Image.new('RGB', (cols * w + gap * (cols + 1), rows * h + gap * (rows + 1)), '#e9e6df')
for n, im in enumerate(imgs):
    r, c = divmod(n, cols)
    sheet.paste(im, (gap + c * (w + gap), gap + r * (h + gap)))
sheet.save(out)
print(out, sheet.size)
