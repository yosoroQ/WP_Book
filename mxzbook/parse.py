# -*- coding: utf-8 -*-
"""把 WordPress 文章页解析成有序的块序列（文字 / 图片 / 视频 / 嵌入页）。"""
import re

from .dom import parse as parse_html, Node

INLINE_TAGS = {'strong'}          # 需要保留加粗
EM_TAGS = {'em', 'i'}
DROP_TAGS = {'script', 'style', 'noscript'}


def esc(s: str) -> str:
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def norm_text(s: str) -> str:
    return re.sub(r'[ \t\u00a0]+', ' ', s).strip()


def norm_img(url: str) -> str:
    """去掉 -1024x768 这类尺寸后缀，拿原图。"""
    url = url.split('?')[0]
    m = re.search(r'(-\d{2,4}x\d{2,4})(\.(?:jpe?g|png|gif|webp))$', url, re.I)
    if m:
        url = url.replace(m.group(1) + m.group(2), m.group(2))
    return url


def inline_html(el: Node) -> str:
    """序列化成安全的行内 HTML，保留 strong/em/a/br，丢掉空的 a。"""
    out = []

    def walk(node):
        if isinstance(node, str):
            out.append(esc(node))
            return
        if node.tag in DROP_TAGS:
            return
        if node.tag in INLINE_TAGS:
            out.append('<strong>%s</strong>' % inline_html(node))
            return
        if node.tag in EM_TAGS:
            out.append('<em>%s</em>' % inline_html(node))
            return
        if node.tag == 'br':
            out.append('<br>')
            return
        if node.tag in ('sup', 'sub'):
            out.append('<%s>%s</%s>' % (node.tag, inline_html(node), node.tag))
            return
        if node.tag == 'a':
            href = (node.get('href') or '').strip()
            inner = inline_html(node)
            if href and inner.strip():
                out.append('<a href="%s">%s</a>' % (esc(href), inner))
            else:
                out.append(inner)
            return
        # 其余标签：去掉标签本身，保留内容
        for child in node.children:
            walk(child)

    for child in el.children:
        walk(child)
    return ''.join(out)


def _video_src(v: Node) -> str:
    src = v.get('src')
    if src:
        return src
    s = v.find('source')
    return s.get('src') if s else ''


def content_blocks(root: Node, log=print) -> list:
    box = root.find('div', 'post-content-content')
    if box is None:                       # 兼容别的主题
        box = root.find('div', 'entry-content') or root.find('article')
    blocks = []
    if box is None:
        return blocks

    for el in box.elements():
        tag = el.tag
        imgs = [i for i in el.find_all('img') if i.get('src')]
        vids = el.find_all('video')
        frames = el.find_all('iframe')

        if tag in ('figure', 'div') and vids:
            blocks.append({'t': 'embed', 'kind': 'video', 'url': _video_src(vids[0]),
                           'poster': vids[0].get('poster')})
            continue
        if tag in ('figure', 'div') and frames:
            blocks.append({'t': 'embed', 'kind': 'iframe', 'url': frames[0].get('src')})
            continue

        if imgs and tag in ('figure', 'div', 'ul', 'ol', 'a'):
            # 图库 / 图片块：按顺序展开所有图
            for im in imgs:
                blocks.append({'t': 'img', 'src': norm_img(im.get('src'))})
            continue
        if imgs and tag == 'p':
            text = norm_text(el.text())
            if text:
                blocks.append({'t': 'p', 'text': text, 'html': inline_html(el)})
            for im in imgs:
                blocks.append({'t': 'img', 'src': norm_img(im.get('src'))})
            continue

        if tag in ('p', 'h2', 'h3', 'h4'):
            text = norm_text(el.text())
            if text:
                blocks.append({'t': 'p', 'tag': tag, 'text': text, 'html': inline_html(el)})
        elif tag == 'blockquote':
            text = norm_text(el.text())
            if text:
                blocks.append({'t': 'quote', 'text': text, 'html': inline_html(el)})
        elif tag in ('ul', 'ol'):
            items = []
            for li in el.find_all('li'):
                h = inline_html(li).strip()
                if h:
                    items.append(h)
            if items:
                blocks.append({'t': 'list', 'items': items, 'ordered': tag == 'ol'})
        elif tag == 'video':
            blocks.append({'t': 'embed', 'kind': 'video', 'url': _video_src(el)})
        elif tag == 'iframe':
            blocks.append({'t': 'embed', 'kind': 'iframe', 'url': el.get('src')})

    # 合并相邻重复块（有些图在 wrapper 里出现两次）
    clean = []
    for b in blocks:
        prev = clean[-1] if clean else None
        if prev:
            if b['t'] == 'img' and prev['t'] == 'img' and b['src'] == prev['src']:
                continue
            if b['t'] == 'p' and prev['t'] == 'p' and b['text'] == prev['text']:
                continue
        clean.append(b)
    return clean


def post_title(root: Node) -> str:
    for n in root.find_all('h1'):
        t = norm_text(n.text())
        if t:
            return t
    t = root.find('title')
    title = norm_text(t.text()) if t else ''
    return re.sub(r'\s*[-–|]\s*前行\s*连接\s*$', '', title).strip()


def parse_post(pid: str, html: str, url: str) -> dict:
    root = parse_html(html)
    return {'id': str(pid), 'title': post_title(root), 'blocks': content_blocks(root), 'url': url}


def category_ids(html: str) -> list:
    ids, seen = [], set()
    for m in re.finditer(r'[?&]p=(\d+)', html):
        pid = m.group(1)
        if pid not in seen:
            seen.add(pid)
            ids.append(pid)
    return ids
