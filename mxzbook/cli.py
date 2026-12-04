# -*- coding: utf-8 -*-
"""命令行入口：抓取 → 下资源 → 排版 → 出 PDF。"""
import argparse
import hashlib
import json
import re
import sys
import time
from pathlib import Path

from . import layout
from .assets import fetch_images, video_cover
from .config import Config, _default_chrome, THEMES
from .netio import Fetch
from .parse import category_ids, parse_post
from .render import make_book


def log(msg):
    # Windows 控制台是 GBK，遇到韩文/emoji 会直接抛异常把整个流程打断
    try:
        print(msg, flush=True)
    except UnicodeEncodeError:
        enc = sys.stdout.encoding or 'utf-8'
        print(msg.encode(enc, 'replace').decode(enc, 'replace'), flush=True)


def gather(cfg: Config, fetcher: Fetch):
    """取目录 → 逐篇取页面（带缓存）→ 解析。"""
    if cfg.post_ids:
        ids = [str(i) for i in cfg.post_ids]
        log(f'指定文章 {len(ids)} 篇：{", ".join(ids)}')
    else:
        log(f'读取分类页 {cfg.category_url}')
        cat_html = fetcher.text(cfg.category_url)
        if not cat_html:
            raise SystemExit('分类页抓取失败，检查网络或分类 ID')
        ids = category_ids(cat_html)
        if not ids:
            raise SystemExit('这个分类页里没解析到文章链接')
        # 分类可能分页：?cat=33&paged=2、paged=3…
        log(f'分类第 1 页：{len(ids)} 篇')
        page = 2
        while page <= 20:
            more = fetcher.text(f'{cfg.category_url}&paged={page}')
            if not more:
                break
            new = [i for i in category_ids(more) if i not in ids]
            if not new:
                break
            ids += new
            log(f'分类第 {page} 页：新增 {len(new)} 篇')
            page += 1
        log(f'合计 {len(ids)} 篇文章')

    from concurrent.futures import ThreadPoolExecutor

    def load(pid):
        cache = cfg.posts_dir / f'{pid}.html'
        if cache.exists() and not cfg.force_refresh:
            return pid, cache.read_text(encoding='utf-8')
        html = fetcher.text(cfg.post_url(pid))
        if html:
            cache.write_text(html, encoding='utf-8')
        return pid, html

    log(f'抓取文章正文（{min(4, len(ids))} 路并发）…')
    with ThreadPoolExecutor(max_workers=4) as ex:
        pages = list(ex.map(load, ids))

    articles = []
    for i, (pid, html) in enumerate(pages, 1):
        if not html:
            log(f'  ! 跳过 ?p={pid}')
            continue
        post = parse_post(pid, html, cfg.post_url(pid))
        if not post['blocks']:
            log(f'  ? ?p={pid} 没解析到正文，跳过（{post["title"][:20]}）')
            continue
        log(f'  [{i}/{len(ids)}] {post["title"][:34]}  '
            f'文字块 {sum(1 for b in post["blocks"] if b["t"] == "p")} / '
            f'图片 {sum(1 for b in post["blocks"] if b["t"] == "img")}')
        articles.append(post)
    if not articles:
        raise SystemExit('一篇都没抓到')
    return articles


def prepare_assets(cfg: Config, fetcher: Fetch, articles):
    log('下载图片…')
    fetch_images(cfg, fetcher, articles, log)

    jobs = []
    for a in articles:
        for b in a['blocks']:
            if b['t'] == 'embed' and (b.get('kind') == 'video' or (b.get('url') or '').lower()
                                      .endswith(('.mp4', '.mov', '.m4v'))):
                jobs.append((a['id'], b))
    if not jobs:
        return
    log(f'处理视频封面 {len(jobs)} 个（4 路并发）…')

    def one(job):
        pid, block = job
        block['cover'] = video_cover(cfg, fetcher, block['url'], f'video_{pid}.jpg', log)

    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=4) as ex:
        list(ex.map(one, jobs))

    # 给所有「视频 / 嵌入页」生成二维码，印在卡片旁边
    from .assets import make_qr
    qr_n = 0
    for a in articles:
        for b in a['blocks']:
            if b['t'] == 'embed' and b.get('url'):
                try:
                    b['qr'] = make_qr(b['url'], cfg.img_dir)
                    qr_n += 1
                except Exception as e:  # noqa: BLE001
                    log(f'  ! 二维码失败 {e}')
    if qr_n:
        log(f'  二维码：{qr_n} 个')


URL_SPLIT = re.compile(r'[,\s，]+')


def parse_urls(urls, base: str):
    """从粘贴的地址里认出分类 / 文章；认不出的整条当独立文章。"""
    cats, posts, custom = [], [], {}
    for chunk in urls:
        for u in URL_SPLIT.split(chunk):
            u = u.strip()
            if not u:
                continue
            if not u.lower().startswith(('http://', 'https://')):
                u = base.rstrip('/') + '/' + u.lstrip('/')
            m = re.search(r'[?&]cat=(\d+)', u)
            if m:
                cats.append(m.group(1))
                continue
            m = re.search(r'[?&]p=(\d+)', u)
            if m:
                posts.append(m.group(1))
                continue
            # 形如 /archives/123 或 /2020/01/hello：用地址的短哈希当 id（跨进程稳定）
            pid = 'u' + hashlib.md5(u.encode('utf-8')).hexdigest()[:8]
            custom[pid] = u
            posts.append(pid)
    return cats, posts, custom


def run(args) -> Path:
    base = args.base or 'http://xx.com/'
    cats, posts, custom = parse_urls(args.url, base)
    cat = cats[0] if cats else args.cat
    post_ids = [x.strip() for x in args.posts.split(',') if x.strip()] if args.posts else []
    post_ids += posts

    cfg = Config(
        cat=cat,
        base_url=base if base.endswith('/') else base + '/',
        order=args.order,
        year=args.year or Config.year,
        year_cn=args.year_cn or Config.year_cn,
        subtitle=args.subtitle or '',
        site_name=args.site or Config.site_name,
        with_toc=not args.no_toc,
        continuous=args.flow,
        force_refresh=args.refresh,
        output_name=args.out or '',
        outdir=getattr(args, 'outdir', '') or '',
        chrome=args.chrome or _default_chrome(),
        root=Path(args.root).resolve(),
        post_ids=post_ids,
        post_urls=custom,
        **(THEMES.get(getattr(args, 'theme', 'crimson')) or {}),
    )
    if posts:
        log(f'指定文章 {len(posts)} 篇')
    log(f'工作目录：{cfg.root}')
    fetcher = Fetch(cfg, log)
    articles = gather(cfg, fetcher)
    prepare_assets(cfg, fetcher, articles)
    articles = layout.clean_articles(articles, cfg)
    log(f'排版 {len(articles)} 篇…')

    def build_fn(page_map):
        return layout.build(cfg, articles, page_map)

    out = make_book(cfg, articles, build_fn, log)
    meta = [{'id': a['id'], 'date': a['label'], 'title': a['title_core'],
             'url': a['url']} for a in articles]
    (cfg.build_dir / 'manifest.json').write_text(
        json.dumps(meta, ensure_ascii=False, indent=1), encoding='utf-8')
    log(f'完成：{out}（{out.stat().st_size / 1024 / 1024:.1f} MB）')
    return out


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors='replace')
        except Exception:  # noqa: BLE001
            pass
    p = argparse.ArgumentParser(
        prog='mxzbook',
        description='把 xx.com 某个分类（或指定文章）排成一本可打印的 A4 年度合集 PDF')
    p.add_argument('--cat', default='34', help='分类 ID，对应 ?cat=34（默认 34 = 2018）')
    p.add_argument('--posts', default='', help='只做指定文章，逗号分隔 ?p= 编号，例如 83,84')
    p.add_argument('--url', action='append', default=[],
                   help='直接粘贴浏览器地址：分类页（?cat=34）或文章页（?p=83），可重复给、也可逗号分隔')
    p.add_argument('--base', default='', help='站点根地址，换站时用，默认 http://xx.com/')
    p.add_argument('--theme', default='crimson',
                   choices=['crimson', 'pine', 'prussian', 'fog', 'graphite', 'slate', 'moss', 'ivory', 'indigo'],
                   help='配色主题：crimson 朱红(2018) / pine 深青(2019) / prussian 群青(2020) / fog 雾灰纸(2021)')
    p.add_argument('--year', default='', help='封面年份，默认取 cat 对应的年份（34→2018）')
    p.add_argument('--year-cn', default='', help='封面汉字年份，如 二〇一八')
    p.add_argument('--subtitle', default='', help='封面副标题（含 HTML 换行用 <br>）')
    p.add_argument('--site', default='', help='站点名，默认「前行 连接」')
    p.add_argument('--order', default='asc', choices=['asc', 'desc'], help='按时间正序 / 倒序')
    p.add_argument('--no-toc', action='store_true', help='不生成目录页')
    p.add_argument('--flow', action='store_true', help='文章首尾相接排，短篇不再独占一页')
    p.add_argument('--refresh', action='store_true', help='忽略缓存，重新抓取与下载')
    p.add_argument('--out', default='', help='输出文件名（放在输出目录下）')
    p.add_argument('--outdir', default='', help='输出目录，默认 output；填 output2 可保留旧版')
    p.add_argument('--chrome', default='', help='Chrome/Edge 可执行文件路径')
    p.add_argument('--root', default='.', help='项目工作目录，默认当前目录')
    args = p.parse_args(argv)

    # 分类 → 年份的默认映射（这个站的分类是按年份分的）
    if not args.year:
        args.year = {'34': '2018', '33': '2019', '32': '2020', '2': '2021',
                     '3': '2022', '27': '2023', '29': '2024', '35': '2025',
                     '38': '2026'}.get(args.cat, args.cat)
    if not args.year_cn:
        digits = '〇一二三四五六七八九'
        args.year_cn = ''.join(digits[int(c)] if c.isdigit() else c for c in args.year)

    try:
        run(args)
    except KeyboardInterrupt:
        print('\n已中断')
        return 130
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001
        print(f'\n出错了：{e}')
        return 1
    return 0
