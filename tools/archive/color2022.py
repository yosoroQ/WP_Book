# -*- coding: utf-8 -*-
"""2022 配色预览：3 款「纸色 + 主色」，同时演示首尾相接的紧凑排版。"""
import hashlib
import subprocess
import sys
from pathlib import Path

import fitz
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mxzbook import layout
from mxzbook.config import Config, _default_chrome
from mxzbook.parse import parse_post

HERE = Path(__file__).resolve().parent.parent
CHROME = _default_chrome()
PIDS = ['4269', '4241', '4233', '4197']

VARIANTS = [
    ('A \u5976\u6cb9 + \u9676\u571f', dict(paper='#FBF7EE', ink='#1E1B17', accent='#B9846B', deep='#8A5B45',
                        gray='#7D7268', muted='#9C948A', text2='#4A443C', rule='#E7DFD2',
                        ghost='#EFE7D9', tint='#F3EBDF')),
    ('B \u6d45\u9752 + \u96fe\u84dd', dict(paper='#F0F4F2', ink='#191C1E', accent='#7E97A4', deep='#5C7480',
                        gray='#6F787A', muted='#909A9B', text2='#404749', rule='#D8E0DE',
                        ghost='#E3EAE8', tint='#E9EFED')),
    ('C \u6d45\u7070\u7d2b + \u85d5\u8377', dict(paper='#F5F1F4', ink='#1C191E', accent='#927C93', deep='#6B576C',
                        gray='#756D77', muted='#968E98', text2='#453E46', rule='#E2D9E2',
                        ghost='#ECE4EC', tint='#F0E9F0')),
]

# 读 4 篇真实短文，补上图片尺寸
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


def render(html, tag):
    hp = HERE / 'build' / f'c22_{tag}.html'
    pp = HERE / 'build' / f'c22_{tag}.pdf'
    hp.write_text(html, encoding='utf-8')
    subprocess.run([CHROME, '--headless', '--disable-gpu', '--no-sandbox', '--no-pdf-header-footer',
                    '--run-all-compositor-stages-before-draw', '--virtual-time-budget=10000',
                    f'--print-to-pdf={pp}', hp.as_uri()], capture_output=True)
    d = fitz.open(pp)
    png = HERE / 'build' / f'c22_{tag}.png'
    d[0].get_pixmap(dpi=70).save(png)
    d.close()
    return png


rows = []
for i, (name, pal) in enumerate(VARIANTS):
    cfg = Config(root=HERE, year='2022', year_cn='二〇二二', site_name='前行 连接',
                 continuous=True, subtitle='从「返校」，<br>到「跨年，和朋友」。', **pal)
    cfg.chrome = CHROME

    def rel(nm, cfg=cfg):
        import os
        return Path(os.path.relpath(Path(cfg.img_dir) / nm, cfg.build_dir)).as_posix()

    picks = ['cover_2022_a.jpg', 'cover_2022_b.jpg', 'cover_2022_c.jpg']
    cover = render(layout.cover_html(cfg, [{'title_core': '返校', 'label': '2022.02'},
                                           {'title_core': '跨年', 'label': '2022.12'}], picks, rel),
                   f'cov{i}')

    clean = layout.clean_articles([dict(a) for a in arts], cfg)
    body = ('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><style>%s</style>'
            '</head><body>%s</body></html>'
            % (layout.body_css(cfg),
               ''.join(layout.article_html(a, n, cfg, rel) for n, a in enumerate(clean, 1))))
    page = render(body, f'page{i}')
    rows.append((name, cover, page, pal['paper'], pal['accent']))

covers = [Image.open(r[1]) for r in rows]
pages = [Image.open(r[2]) for r in rows]
w, h = covers[0].size
gap, left = 22, 165
sheet = Image.new('RGB', (left + 2 * w + gap * 3, len(rows) * (h + gap) + gap), '#e9e6df')
dr = ImageDraw.Draw(sheet)
try:
    font = ImageFont.truetype(r'C:\Windows\Fonts\msyh.ttc', 21)
    small = ImageFont.truetype(r'C:\Windows\Fonts\msyh.ttc', 16)
except Exception:  # noqa: BLE001
    font = small = None

for i, (name, _, _, paper, accent) in enumerate(rows):
    y = gap + i * (h + gap)
    dr.text((16, y + 30), name, fill='#222222', font=font)
    dr.rectangle([18, y + 66, 58, y + 94], fill=paper, outline='#999999')
    dr.rectangle([18, y + 102, 58, y + 130], fill=accent, outline='#999999')
    dr.text((16, y + 140), f'纸 {paper}', fill='#444444', font=small)
    dr.text((16, y + 164), f'主 {accent}', fill='#444444', font=small)
    sheet.paste(covers[i], (left + gap, y))
    sheet.paste(pages[i], (left + gap * 2 + w, y))

out = HERE / 'build' / 'color_2022.png'
sheet.save(out)
print(out, sheet.size)
