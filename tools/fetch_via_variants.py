# -*- coding: utf-8 -*-
"""把某一年文章里还缺的图，用页面实际引用的缩略版（-1024x487）补齐。

原图常被限流，缩略版走 CDN 缓存、通常两三秒。写入缓存时按「原图 URL 的 md5」命名，
排版程序的缓存命中逻辑不用改。

用法：python tools/fetch_via_variants.py 2025
"""
import hashlib
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mxzbook.parse import parse_post

HERE = Path(__file__).resolve().parent.parent
IMG = HERE / 'cache' / 'img'
UA = {'User-Agent': 'Mozilla/5.0 Chrome/124', 'Referer': 'http://xx.com/'}
MAXSIDE = 1800

year = sys.argv[1] if len(sys.argv) > 1 else '2025'
year_int = int(year)

# 收集该年份文章里所有图片块
jobs = []
for f in (HERE / 'cache' / 'posts').glob('*.html'):
    html = f.read_text(encoding='utf-8')
    # 2025 的文章标题以 25. 开头，个别上传目录在 2026/；两种都算
    if not (re.match(r'^\s*25[.\-/]', (parse_post(f.stem, html, '').get('title') or '')
                    ) or '/2025/' in html or '/2026/' in html):
        continue
    post = parse_post(f.stem, html, '')
    for b in post['blocks']:
        if b.get('t') != 'img' or not b.get('src'):
            continue
        dst = IMG / f"{f.stem}_{hashlib.md5(b['src'].encode()).hexdigest()[:12]}.jpg"
        if dst.exists():
            continue
        # 在原始 HTML 里找这张图的缩略版
        base = b['src'].rsplit('/', 1)[-1]
        stem = base.rsplit('.', 1)[0]
        vm = re.search(r'src="([^"]*' + re.escape(stem) + r'-\d+x\d+\.(?:jpe?g|png|webp))"', html)
        url = vm.group(1) if vm else b['src']
        jobs.append((f.stem, b['src'], url, dst))

print(f'缺图 {len(jobs)} 张（{year}）')


def one(job):
    pid, orig, url, dst = job
    try:
        t = time.time()
        pp = urllib.parse.urlsplit(url)
        u2 = urllib.parse.urlunsplit((pp.scheme, pp.netloc,
                                      urllib.parse.quote(urllib.parse.unquote(pp.path), safe='/%'),
                                      pp.query, pp.fragment))
        raw = urllib.request.urlopen(urllib.request.Request(u2, headers=UA), timeout=45).read()
        tmp = dst.with_suffix('.tmp')
        tmp.write_bytes(raw)
        im = Image.open(tmp).convert('RGB')
        w, h = im.size
        s = min(1.0, MAXSIDE / max(w, h))
        if s < 1:
            im = im.resize((int(w * s), int(h * s)), Image.LANCZOS)
        im.save(dst, 'JPEG', quality=88, optimize=True)
        tmp.unlink()
        return True
    except Exception as e:  # noqa: BLE001
        print('  xx', type(e).__name__, orig.rsplit('/', 1)[-1][:36])
        return False


with ThreadPoolExecutor(max_workers=6) as ex:
    res = list(ex.map(one, jobs))
print('补齐', sum(res), '/', len(jobs))
