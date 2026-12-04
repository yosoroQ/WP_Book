# -*- coding: utf-8 -*-
"""生成 3 个配色的封面样张，拼成一张对比图。"""
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mxzbook import layout
from mxzbook.config import Config, _default_chrome

HERE = Path(__file__).resolve().parent.parent
SAMPLES = HERE / 'build' / 'samples2020'
NAMES = {'A': 'fair', 'B': 'grad', 'C': 'bw'}

THEMES = [
    ('A 群青', dict(ink='#16181D', accent='#1F3A5F', deep='#1B2C46', gray='#7B7F86',
                    muted='#989CA3', text2='#464A52', rule='#D5D4CF',
                    ghost='#E8E7E1', tint='#EFEEE8')),
    ('B 赭石', dict(ink='#1C1917', accent='#6B4A34', deep='#4A3325', gray='#7E7871',
                    muted='#9A948C', text2='#4A443E', rule='#D8D2C7',
                    ghost='#ECE6DA', tint='#F2ECE0')),
    ('C 砖朱', dict(ink='#191817', accent='#A6402E', deep='#6E2A2E', gray='#807874',
                    muted='#9C948F', text2='#4A4441', rule='#D9D0C9',
                    ghost='#EFE4DC', tint='#F4EAE2')),
]

ARTICLES = [
    {'title_core': '离毕业第一天，就要毕业了', 'label': '2020.10.25'},
    {'title_core': '前往参加 BW（Bilibili World）', 'label': '2020.12.26'},
]

# 先把三张样片都放进图片池，避免边渲染边拷贝导致路径缺失
for key in NAMES:
    src = SAMPLES / (NAMES[key] + '.jpg')
    dst = HERE / 'cache' / 'img' / ('cover_2020_' + NAMES[key] + '.jpg')
    if src.exists() and not dst.exists():
        shutil.copy2(src, dst)

outs = []
for key, (label, pal) in zip(NAMES, THEMES):

    cfg = Config(root=HERE, year='2020', year_cn='二〇二〇', site_name='前行 连接',
                 subtitle='从「离毕业第一天」，<br>到「BW 漫游」。', **pal)
    cfg.chrome = cfg.chrome or _default_chrome()

    def rel(name):
        p = Path(cfg.img_dir) / name
        return Path(__import__('os').path.relpath(p, cfg.build_dir)).as_posix()

    picks = ['cover_2020_fair.jpg', 'cover_2020_grad.jpg', 'cover_2020_bw.jpg']
    html = layout.cover_html(cfg, ARTICLES, picks, rel)
    hp = HERE / 'build' / f'cov_{NAMES[key]}.html'
    hp.write_text(html, encoding='utf-8')
    pdf = HERE / 'build' / f'cov_{NAMES[key]}.pdf'
    subprocess.run([cfg.chrome, '--headless', '--disable-gpu', '--no-sandbox', '--no-pdf-header-footer',
                    '--virtual-time-budget=8000', f'--print-to-pdf={pdf}', hp.as_uri()],
                   capture_output=True)
    import fitz
    d = fitz.open(pdf)
    png = HERE / 'build' / f'cov_{NAMES[key]}.png'
    d[0].get_pixmap(dpi=58).save(png)
    d.close()
    outs.append((label, png, pal['accent']))

# 拼接
imgs = [Image.open(p) for _, p, _ in outs]
w, h = imgs[0].size
gap = 26
sheet = Image.new('RGB', (3 * w + 4 * gap, h + gap * 2 + 80), '#f2efe8')
dr = ImageDraw.Draw(sheet)
try:
    from PIL import ImageFont
    font = ImageFont.truetype(r'C:\Windows\Fonts\msyh.ttc', 19)
except Exception:  # noqa: BLE001
    font = None
for i, ((label, _, accent), im) in enumerate(zip(outs, imgs)):
    x = gap + i * (w + gap)
    sheet.paste(im, (x, gap))
    dr.rectangle([x, gap + h + 14, x + 46, gap + h + 34], fill=accent, outline='#888888')
    dr.text((x + 56, gap + h + 18), f'{label}  {accent}', fill='#333333', font=font)

out = HERE / 'build' / 'theme_2020.png'
sheet.save(out)
print(out, sheet.size)
