# -*- coding: utf-8 -*-
"""原图被限流下不动时，改下文章里实际引用的缩略版（-1024x487 之类）。

页面里 <img src> 用的就是 1024 宽的版本，体积小、CDN 有缓存，通常几秒就能拿到；
写入缓存时仍然用「原图 URL 的 md5」命名，排版程序不用改。
"""
import hashlib
import json
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent.parent
IMG = HERE / 'cache' / 'img'
FAILED = HERE / 'build' / 'failed_imgs.json'
UA = {'User-Agent': 'Mozilla/5.0 Chrome/124', 'Referer': 'http://xx.com/'}

year = sys.argv[1] if len(sys.argv) > 1 else '2024'
failed = json.loads(FAILED.read_text(encoding='utf-8'))
targets = [u for u in failed if f'/{year}/' in u or f'/{int(year) + 1}/' in u]

posts = {f.stem: f.read_text(encoding='utf-8') for f in (HERE / 'cache' / 'posts').glob('*.html')}
print(f'待补 {len(targets)} 张')


def variant_for(url):
    base = url.rsplit('/', 1)[-1]
    stem = base.rsplit('.', 1)[0]
    for pid, html in posts.items():
        if stem not in html:
            continue
        m = re.search(r'src="([^"]*' + re.escape(stem) + r'-\d+x\d+\.(?:jpe?g|png|webp))"', html)
        if m:
            return pid, m.group(1)
        if base in html:
            return pid, url
    return None, None


def one(url):
    pid, vurl = variant_for(url)
    if not vurl:
        return None
    dst = IMG / f'{pid}_{hashlib.md5(url.encode()).hexdigest()[:12]}.jpg'
    if dst.exists():
        return url
    try:
        t = time.time()
        raw = urllib.request.urlopen(urllib.request.Request(vurl, headers=UA), timeout=60).read()
        tmp = dst.with_suffix('.tmp')
        tmp.write_bytes(raw)
        im = Image.open(tmp).convert('RGB')
        w, h = im.size
        s = min(1.0, 1800 / max(w, h))
        if s < 1:
            im = im.resize((int(w * s), int(h * s)), Image.LANCZOS)
        im.save(dst, 'JPEG', quality=88, optimize=True)
        tmp.unlink()
        print(f'  ok {dst.name} {im.size} {round(time.time() - t, 1)}s')
        return url
    except Exception as e:  # noqa: BLE001
        print('  xx', type(e).__name__, url.rsplit('/', 1)[-1][:40])
        return None


with ThreadPoolExecutor(max_workers=6) as ex:
    done = [r for r in ex.map(one, targets) if r]

left = [u for u in failed if u not in set(done)]
FAILED.write_text(json.dumps(left, ensure_ascii=False), encoding='utf-8')
print(f'补回 {len(done)}，名单剩 {len(left)}')
