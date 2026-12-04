# -*- coding: utf-8 -*-
"""2021 配色预览：整页背景色 × 3 款，每款给「封面 + 内页」两张。"""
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

VARIANTS = [
    ('A 象牙纸', dict(paper='#FAF6EC', ink='#1F1B16', accent='#4A3B2E', deep='#3A2F24',
                      gray='#7C7468', muted='#9A9285', text2='#4A443B', rule='#E0D8C8',
                      ghost='#EFE8D9', tint='#F2EBDC')),
    ('B 雾灰纸', dict(paper='#F4F6F8', ink='#1A1D21', accent='#33475B', deep='#2A3B4C',
                      gray='#767D85', muted='#949BA3', text2='#464C53', rule='#D8DDE2',
                      ghost='#E6EAED', tint='#ECF0F3')),
    ('C 杏色纸', dict(paper='#FBF2E3', ink='#1E1A16', accent='#93442F', deep='#6E3222',
                      gray='#7E746A', muted='#9C9287', text2='#4C443C', rule='#E2D5C2',
                      ghost='#F0E4D2', tint='#F5E9D8')),
]

STUB = [{'title_core': '新校区，和雾', 'label': '2021.09.01'},
        {'title_core': 'CICF 漫展', 'label': '2021.10.30'}]

# 用一篇真实的 2021 文章做内页样张（有文字也有图）
import hashlib
from PIL import Image

post_path = HERE / 'cache' / 'posts' / '3561.html'
art = parse_post('3561', post_path.read_text(encoding='utf-8'), 'http://xx.com/?p=3561')
art = layout.clean_articles([art], Config(root=HERE))[0]
for b in art['blocks']:
    if b['t'] == 'img' and b.get('src'):
        name = hashlib.md5(b['src'].encode()).hexdigest()[:12]
        f = HERE / 'cache' / 'img' / f'3561_{name}.jpg'
        if f.exists():
            with Image.open(f) as im:
                b['file'], b['w'], b['h'] = f.name, im.size[0], im.size[1]


def render(html: str, tag: str):
    hp = HERE / 'build' / f'bgprev_{tag}.html'
    pp = HERE / 'build' / f'bgprev_{tag}.pdf'
    hp.write_text(html, encoding='utf-8')
    subprocess.run([CHROME, '--headless', '--disable-gpu', '--no-sandbox', '--no-pdf-header-footer',
                    '--run-all-compositor-stages-before-draw', '--virtual-time-budget=10000',
                    f'--print-to-pdf={pp}', hp.as_uri()], capture_output=True)
    d = fitz.open(pp)
    png = HERE / 'build' / f'bgprev_{tag}.png'
    d[0].get_pixmap(dpi=64).save(png)
    d.close()
    return png


rows = []
for i, (name, pal) in enumerate(VARIANTS):
    cfg = Config(root=HERE, year='2021', year_cn='二〇二一', site_name='前行 连接',
                 subtitle='从「新校区，和雾」，<br>到「CICF 漫展」。', **pal)
    cfg.chrome = CHROME

    def rel(nm, cfg=cfg):
        import os
        return Path(os.path.relpath(Path(cfg.img_dir) / nm, cfg.build_dir)).as_posix()

    picks = ['cover_2021_campus.jpg', 'cover_2021_cat.jpg', 'cover_2021_cicf.jpg']
    cover_html = layout.cover_html(cfg, STUB, picks, rel)
    cover_png = render(cover_html, f'cover{i}')

    body = ('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><style>%s\n'
            'section.art{break-before:auto !important;}</style></head><body>%s</body></html>'
            % (layout.body_css(cfg), layout.article_html(art, 37, cfg, rel)))
    page_png = render(body, f'page{i}')
    rows.append((name, cover_png, page_png, pal['paper'], pal['accent']))

# 拼图：一行一款，左封面右内页
covers = [Image.open(r[1]) for r in rows]
pages = [Image.open(r[2]) for r in rows]
w, h = covers[0].size
gap, left = 24, 150
sheet = Image.new('RGB', (left + 2 * w + gap * 3, len(rows) * (h + gap) + gap), '#e9e6df')
dr = ImageDraw.Draw(sheet)
try:
    font = ImageFont.truetype(r'C:\Windows\Fonts\msyh.ttc', 22)
    small = ImageFont.truetype(r'C:\Windows\Fonts\msyh.ttc', 17)
except Exception:  # noqa: BLE001
    font = small = None

for i, (name, _, _, paper, accent) in enumerate(rows):
    y = gap + i * (h + gap)
    dr.text((18, y + h // 2 - 40), name, fill='#222222', font=font)
    dr.rectangle([20, y + h // 2 - 6, 60, y + h // 2 + 22], fill=paper, outline='#999999')
    dr.rectangle([20, y + h // 2 + 30, 60, y + h // 2 + 58], fill=accent, outline='#999999')
    dr.text((18, y + h // 2 + 64), f'底 {paper}', fill='#444444', font=small)
    dr.text((18, y + h // 2 + 88), f'主 {accent}', fill='#444444', font=small)
    sheet.paste(covers[i], (left + gap, y))
    sheet.paste(pages[i], (left + gap * 2 + w, y))

out = HERE / 'build' / 'bg_2021.png'
sheet.save(out)
print(out, sheet.size)
