# -*- coding: utf-8 -*-
"""换封面后书签里的“封面”页号变成了 -1，这里修回来并做一次自检。"""
from pathlib import Path
import fitz

p = Path(__file__).resolve().parent.parent / 'output' / '2020_前行连接_年度文章合集.pdf'
d = fitz.open(p)

toc = d.get_toc()
fixed = []
for lvl, title, pg in toc:
    if title.strip() == '封面' or pg < 1:
        pg = 1
    fixed.append([lvl, title, pg])
d.set_toc(fixed)
d.saveIncr()
d.close()

d = fitz.open(p)
toc = d.get_toc()
print('pages', d.page_count, 'bookmarks', len(toc))
print('first 4:', [(t, pg) for _, t, pg in toc[:4]])
# 抽查 3 条书签，确认指向的页上真有这个标题
import re
bad = 0
for _, title, pg in toc[4:8]:
    flat = ''.join(d[pg - 1].get_text().split())
    key = re.sub(r'\s+', '', title.split('　')[-1])[:8]
    ok = key in flat
    print(('OK ' if ok else 'BAD'), pg, title[:24])
    bad += 0 if ok else 1
print('bad', bad)
