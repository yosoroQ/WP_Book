# -*- coding: utf-8 -*-
"""按 pid 抓指定文章的图片到缓存（预览用）。"""
import hashlib
import sys
import urllib.request
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mxzbook.parse import parse_post

HERE = Path(__file__).resolve().parent.parent
UA = {'User-Agent': 'Mozilla/5.0 Chrome/124', 'Referer': 'http://xx.com/'}

for pid in sys.argv[1:]:
    html = (HERE / 'cache' / 'posts' / f'{pid}.html').read_text(encoding='utf-8')
    art = parse_post(pid, html, f'http://xx.com/?p={pid}')
    for b in art['blocks']:
        if b['t'] != 'img' or not b.get('src'):
            continue
        name = hashlib.md5(b['src'].encode()).hexdigest()[:12]
        dst = HERE / 'cache' / 'img' / f'{pid}_{name}.jpg'
        if dst.exists():
            continue
        try:
            raw = urllib.request.urlopen(urllib.request.Request(b['src'], headers=UA), timeout=90).read()
            tmp = dst.with_suffix('.tmp')
            tmp.write_bytes(raw)
            im = Image.open(tmp)
            im.convert('RGB').save(dst, 'JPEG', quality=88)
            tmp.unlink()
            print('ok', dst.name)
        except Exception as e:  # noqa: BLE001
            print('ERR', b['src'][-40:], e)
