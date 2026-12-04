# -*- coding: utf-8 -*-
"""HTML → PDF：无头 Chrome 打印、目录页码两遍收敛、合并封面、加页眉页脚。"""
import os
import shutil
import subprocess
from pathlib import Path

import fitz

from .config import Config

MM = 72 / 25.4
GRAY = (0.45, 0.44, 0.42)
INK2 = (0.25, 0.24, 0.22)

FONT_CANDIDATES = [
    r'C:\Windows\Fonts\STSONG.TTF',
    r'C:\Windows\Fonts\simsun.ttc',
    '/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc',
    '/System/Library/Fonts/STHeiti Medium.ttc',
]


def find_font(cfg: Config) -> str:
    if cfg.stamp_font and Path(cfg.stamp_font).exists():
        return cfg.stamp_font
    for f in FONT_CANDIDATES:
        if Path(f).exists():
            return f
    return ''


class Stamper:
    """页眉页脚用；优先真字体，找不到就退回 PyMuPDF 内置中文宋体。"""

    def __init__(self, cfg: Config):
        self.file = find_font(cfg)
        self.font = fitz.Font(fontfile=self.file) if self.file else None

    def width(self, text, size):
        if self.font:
            return self.font.text_length(text, size)
        return fitz.get_text_length(text, fontname='china-s', fontsize=size)

    def put(self, page, x_mm, y_mm, text, size, color):
        kw = dict(fontsize=size, color=color)
        if self.file:
            page.insert_text((x_mm * MM, y_mm * MM), text,
                             fontname='stamp', fontfile=self.file, **kw)
        else:
            page.insert_text((x_mm * MM, y_mm * MM), text, fontname='china-s', **kw)


def chrome_render(cfg: Config, html_path: Path, pdf_path: Path, log=print) -> bool:
    if not cfg.chrome:
        raise RuntimeError('找不到 Chrome / Edge。请在 config 或环境变量 MXZ_CHROME 里指定浏览器路径。')
    cmd = [cfg.chrome, '--headless', '--disable-gpu', '--no-sandbox', '--no-pdf-header-footer',
           '--run-all-compositor-stages-before-draw', '--virtual-time-budget=30000',
           f'--print-to-pdf={pdf_path}', html_path.as_uri()]
    r = subprocess.run(cmd, capture_output=True, text=True, errors='ignore')
    if not pdf_path.exists():
        log('  ! 打印失败：' + (r.stderr or '')[-300:])
        return False
    return True


_ZW = dict.fromkeys(map(ord, '\u200b\u200c\u200d\u2060\ufeff'), None)


def _norm(s: str) -> str:
    """去掉所有空白和零宽字符：标题里混了 \u200b 时也要能对上页码。"""
    return ''.join(s.split()).translate(_ZW)


def locate_pages(pdf_path: Path, articles, cfg: Config):
    """返回 ({id: 物理页码}, [(body_index, article)])。"""
    doc = fitz.open(pdf_path)
    texts = [_norm(p.get_text()) for p in doc]
    doc.close()
    toc_pages = getattr(cfg, 'toc_pages', 1) if cfg.with_toc else 0
    offset = 2                                 # 封面 1 页 + body 的 0 基索引
    cursor = toc_pages                         # 跳过目录页再找标题
    pages, starts = {}, []
    for a in articles:
        core = _norm(a['title_core'])
        found = None
        for i in range(cursor, len(texts)):
            if core and core in texts[i]:
                found = i
                break
        if found is None:                       # 标题被换行截断时兜底
            for i in range(len(texts)):
                if core and core in texts[i]:
                    found = i
                    break
        if found is None:
            continue
        pages[a['id']] = found + offset
        starts.append((found, a))
        cursor = found
    return pages, starts


def make_book(cfg: Config, articles, build_fn, log=print) -> Path:
    cover_html_path = cfg.build_dir / 'cover.html'
    body_html_path = cfg.build_dir / 'body.html'
    cover_pdf = cfg.build_dir / 'cover.pdf'
    body_pdf = cfg.build_dir / 'body.pdf'

    pages, starts = {}, []
    for it in range(4):
        cover_html, body_html = build_fn(pages)
        cover_html_path.write_text(cover_html, encoding='utf-8')
        body_html_path.write_text(body_html, encoding='utf-8')
        if not chrome_render(cfg, cover_html_path, cover_pdf, log):
            raise RuntimeError('封面渲染失败')
        if not chrome_render(cfg, body_html_path, body_pdf, log):
            raise RuntimeError('正文渲染失败')
        new_pages, new_starts = locate_pages(body_pdf, articles, cfg)
        log(f'  第 {it + 1} 遍排版：{len(new_pages)}/{len(articles)} 篇定位成功'
            + ('' if new_pages == pages else '，页码有变动，再排一遍'))
        if new_pages == pages:
            starts = new_starts
            break
        pages, starts = new_pages, new_starts

    cover = fitz.open(cover_pdf)
    body = fitz.open(body_pdf)
    final = fitz.open()
    final.insert_pdf(cover)
    final.insert_pdf(body)
    cover.close()
    body.close()

    # ---------- 页眉页脚 ----------
    stamper = Stamper(cfg)
    ordered = sorted(starts, key=lambda x: x[0])
    first_pages = {p for p, _ in ordered}
    last = len(final) - 1

    for idx in range(1, len(final)):
        page = final[idx]
        b = idx - 1
        cur = None
        for p, a in ordered:
            if b >= p:
                cur = a
            else:
                break
        if cur and b not in first_pages and idx != last:
            title = cur['title_core']
            while stamper.width(title, 6.4) > 118 * MM and len(title) > 4:
                title = title[:-1]
            stamper.put(page, 20, 12.2, title, 6.4, GRAY)
            yr = cfg.year
            stamper.put(page, 190 - stamper.width(yr, 6.4) / MM, 12.2, yr, 6.4, GRAY)

        stamper.put(page, 20, 286.5, f'{cfg.site_name}　·　{cfg.year_cn}', 6, GRAY)
        num = str(idx + 1)
        stamper.put(page, 190 - stamper.width(num, 7) / MM, 286.5, num, 7, INK2)

    # ---------- 书签 / 元数据 ----------
    toc_pages = getattr(cfg, 'toc_pages', 1) if cfg.with_toc else 0
    toc = [[1, '封面', 1]]
    for k in range(toc_pages):
        toc.append([1, '目录' if k == 0 else f'目录（续 {k + 1}）', 2 + k])
    for p, a in ordered:
        toc.append([1, f"{a['label']}　{a['title_core']}", p + 2])
    toc.append([1, '尾页', len(final)])
    final.set_toc(toc)
    final.set_metadata({
        'title': f"{cfg.year} · {cfg.site_name} 年度文章合集",
        'author': cfg.site_name,
        'subject': f"{cfg.base_url}?cat={cfg.cat} 全部文章（{len(articles)} 篇）",
        'keywords': f"{cfg.year}, {cfg.site_name}, 年度合集",
        'creator': 'WP_Book (Chrome print-to-pdf)',
        'producer': 'PyMuPDF',
    })

    out = cfg.pdf_path
    final.save(out, garbage=4, deflate=True)
    final.close()

    if not cfg.keep_build:
        for p in (cover_pdf, body_pdf, cover_html_path, body_html_path):
            try:
                os.remove(p)
            except OSError:
                pass
    return out
