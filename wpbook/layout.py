# -*- coding: utf-8 -*-
"""把文章数据排成两段 HTML：封面 + 内文（目录 / 正文 / 尾页）。"""
import html
import os
import re
from pathlib import Path

from .config import Config, FONT_SERIF, FONT_DISPLAY, FONT_SANS, FONT_KAI

MM = 72 / 25.4


# ---------------------------------------------------------------- 文本工具
def split_title(title: str):
    """'18.12.31——题目' -> ('2018.12.31', '题目')"""
    if '——' in title:
        left, right = title.split('——', 1)
        if re.match(r'^\s*(?:20)?\d{2}[.\-/]\d{1,2}[.\-/]\d{1,2}', left):
            label = left.strip()
            # 18.12.31 → 2018.12.31；已经是 2018.… 的不动
            label = re.sub(r'^(\d{2})[.\-/]',
                           lambda m: ('20%s.' % m.group(1)) if len(m.group(1)) == 2 else m.group(0),
                           label)
            return label, right.strip()
    # 没有 “——” 的：19.12.14 xxx / 2019-12-14 xxx
    m = re.match(r'^\s*(\d{4}|\d{2})[.\-/](\d{1,2})[.\-/](\d{1,2})([\d./／]*)', title)
    if m:
        y = m.group(1)
        y = y if len(y) == 4 else '20' + y
        return ('%s.%s.%s%s' % (y, m.group(2).zfill(2), m.group(3).zfill(2), m.group(4)),
                title[m.end():].strip(' ——-'))
    return '', title.strip()


def date_key(label: str, pid: str):
    m = re.search(r'(\d{4})\.(\d{1,2})\.(\d{1,2})(?:\.(\d{1,4}))?', label or '')
    if m:
        tail = int(m.group(4)) if m.group(4) else 0
        return (int(m.group(1)), int(m.group(2)), int(m.group(3)), tail or int(pid))
    return (9999, 99, 99, int(pid))


def cjk_only(s: str) -> str:
    return re.sub(r'[^\u4e00-\u9fa5A-Za-z0-9]', '', s)


def clean_articles(articles, cfg: Config):
    out = []
    for a in articles:
        label, core = split_title(a['title'])
        blocks = list(a['blocks'])
        # 正文首段常把标题又抄一遍，去掉
        if blocks and blocks[0]['t'] == 'p':
            t0 = re.sub(r'^\s*(?:20)?\d{2}[.\-/]\d{1,2}[.\-/]\d{1,2}[\d./／]*\s*[—–-]*\s*', '',
                        blocks[0]['text'])
            if cjk_only(t0) and cjk_only(t0) == cjk_only(core) and len(cjk_only(t0)) > 2:
                blocks = blocks[1:]
        a = dict(a)
        a['label'] = label
        a['title_core'] = core or a['title']
        a['blocks'] = blocks
        out.append(a)
    # 没写日期的文章（小说、纪录片等）：借用前一篇的日期排位，但不显示假日期
    dated = sorted((int(a['id']), a['label']) for a in out if a['label'])
    for a in out:
        if a['label'] or not dated:
            a['_sort'] = a['label']
            continue
        prev = [d for d in dated if d[0] <= int(a['id'])]
        a['_sort'] = (prev[-1][1] if prev else dated[0][1]) + '.%04d' % (int(a['id']) % 10000)

    out.sort(key=lambda x: date_key(x['_sort'], x['id']), reverse=(cfg.order == 'desc'))
    return out


# ---------------------------------------------------------------- 图片版式
def img_geo(w: int, h: int, cfg: Config):
    """按“不低于 min_dpi”决定显示宽度（mm），超高的再限高。"""
    px_per_mm = cfg.min_dpi / 25.4
    w_mm = min(174.0, w / px_per_mm)
    ratio = w / max(1, h)
    h_mm = w_mm / ratio
    if h_mm > 188:
        h_mm = 188.0
        w_mm = h_mm * ratio
    return w_mm, h_mm, ratio


def _refs_and_text(block):
    """把 <a href> 换成带角标的 span，返回 (html, urls)。"""
    urls = []

    def sub(m):
        href = html.unescape(m.group(1))
        inner = m.group(2)
        urls.append(href)
        return '%s<sup>%d</sup>' % (inner, len(urls))

    new = re.sub(r'<a href="([^"]*)">(.*?)</a>', sub, block.get('html') or html.escape(block['text']),
                 flags=re.S)
    return new, urls


# ---------------------------------------------------------------- 内文
def article_html(a, idx, cfg: Config, rel) -> str:
    body, refs = [], []
    blocks = a['blocks']
    i, n = 0, len(blocks)
    while i < n:
        b = blocks[i]
        if b['t'] == 'p':
            if re.match(r'^(https?://\S+)$', b['text']):
                refs.append(b['text'])
                i += 1
                continue
            txt, urls = _refs_and_text(b)
            refs.extend(urls)
            body.append('<p%s>%s</p>' % (' class="first"' if not body else '', txt))
            i += 1
        elif b['t'] == 'quote':
            body.append('<blockquote>%s</blockquote>' % (b.get('html') or html.escape(b['text'])))
            i += 1
        elif b['t'] == 'list':
            body.append('<ul>%s</ul>' % ''.join('<li>%s</li>' % x for x in b['items']))
            i += 1
        elif b['t'] == 'img':
            run = []
            while i < n and blocks[i]['t'] == 'img':
                run.append(blocks[i])
                i += 1
            body.extend(_img_run([x for x in run if x.get('file')], cfg, rel))
        elif b['t'] == 'embed':
            url = b.get('url') or ''
            cover = b.get('cover')
            qr = ('<figure class="vqr"><img src="%s"><figcaption>扫码打开</figcaption></figure>'
                  % rel(b['qr'])) if b.get('qr') else ''
            if b.get('kind') == 'video' or url.lower().endswith(('.mp4', '.mov', '.m4v')):
                img = ('<figure><img src="%s"></figure>' % rel(cover)) if cover else ''
                body.append('<div class="vcard">%s<div class="vmeta"><div class="vlabel">视频</div>'
                            '<div class="vurl">%s</div>%s</div></div>'
                            % (img, html.escape(url), qr))
            else:
                body.append('<div class="linkcard"><div class="lbody">'
                            '<div class="vlabel">嵌入页面</div><div class="vurl">%s</div></div>%s</div>'
                            % (html.escape(url), qr))
            i += 1
        else:
            i += 1

    refs_html = ''
    if refs:
        items = ''.join('<li>%s</li>' % html.escape(u) for u in refs)
        refs_html = ('<div class="refs"><div class="refs-t">注释与链接</div><ol>%s</ol></div>' % items)

    has_img = any(b['t'] == 'img' for b in blocks)
    chars = sum(len(b.get('text', '')) for b in blocks)
    cls = 'art essay' if (not has_img and chars > cfg.essay_min_chars) else 'art'

    return (
        '<section class="%s"><header class="ahead">'
        '<div class="anum">%02d</div>'
        '<div class="adate">%s</div>'
        '<h1>%s</h1>'
        '<div class="ameta">原文　%s</div>'
        '</header><div class="abody">%s</div>%s</section>'
    ) % (cls, idx, html.escape(a['label'] or cfg.year), html.escape(a['title_core']),
         html.escape(a['url']), ''.join(body), refs_html)


def _img_run(valid, cfg: Config, rel):
    out = []
    k = 0
    while k < len(valid):
        cur = valid[k]
        w, h, r = img_geo(cur['w'], cur['h'], cfg)
        nxt = valid[k + 1] if k + 1 < len(valid) else None
        if nxt is not None:
            _, _, r2 = img_geo(nxt['w'], nxt['h'], cfg)
            same_orient = (r >= 1.15 and r2 >= 1.15) or (r < 0.95 and r2 < 0.95)
            if same_orient and abs(r - r2) / max(r, r2) < 0.28:
                out.append('<div class="row"><figure><img src="%s"></figure>'
                           '<figure><img src="%s"></figure></div>' % (rel(cur['file']), rel(nxt['file'])))
                k += 2
                continue
        out.append('<figure class="single"><img style="width:%.0fmm" src="%s"></figure>'
                   % (w, rel(cur['file'])))
        k += 1
    return out


# ---------------------------------------------------------------- 目录
def date_range(articles, cfg: Config) -> str:
    labels = [a['label'] for a in articles if a.get('label')]
    if not labels:
        return f'{cfg.year}.01 — {cfg.year}.12'
    def ym(lab):
        m = re.match(r'(\d{4})\.(\d{1,2})', lab)
        return f'{m.group(1)}.{m.group(2)}' if m else lab
    return f'{ym(labels[0])} — {ym(labels[-1])}'


def toc_html(articles, page_map, cfg: Config) -> str:
    items = []
    for a in articles:
        lab = a['label'] or ''
        if '/' in lab:
            lab = lab.split('/')[0] + ' 等'
        items.append('<li><span class="td">%s</span><span class="tt">%s</span>'
                     '<span class="tp">%s</span></li>'
                     % (html.escape(lab), html.escape(a['title_core']),
                        page_map.get(a['id'], '')))
    # 一页放不下 40+ 条：两栏 × 每页 36 条，多的接第二页
    per_page = 36
    pages = [items[i:i + per_page] for i in range(0, len(items), per_page)] or [[]]
    total = len(articles)
    note = ('<div class="toc-note"><div class="nn-t">关于本册</div><p>本册收录 %s「%s」分类下的全部 %d 篇文章，'
            '按写作时间排列。文字照原文录入，图片取自原站并按版面重新编排；文中的视频以封面帧代替，并附原文件地址；'
            '正文内的外链统一编号，列于各篇末尾。</p></div>') % (cfg.site_name, cfg.year, total)

    sections = []
    for n, chunk in enumerate(pages):
        head = (
            '<div class="toc-head"><div class="tok">%s · 目录</div><h2>目　录%s</h2>'
            '<div class="toc-sub">共 %d 篇　·　%s　·　%s</div></div>'
        ) % (cfg.year, '　续' if n else '', total, cfg.site_name, date_range(articles, cfg))
        tail = note if n == len(pages) - 1 else ''
        sections.append('<section class="toc">%s<ol class="toc-list">%s</ol>%s</section>'
                        % (head, ''.join(chunk), tail))
    return ''.join(sections)


def end_html(cfg: Config, count: int) -> str:
    src = f'{cfg.base_url.rstrip("/")}?cat={cfg.cat}'
    return ('<section class="art endpage"><div class="end-wrap">'
            '<div class="end-k">%s · 完</div><div class="end-year">%s</div>'
            '<div class="end-rule"></div>'
            '<div class="end-meta">共 %d 篇　·　原载 %s</div>'
            '</div></section>') % (cfg.year_cn, cfg.year, count, src)


# ---------------------------------------------------------------- CSS
def body_css(cfg: Config) -> str:
    m = cfg.page_margin_side
    if cfg.continuous:
        art_rule = (".art { break-before:auto; break-inside:auto; }\n"
                    f".art + .art {{ border-top:0.5pt solid {cfg.rule}; margin-top:6mm; padding-top:4mm; }}")
        # 紧凑模式：标题允许贴到页脚（不加 break-after:avoid），图限高，页尾尽量塞满
        head_rule = "break-inside:avoid; break-after:avoid; padding-bottom:1.8mm; margin-bottom:2.8mm;"
        h1_rule = "font-size:14.5pt; line-height:1.34; max-width:154mm;"
        date_rule = "font-size:6.8pt; margin-bottom:1.2mm;"
        anum_rule = "font-size:22pt; top:-1mm;"
        meta_rule = "margin-top:.8mm;"
        p_rule = "font-size:10pt; line-height:1.78; margin-bottom:.14em; orphans:2; widows:2;"
        # 只限高、不动宽度：限高时必须 width:auto，否则会把竖图压扁
        figure_rule = ("figure { margin:3mm 0 3.5mm; }\n"
                       "figure.single img { max-height:104mm; width:auto !important; max-width:100%; height:auto; }\n"
                       ".row { margin:3mm 0; }\n"
                       ".row figure img { width:100%; height:auto; max-height:none; }")
    else:
        art_rule = ".art { break-before:page; page-break-before:always; }"
        head_rule = "padding-bottom:3.6mm; margin-bottom:6mm;"
        h1_rule = f"font-size:{cfg.title_size}pt; line-height:1.5; max-width:138mm;"
        date_rule = "font-size:8pt; margin-bottom:3mm;"
        anum_rule = "font-size:64pt; top:-6mm;"
        meta_rule = "margin-top:3.2mm;"
        p_rule = (f"font-size:{cfg.body_size}pt; line-height:1.95; margin-bottom:.35em;")
        figure_rule = ""
    article_figure_rule = figure_rule
    return f"""
@page {{ size:A4; margin:{cfg.page_margin_top}mm {m}mm {cfg.page_margin_bottom}mm {m}mm;
        background:{cfg.paper}; }}
* {{ margin:0; padding:0; box-sizing:border-box; -webkit-print-color-adjust:exact; print-color-adjust:exact; }}
body {{ font-family:{FONT_SERIF}; color:{cfg.ink}; font-size:{cfg.body_size}pt; }}

.toc {{ break-after:page; page-break-after:always; height:257mm; position:relative; }}
.toc-note {{ position:absolute; left:0; right:0; bottom:0; border-top:0.4pt solid {cfg.rule}; padding-top:4mm; }}
.toc-note .nn-t {{ font-family:{FONT_SANS}; font-size:6.4pt; letter-spacing:.28em; color:{cfg.accent}; margin-bottom:2.4mm; }}
.toc-note p {{ font-size:8.6pt; line-height:1.95; color:{cfg.text2}; width:150mm; text-align:justify; }}
.toc-head {{ border-bottom:0.6pt solid {cfg.ink}; padding-bottom:4mm; margin-bottom:7mm; position:relative; }}
.tok {{ font-family:{FONT_SANS}; font-size:7pt; letter-spacing:.32em; color:{cfg.accent}; margin-bottom:4mm; }}
.toc-head h2 {{ font-family:{FONT_DISPLAY}; font-weight:900; font-size:30pt; letter-spacing:.18em; color:{cfg.ink}; }}
.toc-sub {{ position:absolute; right:0; bottom:5.5mm; font-family:{FONT_SANS}; font-size:7pt; letter-spacing:.12em; color:{cfg.gray}; }}
.toc-list {{ list-style:none; columns:2; column-gap:12mm; }}
.toc-list li {{ display:grid; grid-template-columns:25mm 1fr 7mm; column-gap:2.6mm; align-items:baseline;
               padding:2.1mm 0; break-inside:avoid; border-bottom:0.3pt solid {cfg.rule}; }}
.toc-list .td {{ font-family:{FONT_SANS}; font-size:6.4pt; letter-spacing:.04em; color:{cfg.accent}; }}
.toc-list .tt {{ font-size:9.2pt; line-height:1.35; color:{cfg.ink}; }}
.toc-list .tp {{ font-family:{FONT_SANS}; font-size:7pt; color:{cfg.gray}; text-align:right; }}

{art_rule}
.ahead {{ position:relative; border-bottom:0.5pt solid {cfg.ink}; {head_rule} }}
.anum {{ position:absolute; right:0; font-family:{FONT_DISPLAY}; font-weight:900;
        {anum_rule} line-height:1; color:{cfg.ghost}; }}
.adate {{ font-family:{FONT_SANS}; {date_rule} letter-spacing:.24em; color:{cfg.accent}; }}
.ahead h1 {{ font-family:"STZhongsong","STSong","Noto Serif CJK SC",serif;
            {h1_rule} letter-spacing:.01em; color:{cfg.ink}; }}
.ameta {{ font-family:{FONT_SANS}; font-size:6.2pt; letter-spacing:.1em; color:{cfg.muted}; {meta_rule} }}
.abody p {{ {p_rule} text-align:justify; text-indent:2em; orphans:2; widows:2; }}
.abody strong {{ font-family:"STZhongsong","STSong",serif; }}
.abody sup {{ font-size:60%; color:{cfg.accent}; vertical-align:super; margin-left:.3mm; }}
.abody blockquote {{ border-left:2pt solid {cfg.accent}; padding-left:6mm; margin:5mm 0; color:{cfg.text2}; }}
.abody ul {{ margin:3mm 0 4mm 8mm; }}
.abody li {{ font-size:10.4pt; line-height:1.8; margin-bottom:1.2mm; }}

figure {{ break-inside:avoid; margin:4.5mm 0 5mm; text-align:center; }}
{article_figure_rule}
figure img {{ display:block; width:100%; height:auto; }}
figure.single img {{ margin:0 auto; max-width:100%; height:auto; }}
.row {{ display:flex; gap:4mm; margin:4mm 0; break-inside:avoid; align-items:flex-start; }}
.row figure {{ flex:1; margin:0; }}
.row figure img {{ width:100%; height:auto; display:block; }}

.vcard {{ display:flex; gap:5mm; align-items:flex-start; margin:4.5mm 0; break-inside:avoid;
         border-top:0.4pt solid {cfg.rule}; padding-top:4mm; }}
.vcard figure {{ width:62mm; margin:0; }}
.vcard > figure img {{ width:100%; height:auto; display:block; }}
.vmeta {{ flex:1; padding-top:1mm; display:flex; flex-wrap:wrap; align-items:flex-start; gap:0 5mm; }}
.vlabel {{ font-family:{FONT_SANS}; font-size:6.6pt; letter-spacing:.3em; color:{cfg.accent}; margin-bottom:3mm;
          width:100%; }}
.vurl {{ font-family:{FONT_SANS}; font-size:6.6pt; line-height:1.7; color:{cfg.text2}; word-break:break-all;
        flex:1; min-width:45mm; }}
figure.vqr {{ width:22mm; margin:0; flex:0 0 22mm; }}
figure.vqr img {{ width:22mm; height:22mm; display:block; }}
figure.vqr figcaption {{ font-family:{FONT_SANS}; font-size:5.6pt; letter-spacing:.08em; color:{cfg.muted};
                        text-align:center; margin-top:1mm; }}
.linkcard {{ border-top:0.4pt solid {cfg.rule}; border-bottom:0.4pt solid {cfg.rule}; padding:3mm 0;
            margin:5mm 0; break-inside:avoid; display:flex; gap:5mm; align-items:center; }}
.linkcard .lbody {{ flex:1; }}
.linkcard figure.vqr {{ margin:0; }}

.refs {{ margin-top:7mm; border-top:0.4pt solid {cfg.rule}; padding-top:3mm; break-inside:avoid; }}
.refs-t {{ font-family:{FONT_SANS}; font-size:6.4pt; letter-spacing:.28em; color:{cfg.accent}; margin-bottom:2mm; }}
.refs ol {{ margin-left:5mm; }}
.refs li {{ font-family:{FONT_SANS}; font-size:6.6pt; line-height:1.7; color:{cfg.text2}; word-break:break-all; margin-bottom:1mm; }}

.essay .abody {{ column-count:{cfg.essay_columns}; column-gap:9mm; }}
.essay .abody p {{ font-size:10.2pt; line-height:1.85; }}

.endpage {{ position:relative; height:255mm; }}
.endpage .end-wrap {{ position:absolute; left:0; right:0; top:92mm; text-align:center; }}
.end-k {{ font-family:{FONT_SANS}; font-size:7pt; letter-spacing:.42em; color:{cfg.accent}; margin-bottom:8mm; }}
.end-year {{ font-family:{FONT_DISPLAY}; font-weight:900; font-size:96pt; line-height:1; color:{cfg.tint}; }}
.end-rule {{ width:26mm; border-top:0.8pt solid {cfg.accent}; margin:8mm auto 6mm; }}
.end-meta {{ font-family:{FONT_SANS}; font-size:7pt; letter-spacing:.16em; color:{cfg.gray}; }}
"""


def cover_css(cfg: Config) -> str:
    return f"""
@page {{ size:A4; margin:0; }}
* {{ margin:0; padding:0; box-sizing:border-box; -webkit-print-color-adjust:exact; print-color-adjust:exact; }}
html, body {{ background:{cfg.paper}; }}
body {{ font-family:{FONT_SERIF}; color:{cfg.ink}; }}
.page {{ position:relative; width:210mm; height:297mm; overflow:hidden; background:{cfg.paper}; }}
.mast {{ position:absolute; top:14mm; left:18mm; right:18mm; display:flex; justify-content:space-between;
        align-items:flex-end; padding-bottom:2.4mm; border-bottom:0.6pt solid {cfg.ink}; }}
.mast .logo {{ font-family:{FONT_SANS}; font-size:8.4pt; font-weight:700; letter-spacing:.3em; }}
.mast .logo small {{ font-weight:400; font-size:6pt; letter-spacing:.18em; color:{cfg.gray}; margin-left:2.5mm; }}
.mast .cat {{ font-family:{FONT_SANS}; font-size:6.4pt; letter-spacing:.24em; color:{cfg.muted}; }}
.kick {{ position:absolute; top:26mm; left:18mm; font-family:{FONT_SANS}; font-size:7pt;
        letter-spacing:.42em; color:{cfg.accent}; }}
.year {{ position:absolute; top:34mm; left:15mm; font-family:{FONT_DISPLAY}; font-weight:900;
        font-size:196pt; line-height:1; letter-spacing:-.01em; color:{cfg.ink}; }}
.year span {{ color:{cfg.accent}; }}
.sub {{ position:absolute; top:112mm; left:18mm; width:120mm; font-family:{FONT_SERIF}; font-size:12pt;
       line-height:2.0; color:{cfg.text2}; border-top:1.2pt solid {cfg.accent}; padding-top:5mm; }}
.meta {{ position:absolute; top:150mm; left:18mm; right:18mm; display:flex; justify-content:space-between;
        font-family:{FONT_SANS}; font-size:6.4pt; letter-spacing:.16em; color:{cfg.gray}; }}
.strip {{ position:absolute; left:0; bottom:0; width:210mm; height:120mm; display:flex; }}
.strip div {{ flex:1; overflow:hidden; border-right:1.2mm solid #fff; }}
.strip div:last-child {{ border-right:0; }}
.strip img {{ width:100%; height:100%; object-fit:cover; display:block; }}
"""


def cover_html(cfg: Config, articles, picks, rel) -> str:
    sub = cfg.subtitle
    if not sub:
        def short(t, n=14):
            return t if len(t) <= n else t[:n] + '…'
        sub = '从「%s」，<br>到「%s」。' % (short(articles[0]['title_core']),
                                            short(articles[-1]['title_core']))
    strip = ''.join('<div><img src="%s"></div>' % rel(p) for p in picks) if picks else ''
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<title>{cfg.year}</title><style>{cover_css(cfg)}</style></head><body>
<div class="page">
  <div class="mast"><div class="logo">{cfg.site_name}<small>{cfg.site_domain}</small></div>
  <div class="cat">年度文章合集</div></div>
  <div class="kick">{cfg.year_cn}</div>
  <div class="year"><span>{cfg.year[0]}</span>{cfg.year[1:]}</div>
  <div class="sub">{sub}</div>
  <div class="meta"><span>{date_range(articles, cfg)}</span><span>收录 {len(articles)} 篇</span></div>
  <div class="strip">{strip}</div>
</div></body></html>"""


BAD_NAME = ('notes', 'screenshot', '截图', 'mmexport', 'wx_camera', 'scr_', 'scan')


def _photo_score(path):
    """返回 (平均亮度, 平均饱和度, 近白像素占比)；文档/截图/白纸扫描件都又亮又白。"""
    try:
        from PIL import Image
        with Image.open(path) as im:
            im = im.convert('RGB').resize((48, 48))
            px = list(im.getdata())
        n = len(px)
        bright = sum((p[0] + p[1] + p[2]) / 3.0 for p in px) / n / 255.0
        sat = sum((max(p) - min(p)) / max(1, max(p)) for p in px) / n
        white = sum(1 for p in px if min(p) > 225) / n
        return bright, sat, white
    except Exception:
        return 0.5, 0.5, 0.0


def pick_cover_images(articles, cfg: Config):
    """封面拼贴：每个选取点取一篇，优先该篇里最大的一张横幅照片，避开文档截图。"""
    per_article = []
    for a in articles:
        best = None
        for b in a['blocks']:
            if b['t'] != 'img' or not b.get('file') or not b.get('w'):
                continue
            r = b['w'] / max(1, b['h'])
            if not (1.30 <= r <= 2.2):
                continue
            name = b['file'].lower()
            if any(k in name for k in BAD_NAME):
                continue
            if b['w'] * b['h'] < 400 * 300:          # 太小的缩略图不要
                continue
            area = b['w'] * b['h']
            if best is None or area > best['w'] * best['h']:
                best = b
        if best is not None:
            per_article.append(best)

    # 亮度/饱和度过滤：文档截图又亮又灰
    picked = []
    for b in per_article:
        bright, sat, white = _photo_score(Path(cfg.img_dir) / b['file'])
        # 又亮又灰（截图）、或者大片白（白纸/图纸）的不要
        if (bright > 0.80 and sat < 0.10) or white > 0.42:
            continue
        picked.append(b)

    if not picked:
        picked = per_article
    if not picked:
        return []
    if len(picked) <= cfg.cover_photos:
        return [c['file'] for c in picked]
    step = (len(picked) - 1) / (cfg.cover_photos - 1) if cfg.cover_photos > 1 else 0
    return [picked[int(round(i * step))]['file'] for i in range(cfg.cover_photos)]


def build(cfg: Config, articles, page_map=None):
    """返回 (cover_html, body_html, articles)。"""
    pages = page_map or {}

    def rel(name):
        p = Path(cfg.img_dir) / name
        return Path(os.path.relpath(p, cfg.build_dir)).as_posix()

    picks = pick_cover_images(articles, cfg)          # 原始文件名，cover_html 里再转相对路径

    parts = []
    if cfg.with_toc:
        toc = toc_html(articles, pages, cfg)
        cfg.toc_pages = toc.count('<section class="toc">') or 1
        parts.append(toc)
    else:
        cfg.toc_pages = 0
    for i, a in enumerate(articles, 1):
        parts.append(article_html(a, i, cfg, rel))
    parts.append(end_html(cfg, len(articles)))

    body = ('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
            '<title>%s · %s</title><style>%s</style></head><body>%s</body></html>'
            % (cfg.year, cfg.site_name, body_css(cfg), ''.join(parts)))
    return cover_html(cfg, articles, picks, rel), body
