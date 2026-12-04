# -*- coding: utf-8 -*-
"""重试失败图片：只补 failed_imgs.json 里指定年份的，成功一张就从名单里划掉。

用法：python tools/retry_failed.py 2023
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
sys.path.insert(0, str(HERE))
FAILED = HERE / 'build' / 'failed_imgs.json'
IMG = HERE / 'cache' / 'img'
UA = {'User-Agent': 'Mozilla/5.0 Chrome/124', 'Referer': 'http://xx.com/'}
DEADLINE = 300          # 单张最多等 5 分钟
WORKERS = 3
MAXSIDE = 1800

year = sys.argv[1] if len(sys.argv) > 1 else '2023'
failed = json.loads(FAILED.read_text(encoding='utf-8'))
targets = [u for u in failed if f'/{year}/' in u or f'/{int(year)+1}/' in u]
print(f'待补 {len(targets)} 张（{year} 年相关）')

# 建立 url -> pid 映射：用 md5(标准化后的 src) 精确比对
from mxzbook.parse import parse_post
pid_of = {}
targets_md5 = {hashlib.md5(u.encode()).hexdigest(): u for u in targets}
for f in (HERE / 'cache' / 'posts').glob('*.html'):
    try:
        post = parse_post(f.stem, f.read_text(encoding='utf-8'), '')
    except Exception:
        continue
    for b in post['blocks']:
        if b.get('t') != 'img' or not b.get('src'):
            continue
        h = hashlib.md5(b['src'].encode()).hexdigest()
        if h in targets_md5:
            pid_of[targets_md5[h]] = f.stem
print(f'匹配到 pid 的 {len(pid_of)}/{len(targets)}')


def enc(u):
    import urllib.parse
    p = urllib.parse.urlsplit(u)
    return urllib.parse.urlunsplit((p.scheme, p.netloc,
                                    urllib.parse.quote(urllib.parse.unquote(p.path), safe='/%'),
                                    p.query, p.fragment))


def one(u):
    pid = pid_of.get(u)
    if not pid:
        return None
    name = hashlib.md5(u.encode()).hexdigest()[:12]
    dst = IMG / f'{pid}_{name}.jpg'
    if dst.exists():
        return u
    try:
        req = urllib.request.Request(enc(u), headers=UA)
        started = time.time()
        buf = bytearray()
        with urllib.request.urlopen(req, timeout=45) as r:
            while True:
                chunk = r.read(65536)
                if not chunk:
                    break
                buf.extend(chunk)
                if time.time() - started > DEADLINE:
                    raise TimeoutError('deadline')
        tmp = dst.with_suffix('.tmp')
        tmp.write_bytes(bytes(buf))
        im = Image.open(tmp).convert('RGB')
        w, h = im.size
        s = min(1.0, MAXSIDE / max(w, h))
        if s < 1:
            im = im.resize((int(w * s), int(h * s)), Image.LANCZOS)
        im.save(dst, 'JPEG', quality=87, optimize=True)
        tmp.unlink()
        print('  ok', dst.name, im.size)
        return u
    except Exception as e:  # noqa: BLE001
        print('  xx', type(e).__name__, u.rsplit('/', 1)[-1][:40])
        return None


with ThreadPoolExecutor(max_workers=WORKERS) as ex:
    done = [r for r in ex.map(one, targets) if r]

left = [u for u in failed if u not in set(done)]
FAILED.write_text(json.dumps(left, ensure_ascii=False), encoding='utf-8')
print(f'补回 {len(done)} 张，名单剩 {len(left)} 条')
