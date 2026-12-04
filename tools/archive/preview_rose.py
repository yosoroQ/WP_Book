# -*- coding: utf-8 -*-
"""用 #F2DEEE 纸色渲染一页样张（封面 + 紧凑内页）。"""
import hashlib
import os
import subprocess
import sys
from pathlib import Path

import fitz
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mxzbook import layout
from mxzbook.config import Config, _default_chrome
from mxzbook.parse import parse_post

HERE = Path(__file__).resolve().parent.parent
CHROME = _default_chrome()
PIDS = ['4269', '4241', '4233', '4197']

cfg = Config(root=HERE, year='2022', year_cn='二〇二二', site_name='前行 连接',
             continuous=True, subtitle='从「返校」，<br>到「跨年，和朋友」。',
             paper='#F2DEEE', ink='#1C161A', accent='#7A4E63', deep='#5E3B4B',
             gray='#7B6E74', muted='#9A8E94', text2='#443A40', rule='#E3CBDD',
             ghost='#E8D2E4', tint='#EFDCEA')
cfg.chrome = CHROME

arts = []
for pid in PIDS:
    html = (HERE / 'cache' / 'posts' / f'{pid}.html').read_text(encoding='utf-8')
    a = parse_post(pid, html, f'http://xx.com/?p={pid}')
    for b in a['blocks']:
        if b['t'] == 'img' and b.get('src'):
            name = hashlib.md5(b['src'].encode()).hexdigest()[:12]
            f = HERE / 'cache' / 'img' / f'{pid}_{name}.jpg'
            if f.exists():
                with Image.open(f) as im:
                    b['file'], b['w'], b['h'] = f.name, im.size[0], im.size[1]
    arts.append(a)
arts = layout.clean_articles(arts, cfg)


def rel(nm):
    return Path(os.path.relpath(Path(cfg.img_dir) / nm, cfg.build_dir)).as_posix()


def render(html, tag):
    hp = HERE / 'build' / f'rose_{tag}.html'
    pp = HERE / 'build' / f'rose_{tag}.pdf'
    hp.write_text(html, encoding='utf-8')
    subprocess.run([CHROME, '--headless', '--disable-gpu', '--no-sandbox', '--no-pdf-header-footer',
                    '--run-all-compositor-stages-before-draw', '--virtual-time-budget=10000',
                    f'--print-to-pdf={pp}', hp.as_uri()], capture_output=True)
    d = fitz.open(pp)
    png = HERE / 'build' / f'rose_{tag}.png'
    d[0].get_pixmap(dpi=72).save(png)
    d.close()
    return png


picks = ['cover_2022_a.jpg', 'cover_2022_b.jpg', 'cover_2022_c.jpg']
cover = render(layout.cover_html(cfg, [{'title_core': '返校', 'label': '2022.02'},
                                       {'title_core': '跨年', 'label': '2022.12'}], picks, rel), 'cov')
body = ('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><style>%s</style></head><body>%s</body></html>'
        % (layout.body_css(cfg),
           ''.join(layout.article_html(a, n, cfg, rel) for n, a in enumerate(arts, 1))))
page = render(body, 'page')

a, b = Image.open(cover), Image.open(page)
gap = 20
sheet = Image.new('RGB', (a.width + b.width + gap * 3, max(a.height, b.height) + gap * 2), '#e9e6df')
sheet.paste(a, (gap, gap))
sheet.paste(b, (gap * 2 + a.width, gap))
out = HERE / 'build' / 'rose_preview.png'
sheet.save(out)
print(out, sheet.size)
