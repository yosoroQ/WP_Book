# -*- coding: utf-8 -*-
"""把之前手工排版时下好的图片导入 cache/img，避免重复下载。

用法（只在第一次迁移时用）：
  python tools/seed_cache.py "D:\\path\\to\\work"
其中目录里要有 articles_raw.json 和 book/img/、img_manifest.json。
"""
import hashlib
import json
import shutil
import sys
from pathlib import Path

src_root = Path(sys.argv[1])
here = Path(__file__).resolve().parent.parent
dst_root = here / 'cache' / 'img'
dst_root.mkdir(parents=True, exist_ok=True)

articles = json.loads((src_root / 'articles_raw.json').read_text(encoding='utf-8'))
manifest = json.loads((src_root / 'img_manifest.json').read_text(encoding='utf-8'))
src_img = src_root / 'book' / 'img'

copied = 0
for a in articles:
    for i, b in enumerate(a['blocks']):
        if b.get('t') != 'img' or not b.get('src'):
            continue
        m = manifest.get('%s_%02d' % (a['id'], i))
        if not m:
            continue
        old = src_img / m['file']
        if not old.exists():
            continue
        name = hashlib.md5(b['src'].encode('utf-8')).hexdigest()[:12]
        new = dst_root / f"{a['id']}_{name}.jpg"
        if not new.exists():
            shutil.copy2(old, new)
            copied += 1

print('copied', copied, '->', dst_root)
